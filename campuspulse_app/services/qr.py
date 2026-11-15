"""
CampusPulse - Secure Rotating Attendance Code & QR Generation and Verification
Cryptographically ties 10-second rotating windows to active sessions and events.
"""

import hmac
import hashlib
import json
import time
import math
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from campuspulse_app.models import Event, AttendanceSession, AttendanceRecord, EventRSVP
from campuspulse_app.services.rate_limiter import RateLimiter

class AttendanceService:

    @staticmethod
    def get_time_window(timestamp: int = None, rotation_seconds: int = None) -> int:
        if rotation_seconds is None:
            rotation_seconds = getattr(settings, 'QR_ROTATION_SECONDS', 10)
        t = int(timestamp if timestamp is not None else time.time())
        return math.floor(t / rotation_seconds)

    @staticmethod
    def get_seconds_until_next_rotation(timestamp: int = None, rotation_seconds: int = None) -> int:
        if rotation_seconds is None:
            rotation_seconds = getattr(settings, 'QR_ROTATION_SECONDS', 10)
        t = int(timestamp if timestamp is not None else time.time())
        elapsed = t % rotation_seconds
        return rotation_seconds - elapsed

    @staticmethod
    def generate_token(event_id: int, session_id: int, secret: str, window: int = None) -> str:
        if window is None:
            window = AttendanceService.get_time_window()
        message = f"campuspulse:ev{event_id}:sess{session_id}:win{window}"
        return hmac.new(secret.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()

    @staticmethod
    def generate_manual_code(token: str, secret: str) -> str:
        message = f"manual_pin:{token}"
        hash_val = hmac.new(secret.encode('utf-8'), message.encode('utf-8'), hashlib.sha256).hexdigest()
        hex_int = int(hash_val[:8], 16)
        return f"{(hex_int % 1000000):06d}"

    @staticmethod
    def build_qr_payload(event_id: int, session_id: int, token: str) -> str:
        return json.dumps({
            'cp': 1,
            'event': event_id,
            'session': session_id,
            'token': token
        })

    @classmethod
    def get_current_session_codes(cls, session_or_id, manager_id=None) -> dict:
        if isinstance(session_or_id, AttendanceSession):
            session = session_or_id
        else:
            session = AttendanceSession.objects.filter(
                id=session_or_id, status='ACTIVE'
            ).select_related('event').first()

        if not session or session.status != 'ACTIVE':
            return None

        if manager_id and session.manager_id != manager_id and getattr(session.event, 'manager_id', None) != manager_id:
            from campuspulse_app.models import User
            user = User.objects.filter(id=manager_id).first()
            if not user or not user.is_admin_user:
                return None

        now = int(time.time())
        window = cls.get_time_window(now)
        seconds_remaining = cls.get_seconds_until_next_rotation(now)
        token = cls.generate_token(session.event_id, session.id, session.session_secret, window)
        manual_code = cls.generate_manual_code(token, session.session_secret)
        qr_payload = cls.build_qr_payload(session.event_id, session.id, token)

        return {
            'session_id': session.id,
            'event_id': session.event_id,
            'event_title': session.event.title,
            'window': window,
            'token': token,
            'manual_code': manual_code,
            'qr_payload': qr_payload,
            'seconds_remaining': seconds_remaining,
            'server_time': now
        }

    @classmethod
    def verify_check_in(
        cls,
        event_id: int,
        submitted_input: str,
        student,
        method: str = 'QR_SCAN',
        client_ip: str = None,
        test_timestamp: int = None
    ) -> dict:
        now = int(test_timestamp if test_timestamp is not None else time.time())
        submitted_input = (submitted_input or '').strip()

        # 1. Rate-limit manual code attempts to prevent PIN brute force
        if method == 'MANUAL_CODE':
            submitted_input = ''.join(c for c in submitted_input if c.isdigit())
            if len(submitted_input) != 6:
                return {
                    'success': False,
                    'error': 'The manual attendance PIN must be exactly 6 digits.'
                }
            rate_key = f"manual_checkin:student_{student.id}"
            limit = getattr(settings, 'MANUAL_ATTEMPTS_LIMIT', 5)
            decay = getattr(settings, 'MANUAL_ATTEMPTS_DECAY', 60)
            rate_status = RateLimiter.check(rate_key, limit, decay)
            if not rate_status['allowed']:
                return {
                    'success': False,
                    'error': f"Too many failed code attempts. Please wait {rate_status['retry_after']} seconds before trying again."
                }

        # 2. Fetch active attendance session for this event
        session = AttendanceSession.objects.filter(event_id=event_id, status='ACTIVE').order_by('-id').first()
        if not session:
            return {
                'success': False,
                'error': 'No active attendance session found for this event. The organizer may not have started or has already closed attendance.'
            }

        session_id = session.id
        session_secret = session.session_secret

        # 3. Verify student has a confirmed RSVP
        rsvp = EventRSVP.objects.filter(event_id=event_id, student_id=student.id).first()
        if not rsvp or rsvp.status != 'REGISTERED':
            return {
                'success': False,
                'error': 'Check-in denied: You do not have a confirmed registration for this event.'
            }

        # 4. Verify student hasn't already checked in
        existing = AttendanceRecord.objects.filter(event_id=event_id, student_id=student.id).first()
        if existing:
            verified_str = existing.verified_at.strftime('%I:%M %p, %b %d')
            msg = f"Attendance already verified for this event at {verified_str} via {existing.method}."
            return {
                'success': False,
                'status': 'error',
                'already_in': True,
                'error': msg,
                'message': msg
            }

        # Auto-detect method if submitted input is a 6-digit numeric PIN
        if method == 'QR_SCAN' and submitted_input.isdigit() and len(submitted_input) == 6:
            method = 'MANUAL_CODE'

        # 5. Validate the submitted code or token across allowed time windows (current + grace)
        current_window = cls.get_time_window(now)
        grace_windows = getattr(settings, 'QR_GRACE_WINDOWS', 1)
        is_valid = False

        token_to_verify = submitted_input
        if submitted_input.startswith('{') and submitted_input.endswith('}'):
            try:
                parsed = json.loads(submitted_input)
                ev = parsed.get('event') or parsed.get('e')
                sess = parsed.get('session') or parsed.get('s')
                tok = parsed.get('token') or parsed.get('t')
                if tok:
                    if ev is not None and int(ev) != event_id:
                        return {
                            'success': False,
                            'status': 'error',
                            'error': 'Scanned QR code does not match this event session.',
                            'message': 'Scanned QR code does not match this event session.'
                        }
                    if sess is not None and int(sess) != session_id:
                        return {
                            'success': False,
                            'status': 'error',
                            'error': 'Scanned QR code does not match this event session.',
                            'message': 'Scanned QR code does not match this event session.'
                        }
                    token_to_verify = str(tok)
            except Exception:
                pass

        for w in range(grace_windows + 1):
            test_win = current_window - w
            expected_token = cls.generate_token(event_id, session_id, session_secret, test_win)

            if method == 'QR_SCAN':
                if hmac.compare_digest(expected_token, token_to_verify):
                    is_valid = True
                    break
            else:
                expected_code = cls.generate_manual_code(expected_token, session_secret)
                if hmac.compare_digest(expected_code, token_to_verify):
                    is_valid = True
                    break

        if not is_valid:
            if method == 'MANUAL_CODE':
                decay = getattr(settings, 'MANUAL_ATTEMPTS_DECAY', 60)
                RateLimiter.hit(f"manual_checkin:student_{student.id}", decay)
            err_msg = 'The attendance code or QR token is expired or invalid. Please scan or enter the current active code.'
            return {
                'success': False,
                'status': 'error',
                'error': err_msg,
                'message': err_msg
            }

        # 6. Record verified attendance in a transaction with concurrency protection
        try:
            with transaction.atomic():
                # Check again with lock
                locked_existing = AttendanceRecord.objects.select_for_update().filter(
                    event_id=event_id, student_id=student.id
                ).first()
                if locked_existing:
                    dup_msg = 'Duplicate check-in detected. Attendance already verified.'
                    return {'success': False, 'status': 'error', 'error': dup_msg, 'message': dup_msg}

                record = AttendanceRecord.objects.create(
                    event_id=event_id,
                    session_id=session_id,
                    student_id=student.id,
                    method=method,
                    ip_address=client_ip
                )

            if method == 'MANUAL_CODE':
                RateLimiter.reset(f"manual_checkin:student_{student.id}")

            return {
                'success': True,
                'status': 'success',
                'message': 'Attendance recorded successfully! Welcome to the event.',
                'verified_at': record.verified_at.strftime('%Y-%m-%d %H:%M:%S'),
                'method': method
            }
        except Exception as e:
            err_msg = 'Attendance has already been recorded for your account or system error occurred.'
            return {
                'success': False,
                'status': 'error',
                'error': err_msg,
                'message': err_msg
            }
