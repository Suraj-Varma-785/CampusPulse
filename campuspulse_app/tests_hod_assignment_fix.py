"""
CampusPulse - Tests for Admin HOD Assignment, Replacement, Removal, and Permissions
Verifies the fix for the HOD assignment bug and downstream workflow integrity.
"""

from django.test import TestCase, Client
from django.utils import timezone
from datetime import timedelta
from campuspulse_app.models import (
    User, Department, Category, EventProposal, Notification, AuditLog
)


class HODAssignmentRegressionTests(TestCase):

    def setUp(self):
        self.client = Client()

        # Create Departments
        self.dept_cse = Department.objects.create(name="Computer Science & Engineering", code="CSE")
        self.dept_mech = Department.objects.create(name="Mechanical Engineering", code="MECH")

        # Admin user
        self.admin_user = User.objects.create_superuser(
            username="admin_user", email="admin.test@campus.edu", password="Password123!",
            full_name="System Admin", role="ADMIN"
        )

        # Faculty / Coordinator candidates
        self.candidate1 = User.objects.create_user(
            username="faculty_alan", email="alan.turing@campus.edu", password="Password123!",
            full_name="Dr. Alan Turing", role="EVENT_COORDINATOR", department="Computer Science & Engineering",
            department_ref=self.dept_cse
        )
        self.candidate2 = User.objects.create_user(
            username="faculty_barbara", email="barbara.liskov@campus.edu", password="Password123!",
            full_name="Dr. Barbara Liskov", role="EVENT_COORDINATOR", department="Computer Science & Engineering",
            department_ref=self.dept_cse
        )

        # Student user (ineligible)
        self.student_user = User.objects.create_user(
            username="student_user", email="student.test@campus.edu", password="Password123!",
            full_name="Student Test", role="STUDENT"
        )

        # Event category
        self.category = Category.objects.create(slug="academic", name="Academic", icon="book")

    def test_successful_hod_assignment_persists(self):
        """Admin assigns a user as HOD, verifying database persistence and role update."""
        self.client.login(username=self.admin_user.email, password="Password123!")
        
        response = self.client.post('/admin-portal/departments/', {
            'action': 'assign_hod',
            'department_id': self.dept_cse.id,
            'hod_id': self.candidate1.id,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        
        # Verify persistence in database
        self.dept_cse.refresh_from_db()
        self.candidate1.refresh_from_db()

        self.assertEqual(self.dept_cse.hod, self.candidate1)
        self.assertEqual(self.candidate1.role, 'HOD')
        self.assertEqual(self.candidate1.department_ref, self.dept_cse)
        self.assertTrue(self.candidate1.is_hod)

        # Verify audit log & notification
        self.assertTrue(AuditLog.objects.filter(target_type='Department', target_id=self.dept_cse.id, action='HOD_ASSIGNED').exists())
        self.assertTrue(Notification.objects.filter(recipient=self.candidate1, notification_type='ROLE_ASSIGNMENT').exists())

    def test_hod_replacement_cleans_up_previous_hod(self):
        """Replacing an existing HOD safely transitions old HOD and updates permissions."""
        # Initial assignment
        self.dept_cse.hod = self.candidate1
        self.dept_cse.save()
        self.candidate1.role = 'HOD'
        self.candidate1.save()

        self.client.login(username=self.admin_user.email, password="Password123!")

        # Replace candidate1 with candidate2
        response = self.client.post('/admin-portal/departments/', {
            'action': 'assign_hod',
            'department_id': self.dept_cse.id,
            'hod_id': self.candidate2.id,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.dept_cse.refresh_from_db()
        self.candidate1.refresh_from_db()
        self.candidate2.refresh_from_db()

        self.assertEqual(self.dept_cse.hod, self.candidate2)
        self.assertEqual(self.candidate2.role, 'HOD')
        # Old HOD is demoted back to EVENT_COORDINATOR since they head no other department
        self.assertEqual(self.candidate1.role, 'EVENT_COORDINATOR')

    def test_hod_removal(self):
        """Admin can remove an HOD assignment by submitting an empty hod_id."""
        self.dept_cse.hod = self.candidate1
        self.dept_cse.save()
        self.candidate1.role = 'HOD'
        self.candidate1.save()

        self.client.login(username=self.admin_user.email, password="Password123!")

        response = self.client.post('/admin-portal/departments/', {
            'action': 'assign_hod',
            'department_id': self.dept_cse.id,
            'hod_id': '',
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.dept_cse.refresh_from_db()
        self.candidate1.refresh_from_db()

        self.assertIsNone(self.dept_cse.hod)
        self.assertEqual(self.candidate1.role, 'EVENT_COORDINATOR')

    def test_invalid_user_and_department(self):
        """Nonexistent user or department IDs fail gracefully without 500 error."""
        self.client.login(username=self.admin_user.email, password="Password123!")

        # Nonexistent department
        response = self.client.post('/admin-portal/departments/', {
            'action': 'assign_hod',
            'department_id': 99999,
            'hod_id': self.candidate1.id,
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        # Nonexistent user
        response = self.client.post('/admin-portal/departments/', {
            'action': 'assign_hod',
            'department_id': self.dept_cse.id,
            'hod_id': 88888,
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.dept_cse.refresh_from_db()
        self.assertIsNone(self.dept_cse.hod)

    def test_unauthorized_user_cannot_assign_hod(self):
        """Non-admin users (students/coordinators) are rejected from assigning HODs."""
        self.client.login(username=self.student_user.email, password="Password123!")
        
        response = self.client.post('/admin-portal/departments/', {
            'action': 'assign_hod',
            'department_id': self.dept_cse.id,
            'hod_id': self.candidate1.id,
        })
        self.assertEqual(response.status_code, 403)
        self.dept_cse.refresh_from_db()
        self.assertIsNone(self.dept_cse.hod)

    def test_assigned_hod_dashboard_access_and_proposal_visibility(self):
        """Assigned HOD can access HOD dashboard and view their department's proposals."""
        # Assign candidate1 to CSE
        self.dept_cse.hod = self.candidate1
        self.dept_cse.save()
        self.candidate1.role = 'HOD'
        self.candidate1.save()

        # Create proposal in CSE
        now = timezone.now()
        proposal_cse = EventProposal.objects.create(
            coordinator=self.candidate2,
            department=self.dept_cse,
            category=self.category,
            title="CSE Tech Symposium",
            objectives="Advanced Computing",
            description="Symposium Description",
            proposed_date=(now + timedelta(days=10)).date(),
            start_time=now + timedelta(days=10),
            end_time=now + timedelta(days=10, hours=3),
            venue="Seminar Hall 1",
            status="SUBMITTED",
            assigned_hod=self.candidate1
        )

        # Create proposal in MECH (different department)
        proposal_mech = EventProposal.objects.create(
            coordinator=self.candidate2,
            department=self.dept_mech,
            category=self.category,
            title="Robotics & Mechanics Workshop",
            objectives="Mechatronics",
            description="Workshop Description",
            proposed_date=(now + timedelta(days=12)).date(),
            start_time=now + timedelta(days=12),
            end_time=now + timedelta(days=12, hours=4),
            venue="Mechanical Lab",
            status="SUBMITTED"
        )

        # Log in as candidate1 (HOD of CSE)
        self.client.login(username=self.candidate1.email, password="Password123!")
        response = self.client.get('/hod/dashboard/')
        self.assertEqual(response.status_code, 200)

        # Check proposal visibility: CSE is visible, MECH is NOT visible
        proposals_in_context = list(response.context['proposals'])
        self.assertIn(proposal_cse, proposals_in_context)
        self.assertNotIn(proposal_mech, proposals_in_context)

        # Attempt to access review for MECH proposal -> Forbidden
        review_mech_resp = self.client.get(f'/hod/proposals/{proposal_mech.id}/review/')
        self.assertEqual(review_mech_resp.status_code, 403)

        # Review for CSE proposal -> 200 OK
        review_cse_resp = self.client.get(f'/hod/proposals/{proposal_cse.id}/review/')
        self.assertEqual(review_cse_resp.status_code, 200)

    def test_coordinator_cannot_approve_own_proposal(self):
        """Event coordinator assigned as HOD cannot approve their own submitted proposal."""
        self.dept_cse.hod = self.candidate1
        self.dept_cse.save()
        self.candidate1.role = 'HOD'
        self.candidate1.save()

        now = timezone.now()
        own_proposal = EventProposal.objects.create(
            coordinator=self.candidate1, # Self submission
            department=self.dept_cse,
            category=self.category,
            title="Autonomous Systems Lecture",
            objectives="Robotics",
            description="Description",
            proposed_date=(now + timedelta(days=15)).date(),
            start_time=now + timedelta(days=15),
            end_time=now + timedelta(days=15, hours=2),
            venue="Seminar Hall 2",
            status="SUBMITTED",
            assigned_hod=self.candidate1
        )

        self.client.login(username=self.candidate1.email, password="Password123!")
        response = self.client.post(f'/hod/proposals/{own_proposal.id}/review/', {
            'action': 'approve'
        }, follow=True)

        own_proposal.refresh_from_db()
        self.assertEqual(own_proposal.status, 'SUBMITTED') # Must NOT be APPROVED
