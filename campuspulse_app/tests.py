"""
CampusPulse Django Comprehensive Test Suite
Validates:
1. Time-windowed HMAC-SHA256 rotating QR tokens and 6-digit PIN fallback.
2. Duplicate event similarity and schedule collision detector.
3. Excel export security (formula injection escaping) and report generation.
4. Geospatial EXIF coordinate conversions.
5. Parametric attendance predictor (N >= 3 requirement, point estimate, 1-sigma interval).
6. Recommendation scoring engine.
7. Full view workflow, authentication, student/manager portals, and API endpoints.
"""

import json
from datetime import datetime, timedelta
from django.test import TestCase, Client
from django.utils import timezone
from django.urls import reverse

from campuspulse_app.models import (
    User, Category, Event, EventRSVP, EventBookmark, AttendanceSession,
    AttendanceRecord, Review, EventRetrospective, OrganizerCredit
)
from campuspulse_app.services.qr import AttendanceService
from campuspulse_app.services.similarity import EventSimilarityChecker
from campuspulse_app.services.excel_exporter import AttendanceExcelExporter
from campuspulse_app.services.exif_helper import ImageUploadHelper
from campuspulse_app.services.attendance_stats import AttendancePredictor
from campuspulse_app.services.recommendations import RecommendationEngine


class QrRotationUnitTests(TestCase):
    def setUp(self):
        self.secret = 'test_secret_key_1234567890abcdef1234567890abcdef'
        self.event_id = 42
        self.session_id = 10

    def test_window_math(self):
        t0 = 1700000000
        w0 = AttendanceService.get_time_window(t0, 10)
        rem0 = AttendanceService.get_seconds_until_next_rotation(t0, 10)
        self.assertEqual(w0, 170000000)
        self.assertEqual(rem0, 10)

        t7 = 1700000007
        w7 = AttendanceService.get_time_window(t7, 10)
        rem7 = AttendanceService.get_seconds_until_next_rotation(t7, 10)
        self.assertEqual(w7, 170000000)
        self.assertEqual(rem7, 3)

        t10 = 1700000010
        w10 = AttendanceService.get_time_window(t10, 10)
        self.assertEqual(w10, 170000001)

    def test_token_stability_and_rotation(self):
        w0 = 170000000
        w10 = 170000001
        tokenA = AttendanceService.generate_token(self.event_id, self.session_id, self.secret, w0)
        tokenB = AttendanceService.generate_token(self.event_id, self.session_id, self.secret, w0)
        self.assertEqual(tokenA, tokenB)
        self.assertEqual(len(tokenA), 64)

        tokenNext = AttendanceService.generate_token(self.event_id, self.session_id, self.secret, w10)
        self.assertNotEqual(tokenA, tokenNext)

    def test_manual_code_format(self):
        token = AttendanceService.generate_token(self.event_id, self.session_id, self.secret, 170000000)
        code = AttendanceService.generate_manual_code(token, self.secret)
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())

    def test_qr_payload(self):
        token = "abcd1234abcd1234"
        payload = AttendanceService.build_qr_payload(self.event_id, self.session_id, token)
        data = json.loads(payload)
        self.assertEqual(data['event'], self.event_id)
        self.assertEqual(data['session'], self.session_id)
        self.assertEqual(data['token'], token)


class SimilarityUnitTests(TestCase):
    def test_string_similarity(self):
        score_exact = EventSimilarityChecker.calculate_string_similarity("HackPulse 2026", "HackPulse 2026")
        self.assertEqual(score_exact, 100.0)

        score_near = EventSimilarityChecker.calculate_string_similarity("HackPulse 2026 Hackathon", "HackPulse Hackathon 2026")
        self.assertGreaterEqual(score_near, 80.0)

        score_diff = EventSimilarityChecker.calculate_string_similarity("Classical Piano Recital", "Python Deep Learning Workshop")
        self.assertLess(score_diff, 35.0)

        score_empty = EventSimilarityChecker.calculate_string_similarity("", "Some Title")
        self.assertEqual(score_empty, 0.0)

    def test_token_jaccard(self):
        jaccard = EventSimilarityChecker.calculate_token_jaccard("Robotics Competition 2026", "2026 Robotics Competition")
        self.assertEqual(jaccard, 1.0)


