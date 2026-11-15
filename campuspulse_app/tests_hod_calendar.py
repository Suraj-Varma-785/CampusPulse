"""
CampusPulse - Tests for HOD Approval Flow and Interactive Event Calendar
"""

import json
from datetime import datetime, timedelta
from django.test import TestCase, Client
from django.utils import timezone

from campuspulse_app.models import (
    User, Department, Category, Event, EventProposal, Notification, AuditLog
)


class HODApprovalAndCalendarTests(TestCase):

    def setUp(self):
        self.client = Client()

        # Departments
        self.dept_cse = Department.objects.create(name="Computer Science & Engineering", code="CSE")
        self.dept_ece = Department.objects.create(name="Electronics & Communication", code="ECE")

        # Users
        self.hod_cse = User.objects.create_user(
            username="hod_cse", email="hod.cse@campus.edu", password="Password123!",
            first_name="Alan", last_name="Turing", role="HOD", department="Computer Science & Engineering"
        )
        self.dept_cse.hod = self.hod_cse
        self.dept_cse.save()
        self.hod_cse.department_ref = self.dept_cse
        self.hod_cse.save()

        self.hod_ece = User.objects.create_user(
            username="hod_ece", email="hod.ece@campus.edu", password="Password123!",
            first_name="Claude", last_name="Shannon", role="HOD", department="Electronics & Communication"
        )
        self.dept_ece.hod = self.hod_ece
        self.dept_ece.save()
        self.hod_ece.department_ref = self.dept_ece
        self.hod_ece.save()

        self.coord_user = User.objects.create_user(
            username="coord_grace", email="coord@campus.edu", password="Password123!",
            first_name="Grace", last_name="Hopper", role="EVENT_COORDINATOR",
            department="Computer Science & Engineering", department_ref=self.dept_cse
        )

        self.manager_user = User.objects.create_user(
            username="mgr_john", email="mgr@campus.edu", password="Password123!",
            first_name="John", last_name="von Neumann", role="EVENT_MANAGER"
        )

        self.student_user = User.objects.create_user(
            username="student_ada", email="ada@campus.edu", password="Password123!",
            first_name="Ada", last_name="Lovelace", role="STUDENT"
        )

        self.admin_user = User.objects.create_superuser(
            username="admin_boss", email="admin@campus.edu", password="Password123!",
            first_name="Super", last_name="Admin", role="ADMIN"
        )

        # Categories
        self.cat_tech = Category.objects.create(name="Technology & AI", slug="technology-ai", display_order=1)
        self.cat_cult = Category.objects.create(name="Cultural Fest", slug="cultural-fest", display_order=2)

        # Standard Proposal for CSE Department
        self.proposal_cse = EventProposal.objects.create(
            coordinator=self.coord_user,
            department=self.dept_cse,
            category=self.cat_tech,
            title="NextGen Computing Summit",
            objectives="Showcase next-generation computing architectures.",
            description="A comprehensive national symposium on distributed systems.",
            venue="Main Auditorium",
            expected_attendees=250,
            proposed_date=datetime.now().date() + timedelta(days=7),
            start_time=datetime.now() + timedelta(days=7, hours=10),
            end_time=datetime.now() + timedelta(days=7, hours=17),
            estimated_budget=20000.00,
            status="SUBMITTED",
            assigned_hod=self.hod_cse,
            submitted_at=datetime.now()
        )

        # Published Campus Events for Calendar Testing
        now = datetime.now()
        self.published_event = Event.objects.create(
            manager=self.manager_user,
            category=self.cat_tech,
            title="AI Innovation Workshop",
            slug="ai-innovation-workshop",
            summary="Hands-on neural networks workshop.",
            venue="Lab 3",
            start_time=now + timedelta(days=2),
            end_time=now + timedelta(days=2, hours=3),
            status="PUBLISHED"
        )

        # Multi-day Cultural Event
        self.multiday_event = Event.objects.create(
            manager=self.manager_user,
            category=self.cat_cult,
            title="Annual Cultural Extravaganza",
            slug="annual-cultural-extravaganza",
            summary="Three days of music, dance, and fine arts.",
            venue="Open Air Theatre",
            start_time=now + timedelta(days=5),
            end_time=now + timedelta(days=7, hours=22),
            status="PUBLISHED"
        )

    # -------------------------------------------------------------------------
    # 1. HOD Approval Tests
    # -------------------------------------------------------------------------

    def test_hod_dashboard_displays_pending_proposals_and_approve_button(self):
        """HOD dashboard loads successfully and displays pending proposals with approval controls."""
        self.client.login(username="hod_cse", password="Password123!")
        response = self.client.get("/hod/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "NextGen Computing Summit")
        self.assertContains(response, "Approve Event")
        self.assertContains(response, "Request Revision")
        self.assertContains(response, "Reject")

    def test_hod_can_approve_valid_pending_proposal(self):
        """Authorized HOD successfully approves proposal, sets reviewed_at, creates active Event, and notifies coordinator."""
        self.client.login(username="hod_cse", password="Password123!")

        resp = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {
            "action": "approve"
        })
        self.assertEqual(resp.status_code, 302)

        self.proposal_cse.refresh_from_db()
        self.assertEqual(self.proposal_cse.status, "APPROVED")
        self.assertEqual(self.proposal_cse.assigned_hod, self.hod_cse)
        self.assertEqual(self.proposal_cse.approved_by, self.hod_cse)
        self.assertIsNotNone(self.proposal_cse.reviewed_at)

        # Verified active Event was generated
        self.assertIsNotNone(self.proposal_cse.event)
        self.assertEqual(self.proposal_cse.event.status, "PUBLISHED")
        self.assertEqual(self.proposal_cse.event.title, "NextGen Computing Summit")

        # Coordinator received notification
        notif = Notification.objects.filter(
            recipient=self.coord_user,
            notification_type="PROPOSAL_APPROVED"
        ).first()
        self.assertIsNotNone(notif)
        self.assertIn("approved", notif.message.lower())

    def test_hod_rejection_requires_reason(self):
        """Rejecting proposal requires a reason and updates status to REJECTED."""
        self.client.login(username="hod_cse", password="Password123!")

        # Without reason fails
        resp_fail = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {
            "action": "reject",
            "reason": ""
        })
        self.proposal_cse.refresh_from_db()
        self.assertEqual(self.proposal_cse.status, "SUBMITTED")

        # With reason succeeds
        resp_ok = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {
            "action": "reject",
            "reason": "Budget exceeds department allocations for this semester."
        })
        self.assertEqual(resp_ok.status_code, 302)

        self.proposal_cse.refresh_from_db()
        self.assertEqual(self.proposal_cse.status, "REJECTED")
        self.assertEqual(self.proposal_cse.rejection_reason, "Budget exceeds department allocations for this semester.")

        notif = Notification.objects.filter(
            recipient=self.coord_user,
            notification_type="PROPOSAL_REJECTED"
        ).first()
        self.assertIsNotNone(notif)

    def test_hod_request_revision(self):
        """HOD can request revisions with actionable instructions."""
        self.client.login(username="hod_cse", password="Password123!")

        resp = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {
            "action": "revision",
            "reason": "Please provide a more detailed breakdown of AV equipment costs."
        })
        self.assertEqual(resp.status_code, 302)

        self.proposal_cse.refresh_from_db()
        self.assertEqual(self.proposal_cse.status, "REVISION_REQUESTED")
        self.assertIn("AV equipment", self.proposal_cse.revision_notes)

        notif = Notification.objects.filter(
            recipient=self.coord_user,
            notification_type="REVISION_REQUESTED"
        ).first()
        self.assertIsNotNone(notif)

    def test_unauthorized_roles_cannot_approve(self):
        """Students and Event Managers receive 403 Forbidden when trying to access approval endpoints."""
        # Student
        self.client.login(username="student_ada", password="Password123!")
        resp_stud = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {"action": "approve"})
        self.assertEqual(resp_stud.status_code, 403)

        # Event Manager
        self.client.login(username="mgr_john", password="Password123!")
        resp_mgr = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {"action": "approve"})
        self.assertEqual(resp_mgr.status_code, 403)

    def test_hod_cannot_approve_other_department_proposal(self):
        """HOD of ECE cannot approve a proposal belonging to CSE department."""
        self.client.login(username="hod_ece", password="Password123!")
        resp = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {
            "action": "approve"
        })
        self.assertEqual(resp.status_code, 403)
        self.proposal_cse.refresh_from_db()
        self.assertEqual(self.proposal_cse.status, "SUBMITTED")

    def test_duplicate_approval_handled_safely(self):
        """Attempting to approve an already approved proposal is safely prevented."""
        self.client.login(username="hod_cse", password="Password123!")
        # First approval
        self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {"action": "approve"})
        self.proposal_cse.refresh_from_db()
        self.assertEqual(self.proposal_cse.status, "APPROVED")

        # Second approval attempt
        resp_dup = self.client.post(f"/hod/proposals/{self.proposal_cse.id}/review/", {"action": "approve"})
        self.assertEqual(resp_dup.status_code, 302)
        # Event count does not double
        self.assertEqual(Event.objects.filter(title="NextGen Computing Summit").count(), 1)

    # -------------------------------------------------------------------------
    # 2. Interactive Event Calendar Tests
    # -------------------------------------------------------------------------

    def test_calendar_page_renders_successfully(self):
        """Calendar view renders 200 with category filters and navigation controls."""
        resp = self.client.get("/calendar/")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Campus Events Calendar")
        self.assertContains(resp, "Month")
        self.assertContains(resp, "Week")
        self.assertContains(resp, "Agenda")

    def test_api_calendar_events_endpoint(self):
        """API calendar endpoint returns JSON formatted events with start and end dates."""
        resp = self.client.get("/api/calendar/events/")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("events", data)
        self.assertGreaterEqual(data["count"], 2)

        titles = [ev["title"] for ev in data["events"]]
        self.assertIn("AI Innovation Workshop", titles)
        self.assertIn("Annual Cultural Extravaganza", titles)

    def test_calendar_role_permissions_visibility(self):
        """Students only see published events; unapproved proposals are never shown."""
        # Unapproved draft event
        draft_event = Event.objects.create(
            manager=self.manager_user,
            category=self.cat_tech,
            title="Secret Internal Planning Session",
            venue="Room 0",
            start_time=datetime.now() + timedelta(days=1),
            end_time=datetime.now() + timedelta(days=1, hours=1),
            status="DRAFT"
        )

        # Student views calendar API
        self.client.login(username="student_ada", password="Password123!")
        resp = self.client.get("/api/calendar/events/")
        titles = [ev["title"] for ev in resp.json()["events"]]

        self.assertIn("AI Innovation Workshop", titles)
        self.assertNotIn("Secret Internal Planning Session", titles)
        self.assertNotIn("NextGen Computing Summit", titles) # Still a pending proposal

        # Admin sees everything including draft events
        self.client.login(username="admin_boss", password="Password123!")
        resp_admin = self.client.get("/api/calendar/events/")
        admin_titles = [ev["title"] for ev in resp_admin.json()["events"]]
        self.assertIn("Secret Internal Planning Session", admin_titles)

    def test_calendar_filtering_by_category_and_status(self):
        """API correctly filters calendar events by category slug and status."""
        # Filter by cultural
        resp_cult = self.client.get("/api/calendar/events/?category=cultural-fest")
        self.assertEqual(resp_cult.status_code, 200)
        cult_titles = [ev["title"] for ev in resp_cult.json()["events"]]
        self.assertIn("Annual Cultural Extravaganza", cult_titles)
        self.assertNotIn("AI Innovation Workshop", cult_titles)

        # Filter by technology
        resp_tech = self.client.get("/api/calendar/events/?category=technology-ai")
        tech_titles = [ev["title"] for ev in resp_tech.json()["events"]]
        self.assertIn("AI Innovation Workshop", tech_titles)
        self.assertNotIn("Annual Cultural Extravaganza", tech_titles)

    def test_calendar_handles_multiday_and_empty_dates_gracefully(self):
        """Multi-day events carry start_date and end_date properly."""
        resp = self.client.get("/api/calendar/events/")
        data = resp.json()["events"]
        multiday = next(ev for ev in data if ev["title"] == "Annual Cultural Extravaganza")

        self.assertNotEqual(multiday["start_date"], multiday["end_date"])
        self.assertIsNotNone(multiday["url"])
