"""
CampusPulse Alpha Master Test Suite
Comprehensive testing for:
Stage 1: Role foundation & permissions (STUDENT, EVENT_MANAGER, EVENT_COORDINATOR, HOD, ADMIN).
Stage 2: Attendance fixes (Session start/stop invalidation, 6-digit manual PIN validation, expired PIN, duplicate check-in).
Stage 3: Prior approval workflow (Draft, Submit, Department-to-HOD routing, DOCX proposal generation, HOD approve/reject/revision, active event conversion).
Stage 4: Event group chat & manager announcements (Eligible chat, broadcast announcements, polling API).
Stage 5: Event completion & attendance certificates (End Event POST action, idempotent certificate generation, PDF rendering, ownership access).
Stage 6: In-App notification center & event-start reminders (Notifications delivery, unread counts, mark read, send_event_reminders management command).
Stage 7: Final event report DOCX (Post-event completion metrics, actual attendance, absentees, permissions).
"""

import io
import json
from datetime import datetime, timedelta
from django.test import TestCase, Client
from django.utils import timezone
from django.core.management import call_command

from campuspulse_app.models import (
    User, Department, AuditLog, Category, Event, EventRSVP,
    AttendanceSession, AttendanceRecord, EventProposal, ProposalComment,
    EventMessage, AttendanceCertificate, Notification, EventReport
)
from campuspulse_app.services.qr import AttendanceService
from campuspulse_app.services.docx_proposal import ProposalDocxGenerator
from campuspulse_app.services.docx_event_report import EventReportDocxGenerator
from campuspulse_app.services.certificate_generator import CertificateService