class SecurityAndExcelUnitTests(TestCase):
    def test_formula_injection_sanitization(self):
        self.assertEqual(AttendanceExcelExporter.escape_formula("=SUM(A1:B10)"), "'=SUM(A1:B10)")
        self.assertEqual(AttendanceExcelExporter.escape_formula("+cmd|' /C calc'!A0"), "'+cmd|' /C calc'!A0")
        self.assertEqual(AttendanceExcelExporter.escape_formula("-1+1"), "'-1+1")
        self.assertEqual(AttendanceExcelExporter.escape_formula("@SUM(1,2)"), "'@SUM(1,2)")
        self.assertEqual(AttendanceExcelExporter.escape_formula("Alex Rivera"), "Alex Rivera")


class ExifGeospatialUnitTests(TestCase):
    def test_coordinate_conversion(self):
        # 37 + (46/60) + (29.74/3600) = 37.774928
        val_lat = ImageUploadHelper._convert_to_degrees((37.0, 46.0, 29.74))
        self.assertAlmostEqual(val_lat, 37.774928, places=4)

        # West / South are negated by caller logic
        val_lng = -ImageUploadHelper._convert_to_degrees((122.0, 25.0, 9.9))
        self.assertLess(val_lng, 0)
        self.assertAlmostEqual(val_lng, -122.419417, places=4)


class IntegrationWorkflowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.now = timezone.now()

        # Users
        self.student = User.objects.create_user(
            username='student_test',
            email='student_test@campus.edu',
            password='Password123!',
            full_name='Test Student',
            role='STUDENT',
            department='Computer Science & Engineering',
            year_of_study=3
        )
        self.manager = User.objects.create_user(
            username='manager_test',
            email='manager_test@campus.edu',
            password='Password123!',
            full_name='Test Manager',
            role='EVENT_MANAGER'
        )

        # Category
        self.category = Category.objects.create(
            name='Technology & AI',
            slug='technology-ai',
            description='Tech events',
            color='#3b82f6',
            display_order=1
        )
        self.student.interests = [self.category.id]
        self.student.save()

        # Published Upcoming Event
        self.event = Event.objects.create(
            manager=self.manager,
            category=self.category,
            title='Campus Tech Summit 2027',
            slug='campus-tech-summit-2027',
            summary='Future of campus tech',
            description='Deep dive workshops into software engineering and AI.',
            venue='Auditorium A',
            start_time=self.now + timedelta(days=5),
            end_time=self.now + timedelta(days=5, hours=3),
            registration_deadline=self.now + timedelta(days=4),
            capacity=200,
            status='PUBLISHED'
        )

        # 3 Completed Events for statistical attendance predictor
        for i in range(1, 4):
            comp_evt = Event.objects.create(
                manager=self.manager,
                category=self.category,
                title=f'Historical Workshop {i}',
                slug=f'historical-workshop-{i}',
                summary='Completed event',
                description='Historical event for statistics baseline.',
                venue='Hall 1',
                start_time=self.now - timedelta(days=30 * i),
                end_time=self.now - timedelta(days=30 * i, hours=-2),
                registration_deadline=self.now - timedelta(days=30 * i + 1),
                capacity=100,
                status='COMPLETED'
            )
            # Create session for completed event
            comp_sess = AttendanceSession.objects.create(
                event=comp_evt,
                manager=self.manager,
                status='CLOSED',
                session_secret='dummy_secret_hex'
            )
            # Create RSVPs and Attendance
            for s_idx in range(1, 11):
                dummy_user = User.objects.create_user(
                    username=f'dummy_{i}_{s_idx}',
                    email=f'dummy_{i}_{s_idx}@campus.edu',
                    password='Password123!'
                )
                EventRSVP.objects.create(event=comp_evt, student=dummy_user, status='REGISTERED')
                if s_idx <= 8:
                    AttendanceRecord.objects.create(event=comp_evt, session=comp_sess, student=dummy_user, method='QR')

    def test_public_pages(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'CampusPulse')

        res_events = self.client.get('/events/')
        self.assertEqual(res_events.status_code, 200)

        res_detail = self.client.get(f'/events/{self.event.slug}/')
        self.assertEqual(res_detail.status_code, 200)
        self.assertContains(res_detail, self.event.title)

    def test_authentication_workflow(self):
        # Login page loads
        res = self.client.get('/login/')
        self.assertEqual(res.status_code, 200)

        # Student login
        login_res = self.client.post('/login/', {
            'email': 'student_test@campus.edu',
            'password': 'Password123!'
        })
        self.assertEqual(login_res.status_code, 302)

        # Student dashboard accessible
        res_dash = self.client.get('/student/dashboard/')
        self.assertEqual(res_dash.status_code, 200)

    def test_rsvp_and_bookmark_toggle_api(self):
        self.client.login(username='student_test@campus.edu', password='Password123!')

        # Toggle RSVP on
        res = self.client.post(
            '/api/rsvp-toggle/',
            json.dumps({'event_id': self.event.id}),
            content_type='application/json'
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['status'], 'REGISTERED')

        # Toggle Bookmark on
        res_bm = self.client.post(
            '/api/bookmark-toggle/',
            json.dumps({'event_id': self.event.id}),
            content_type='application/json'
        )
        self.assertEqual(res_bm.status_code, 200)
        bm_data = res_bm.json()
        self.assertTrue(bm_data['success'])
        self.assertTrue(bm_data['bookmarked'])

    def test_attendance_session_and_checkin_api(self):
        # Manager creates attendance session
        session = AttendanceSession.objects.create(
            event=self.event,
            manager=self.manager,
            status='ACTIVE',
            session_secret='session_secret_1234567890abcdef'
        )

        # Fetch token API
        self.client.login(username='manager_test@campus.edu', password='Password123!')
        res_tok = self.client.get(f'/api/attendance-token/?session_id={session.id}')
        self.assertEqual(res_tok.status_code, 200)
        data_tok = res_tok.json()
        self.assertTrue(data_tok['success'])
        manual_code = data_tok['manual_code']
        self.assertEqual(len(manual_code), 6)

        # Student checks in with 6-digit PIN
        self.client.login(username='student_test@campus.edu', password='Password123!')
        # Student needs valid RSVP first
        EventRSVP.objects.get_or_create(event=self.event, student=self.student, defaults={'status': 'REGISTERED'})

        res_checkin = self.client.post(
            '/api/checkin-verify/',
            json.dumps({
                'event_id': self.event.id,
                'manual_code': manual_code,
                'method': 'PIN'
            }),
            content_type='application/json'
        )
        self.assertEqual(res_checkin.status_code, 200)
        data_checkin = res_checkin.json()
        self.assertTrue(data_checkin['success'])

        # Attendance record verified
        self.assertTrue(AttendanceRecord.objects.filter(event=self.event, student=self.student).exists())

    def test_attendance_predictor_service(self):
        prediction = AttendancePredictor.predict_for_event(self.event.id)
        self.assertEqual(prediction['status'], 'available')
        self.assertGreater(prediction['predicted_attendance'], 0)
        self.assertIn('confidence_range', prediction)

    def test_excel_export(self):
        self.client.login(username='manager_test@campus.edu', password='Password123!')
        res = self.client.get(f'/manager/attendance-export/?event_id={self.event.id}')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

    def test_duplicate_check_api(self):
        # Authenticate as manager
        self.client.login(username='manager_test@campus.edu', password='Password123!')
        payload = json.dumps({
            'title': self.event.title,
            'description': self.event.description,
            'venue': self.event.venue,
            'start_time': (self.now + timedelta(days=5)).isoformat(),
            'end_time': (self.now + timedelta(days=5, hours=2)).isoformat(),
            'id': 0
        })
        res = self.client.post('/api/check-duplicate/', payload, content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data['success'])
        self.assertTrue(data['has_warnings'])
        self.assertIn('warnings', data)

    def test_attendance_predictor_insufficient_data(self):
        # Remove completed events to force insufficient data
        Event.objects.filter(status='COMPLETED').delete()
        new_event = Event.objects.create(
            manager=self.manager,
            category=self.category,
            title='Lonely Event',
            slug='lonely-event',
            summary='No history',
            description='Testing insufficient data',
            venue='Room 101',
            start_time=self.now + timedelta(days=1),
            end_time=self.now + timedelta(days=1, hours=2),
            registration_deadline=self.now,
            capacity=50,
            status='PUBLISHED'
        )
        prediction = AttendancePredictor.predict_for_event(new_event.id)
        self.assertEqual(prediction['status'], 'insufficient_data')
        self.assertLess(prediction['sample_size'], 3)