class CampusPulseAlphaMasterTests(TestCase):
    def setUp(self):
        # 1. Academic Departments
        self.dept_cse = Department.objects.create(name="Computer Science & Engineering", code="CSE")
        self.dept_ece = Department.objects.create(name="Electronics & Communication", code="ECE")

        # 2. Users for each role
        self.admin_user = User.objects.create_user(
            username="admin_user",
            email="admin@campus.edu",
            password="Password123!",
            role="ADMIN",
            is_staff=True,
            full_name="Admin Director"
        )

        self.hod_cse = User.objects.create_user(
            username="hod_cse",
            email="hod.cse@campus.edu",
            password="Password123!",
            role="HOD",
            department_ref=self.dept_cse,
            full_name="Dr. Alan Turing"
        )
        self.dept_cse.hod = self.hod_cse
        self.dept_cse.save()

        self.hod_ece = User.objects.create_user(
            username="hod_ece",
            email="hod.ece@campus.edu",
            password="Password123!",
            role="HOD",
            department_ref=self.dept_ece,
            full_name="Dr. Claude Shannon"
        )
        self.dept_ece.hod = self.hod_ece
        self.dept_ece.save()

        self.coordinator_cse = User.objects.create_user(
            username="coord_cse",
            email="coord.cse@campus.edu",
            password="Password123!",
            role="EVENT_COORDINATOR",
            department_ref=self.dept_cse,
            full_name="Prof. Ada Lovelace"
        )

        self.manager_user = User.objects.create_user(
            username="manager_jane",
            email="manager@campus.edu",
            password="Password123!",
            role="EVENT_MANAGER",
            full_name="Jane Manager"
        )

        self.student_1 = User.objects.create_user(
            username="student_alice",
            email="alice@student.campus.edu",
            password="Password123!",
            role="STUDENT",
            full_name="Alice Student"
        )

        self.student_2 = User.objects.create_user(
            username="student_bob",
            email="bob@student.campus.edu",
            password="Password123!",
            role="STUDENT",
            full_name="Bob Student"
        )

        # 3. Category & Sample Active Event
        self.category_tech = Category.objects.create(name="Technical", slug="technical")
        self.event_1 = Event.objects.create(
            title="Campus Hackathon 2026",
            summary="Annual coding challenge",
            description="24-hour hackathon for building AI web apps",
            category=self.category_tech,
            manager=self.manager_user,
            venue="Tech Auditorium",
            capacity=100,
            start_time=timezone.now() + timedelta(days=2),
            end_time=timezone.now() + timedelta(days=2, hours=6),
            registration_deadline=timezone.now() + timedelta(days=1),
            status="PUBLISHED"
        )

        self.client = Client()

    # -------------------------------------------------------------------------
    # STAGE 1: Role Foundations & Privilege Escalation Protection
    # -------------------------------------------------------------------------
    def test_role_properties(self):
        self.assertTrue(self.student_1.is_student)
        self.assertFalse(self.student_1.is_coordinator)
        self.assertTrue(self.coordinator_cse.is_coordinator)
        self.assertTrue(self.hod_cse.is_hod)
        self.assertTrue(self.admin_user.is_admin_user)
        self.assertTrue(self.manager_user.is_event_manager)

    def test_student_cannot_access_admin_portal(self):
        self.client.login(username="student_alice", password="Password123!")
        response = self.client.get("/admin-portal/")
        self.assertEqual(response.status_code, 403)

    def test_coordinator_cannot_access_admin_portal(self):
        self.client.login(username="coord_cse", password="Password123!")
        response = self.client.get("/admin-portal/")
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_portal_and_assign_roles(self):
        self.client.login(username="admin_user", password="Password123!")
        response = self.client.get("/admin-portal/")
        self.assertEqual(response.status_code, 200)

        # Admin assigns coordinator role to student_2
        post_resp = self.client.post("/admin-portal/users/", {
            "user_id": self.student_2.id,
            "role": "EVENT_COORDINATOR",
            "department_id": self.dept_cse.id
        })
        self.assertEqual(post_resp.status_code, 302)
        self.student_2.refresh_from_db()
        self.assertEqual(self.student_2.role, "EVENT_COORDINATOR")
        self.assertEqual(self.student_2.department_ref, self.dept_cse)

        # Audit log was created
        log = AuditLog.objects.filter(actor=self.admin_user, action="ROLE_CHANGED").first()
        self.assertIsNotNone(log)
        self.assertEqual(log.target_user, self.student_2)

    # -------------------------------------------------------------------------
    # STAGE 2: Attendance Fixes (Rotating QR, Stop Invalidation, Manual PIN)
    # -------------------------------------------------------------------------
    def test_attendance_session_and_pin_checkin(self):
        # Student 1 RSVPs
        EventRSVP.objects.create(event=self.event_1, student=self.student_1, status="REGISTERED")

        # Manager starts session
        session = AttendanceSession.objects.create(
            event=self.event_1,
            created_by=self.manager_user,
            status="ACTIVE",
            secret_key="secret_token_1234567890abcdef1234567890"
        )

        # Generate current valid code
        codes = AttendanceService.get_current_session_codes(session)
        valid_pin = codes["manual_code"]
        self.assertEqual(len(valid_pin), 6)
        self.assertTrue(valid_pin.isdigit())

        # Student checks in with valid PIN
        self.client.login(username="student_alice", password="Password123!")
        resp = self.client.post("/api/attendance/checkin/", json.dumps({
            "event_id": self.event_1.id,
            "code": valid_pin
        }), content_type="application/json")

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")

        # Attendance record exists
        record = AttendanceRecord.objects.filter(event=self.event_1, student=self.student_1).first()
        self.assertIsNotNone(record)
        self.assertEqual(record.method, "MANUAL_CODE")

        # Duplicate check-in fails gracefully
        resp_dup = self.client.post("/api/attendance/checkin/", json.dumps({
            "event_id": self.event_1.id,
            "code": valid_pin
        }), content_type="application/json")
        self.assertEqual(resp_dup.status_code, 400)
        self.assertIn("already verified", resp_dup.json()["message"])

    def test_expired_or_invalid_pin_rejected(self):
        EventRSVP.objects.create(event=self.event_1, student=self.student_2, status="REGISTERED")
        session = AttendanceSession.objects.create(
            event=self.event_1,
            created_by=self.manager_user,
            status="ACTIVE",
            secret_key="secret_token_1234567890abcdef1234567890"
        )

        self.client.login(username="student_bob", password="Password123!")

        # Invalid PIN
        resp_inv = self.client.post("/api/attendance/checkin/", json.dumps({
            "event_id": self.event_1.id,
            "code": "000000"
        }), content_type="application/json")
        self.assertEqual(resp_inv.status_code, 400)

        # Expired PIN from past window
        past_window = AttendanceService.get_time_window() - 100
        expired_token = AttendanceService.generate_token(self.event_1.id, session.id, session.secret_key, past_window)
        expired_pin = AttendanceService.generate_manual_code(expired_token, session.secret_key)

        resp_exp = self.client.post("/api/attendance/checkin/", json.dumps({
            "event_id": self.event_1.id,
            "code": expired_pin
        }), content_type="application/json")
        self.assertEqual(resp_exp.status_code, 400)

    def test_stop_session_invalidates_codes(self):
        session = AttendanceSession.objects.create(
            event=self.event_1,
            created_by=self.manager_user,
            status="ACTIVE"
        )
        self.client.login(username="manager_jane", password="Password123!")

        # Manager stops session
        resp = self.client.post(f"/manager/attendance/?event_id={self.event_1.id}", {
            "action": "stop"
        })
        self.assertEqual(resp.status_code, 302)
        session.refresh_from_db()
        self.assertEqual(session.status, "STOPPED")

    def test_login_role_selection_enforcement(self):
        # 1. Correct role: Student selects STUDENT -> Authenticated successfully
        resp_valid = self.client.post("/login/", {
            "email": "alice@student.campus.edu",
            "password": "Password123!",
            "role": "STUDENT"
        })
        self.assertEqual(resp_valid.status_code, 302)
        self.assertTrue("_auth_user_id" in self.client.session)

        self.client.logout()

        # 2. Tampered role: Student selects ADMIN -> Rejected, not authenticated
        resp_tampered = self.client.post("/login/", {
            "email": "alice@student.campus.edu",
            "password": "Password123!",
            "role": "ADMIN"
        })
        self.assertEqual(resp_tampered.status_code, 200)
        self.assertFalse("_auth_user_id" in self.client.session)
        self.assertIn("Authentication rejected", resp_tampered.context["error"])

    # -------------------------------------------------------------------------
    # STAGE 3: Prior Approval Workflow & DOCX Generation
    # -------------------------------------------------------------------------
    def test_prior_approval_flow_and_docx(self):
        self.client.login(username="coord_cse", password="Password123!")

        # 1. Create Proposal as Draft
        resp = self.client.post("/coordinator/proposals/create/", {
            "title": "National AI Symposium",
            "department": self.dept_cse.id,
            "category": self.category_tech.id,
            "organizing_club": "CSE Student Association",
            "description": "Comprehensive symposium on AI safety & applications.",
            "objectives": "Expose undergraduates to modern foundation models.",
            "proposed_date": (timezone.now() + timedelta(days=10)).strftime("%Y-%m-%d"),
            "start_time": "10:00",
            "end_time": "16:00",
            "venue": "Seminar Hall 1",
            "target_audience": "All B.Tech CSE & ECE students",
            "expected_attendees": 150,
            "agenda": "10:00 AM Keynote\n12:00 PM Paper Presentations\n02:00 PM Workshop",
            "estimated_budget": "15000.00",
            "budget_breakdown": "Refreshments: 8000, Mementos: 4000, Kits: 3000",
            "speakers": "Dr. Sarah Connor (Cyberdyne Research)",
            "equipment_needed": "Projector, PA system, 2 Wireless mics",
            "safety_measures": "Evacuation path cleared, 5 student volunteers",
            "additional_notes": "Special permissions received from Dean",
            "action": "draft"
        })
        self.assertEqual(resp.status_code, 302)

        proposal = EventProposal.objects.filter(title="National AI Symposium").first()
        self.assertIsNotNone(proposal)
        self.assertEqual(proposal.status, "DRAFT")
        self.assertEqual(proposal.department, self.dept_cse)
        self.assertEqual(proposal.hod_reviewer, self.hod_cse)

        # 2. Generate Proposal DOCX
        docx_bytes = ProposalDocxGenerator.generate(proposal)
        self.assertGreater(len(docx_bytes), 1000)
        # Verify coordinator download route
        resp_docx = self.client.get(f"/coordinator/proposals/{proposal.id}/docx/")
        self.assertEqual(resp_docx.status_code, 200)
        self.assertEqual(resp_docx["Content-Type"], "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        # 3. Submit proposal to HOD
        resp_submit = self.client.post(f"/coordinator/proposals/{proposal.id}/submit/")
        self.assertEqual(resp_submit.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, "SUBMITTED")

        # HOD received notification
        notif = Notification.objects.filter(recipient=self.hod_cse, notification_type="PROPOSAL_SUBMITTED").first()
        self.assertIsNotNone(notif)

        # 4. HOD of another department (ECE) CANNOT review or decide
        self.client.login(username="hod_ece", password="Password123!")
        resp_unauth = self.client.post(f"/hod/proposals/{proposal.id}/review/", {
            "action": "approve"
        })
        self.assertEqual(resp_unauth.status_code, 403)

        # 5. Correct HOD requests revision with feedback
        self.client.login(username="hod_cse", password="Password123!")
        resp_rev = self.client.post(f"/hod/proposals/{proposal.id}/review/", {
            "action": "revision",
            "reason": "Please reduce the refreshment budget to 5000 INR."
        })
        self.assertEqual(resp_rev.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, "REVISION_REQUESTED")
        self.assertEqual(proposal.rejection_reason, "Please reduce the refreshment budget to 5000 INR.")

        # 6. Coordinator resubmits with updated budget
        self.client.login(username="coord_cse", password="Password123!")
        resp_resubmit = self.client.post(f"/coordinator/proposals/{proposal.id}/edit/", {
            "title": proposal.title,
            "department": self.dept_cse.id,
            "category": self.category_tech.id,
            "organizing_club": proposal.organizing_club,
            "description": proposal.description,
            "objectives": proposal.objectives,
            "proposed_date": proposal.proposed_date.strftime("%Y-%m-%d"),
            "start_time": "10:00",
            "end_time": "16:00",
            "venue": proposal.venue,
            "target_audience": proposal.target_audience,
            "expected_attendees": proposal.expected_attendees,
            "estimated_budget": "12000.00",
            "budget_breakdown": "Refreshments: 5000, Mementos: 4000, Kits: 3000",
            "action": "submit"
        })
        self.assertEqual(resp_resubmit.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, "SUBMITTED")

        # 7. HOD approves proposal -> Creates active live Event
        self.client.login(username="hod_cse", password="Password123!")
        resp_app = self.client.post(f"/hod/proposals/{proposal.id}/review/", {
            "action": "approve"
        })
        self.assertEqual(resp_app.status_code, 302)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, "APPROVED")
        self.assertIsNotNone(proposal.event)
        self.assertEqual(proposal.event.title, "National AI Symposium")
        self.assertEqual(proposal.event.venue, "Seminar Hall 1")
        self.assertEqual(proposal.event.status, "PUBLISHED")

    # -------------------------------------------------------------------------
    # STAGE 4: Event Group Chat & Announcements
    # -------------------------------------------------------------------------
    def test_event_chat_and_announcements(self):
        # Register Student 1
        EventRSVP.objects.create(event=self.event_1, student=self.student_1, status="REGISTERED")

        # Manager posts announcement
        self.client.login(username="manager_jane", password="Password123!")
        resp_post = self.client.post(f"/events/{self.event_1.id}/chat/", {
            "content": "Welcome hackers! Setup starts at 9:00 AM sharp.",
            "is_announcement": "on"
        })
        self.assertEqual(resp_post.status_code, 302)

        msg = EventMessage.objects.filter(event=self.event_1).first()
        self.assertIsNotNone(msg)
        self.assertTrue(msg.is_announcement)
        self.assertEqual(msg.sender, self.manager_user)

        # Student 1 polls messages
        self.client.login(username="student_alice", password="Password123!")
        resp_poll = self.client.get(f"/events/{self.event_1.id}/chat/messages/?after_id=0")
        self.assertEqual(resp_poll.status_code, 200)
        data = resp_poll.json()
        self.assertEqual(data["status"], "success")
        self.assertEqual(len(data["messages"]), 1)
        self.assertEqual(data["messages"][0]["content"], "Welcome hackers! Setup starts at 9:00 AM sharp.")

        # Unregistered student cannot access chat
        self.client.login(username="student_bob", password="Password123!")
        resp_unreg = self.client.get(f"/events/{self.event_1.id}/chat/")
        self.assertEqual(resp_unreg.status_code, 403)

    # -------------------------------------------------------------------------
    # STAGE 5: Event Completion & Attendance Certificates
    # -------------------------------------------------------------------------
    def test_event_completion_and_idempotent_certificates(self):
        # Student 1 RSVPs and attends
        session = AttendanceSession.objects.create(
            event=self.event_1,
            manager=self.manager_user,
            status="ACTIVE",
            session_secret="secret_session_cert_1234567890abcdef"
        )
        EventRSVP.objects.create(event=self.event_1, student=self.student_1, status="REGISTERED")
        AttendanceRecord.objects.create(event=self.event_1, session=session, student=self.student_1, method="MANUAL_CODE")

        # Student 2 RSVPs but does NOT attend
        EventRSVP.objects.create(event=self.event_1, student=self.student_2, status="REGISTERED")

        # Manager concludes event
        self.client.login(username="manager_jane", password="Password123!")
        resp_end = self.client.post(f"/events/{self.event_1.id}/end/")
        self.assertEqual(resp_end.status_code, 302)

        self.event_1.refresh_from_db()
        self.assertEqual(self.event_1.status, "COMPLETED")
        self.assertIsNotNone(self.event_1.completed_at)

        # Student 1 received certificate
        cert_alice = AttendanceCertificate.objects.filter(event=self.event_1, student=self.student_1).first()
        self.assertIsNotNone(cert_alice)
        self.assertEqual(cert_alice.student_name, "Alice Student")
        self.assertTrue(cert_alice.certificate_id.startswith("CP-CERT-"))

        # Student 2 did NOT receive certificate
        cert_bob = AttendanceCertificate.objects.filter(event=self.event_1, student=self.student_2).first()
        self.assertIsNone(cert_bob)

        # Idempotence: Ending event again doesn't duplicate certificates
        CertificateService.issue_certificates_for_event(self.event_1)
        self.assertEqual(AttendanceCertificate.objects.filter(event=self.event_1, student=self.student_1).count(), 1)

        # Student 1 downloads PDF certificate
        self.client.login(username="student_alice", password="Password123!")
        resp_pdf = self.client.get(f"/student/certificates/{cert_alice.id}/pdf/")
        self.assertEqual(resp_pdf.status_code, 200)
        self.assertEqual(resp_pdf["Content-Type"], "application/pdf")
        self.assertGreater(len(resp_pdf.content), 500)

        # Student 2 CANNOT download Alice's certificate (Server-side ownership check)
        self.client.login(username="student_bob", password="Password123!")
        resp_unauth_cert = self.client.get(f"/student/certificates/{cert_alice.id}/pdf/")
        self.assertEqual(resp_unauth_cert.status_code, 403)

    # -------------------------------------------------------------------------
    # STAGE 6: Notifications & Event Reminders Management Command
    # -------------------------------------------------------------------------
    def test_notifications_and_reminders_command(self):
        # Create notification
        notif = Notification.objects.create(
            recipient=self.student_1,
            title="Event Starting Soon",
            message="Campus Hackathon starts in 30 minutes.",
            notification_type="EVENT_REMINDER",
            link=f"/events/{self.event_1.id}/"
        )
        self.client.login(username="student_alice", password="Password123!")

        # Unread count
        resp_inbox = self.client.get("/notifications/")
        self.assertEqual(resp_inbox.status_code, 200)

        # Mark as read
        resp_read = self.client.post("/notifications/mark-read/", {
            "notification_id": notif.id
        })
        self.assertEqual(resp_read.status_code, 302)
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

        # Test send_event_reminders management command for event starting in 25 mins
        reminder_event = Event.objects.create(
            title="Immediate Workshop",
            summary="Starting soon",
            category=self.category_tech,
            manager=self.manager_user,
            venue="Room 101",
            capacity=50,
            start_time=timezone.now() + timedelta(minutes=25),
            end_time=timezone.now() + timedelta(hours=2),
            registration_deadline=timezone.now() + timedelta(minutes=10),
            status="PUBLISHED"
        )
        EventRSVP.objects.create(event=reminder_event, student=self.student_2, status="REGISTERED")

        # Run management command
        out = io.StringIO()
        call_command("send_event_reminders", stdout=out)
        self.assertIn("Sent", out.getvalue())

        # Notification exists for student 2
        notif_reminder = Notification.objects.filter(
            recipient=self.student_2,
            notification_type="EVENT_REMINDER",
            link=f"/events/{reminder_event.id}/"
        ).first()
        self.assertIsNotNone(notif_reminder)

        # Running command again does not duplicate notification
        call_command("send_event_reminders", stdout=out)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.student_2,
                notification_type="EVENT_REMINDER",
                link=f"/events/{reminder_event.id}/"
            ).count(),
            1
        )

    # -------------------------------------------------------------------------
    # STAGE 7: Post-Event Completion DOCX Report
    # -------------------------------------------------------------------------
    def test_post_event_report_docx(self):
        # Set up attendees
        session = AttendanceSession.objects.create(
            event=self.event_1,
            manager=self.manager_user,
            status="ACTIVE",
            session_secret="secret_session_docx_1234567890abcdef"
        )
        EventRSVP.objects.create(event=self.event_1, student=self.student_1, status="REGISTERED")
        EventRSVP.objects.create(event=self.event_1, student=self.student_2, status="REGISTERED")
        AttendanceRecord.objects.create(event=self.event_1, session=session, student=self.student_1, method="MANUAL_CODE")

        # Complete event
        self.event_1.status = "COMPLETED"
        self.event_1.completed_at = timezone.now()
        self.event_1.completed_by = self.manager_user
        self.event_1.save()

        CertificateService.issue_certificates_for_event(self.event_1)

        # Generate DOCX Report
        docx_bytes = EventReportDocxGenerator.generate(self.event_1)
        self.assertGreater(len(docx_bytes), 1000)

        # Manager can download report
        self.client.login(username="manager_jane", password="Password123!")
        resp_rep = self.client.get(f"/events/{self.event_1.id}/report/docx/")
        self.assertEqual(resp_rep.status_code, 200)
        self.assertEqual(resp_rep["Content-Type"], "application/vnd.openxmlformats-officedocument.wordprocessingml.document")

        # Unauthenticated / Student cannot download organizer report
        self.client.login(username="student_alice", password="Password123!")
        resp_unauth_rep = self.client.get(f"/events/{self.event_1.id}/report/docx/")
        self.assertEqual(resp_unauth_rep.status_code, 403)
