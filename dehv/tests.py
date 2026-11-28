"""
Comprehensive Automated Test Suite for DEHV Neuro-Symbolic Verification Subsystem.
Tests four-valued Belnap-Dunn logic, Moore interval arithmetic, DAG prerequisite propagation,
policy governance, evidence management, coordinator workflows, and HOD advisory integration.
"""

from datetime import datetime, timedelta
from django.test import TestCase, Client
from django.utils import timezone

from campuspulse_app.models import User, Department, Category, EventProposal
from dehv.models import (
    InstitutionalPolicy, PolicyDependency, ProposalEvidence,
    VerificationRun, VerificationResult, VerificationState, BelnapState,
    EvidenceType, EvidenceSource, PolicyCategory, PolicySeverity
)
from dehv.services.logic import BelnapLogic
from dehv.services.numerical import NumericalInterval, NumericalVerifier
from dehv.services.temporal import TemporalVerifier
from dehv.services.dependency_graph import DependencyGraphManager
from dehv.services.applicability import ApplicabilityEvaluator
from dehv.services.propagation import UncertaintyPropagator
from dehv.services.semantic import RefinedSemanticVerifier
from dehv.services.verifier import DEHVVerifier
from dehv.services.seed_policies import SeedDemonstrationPolicies, DEMO_POLICIES_SPEC


class DEHVLogicAndIntervalUnitTests(TestCase):
    """Unit tests for Belnap-Dunn four-valued logic and Moore interval arithmetic."""

    def test_belnap_logic_operators(self):
        # Truth values: TRUE=(1,0), FALSE=(0,1), UNKNOWN=(0,0), CONFLICTING=(1,1)
        self.assertEqual(BelnapLogic.b_not(BelnapState.TRUE), BelnapState.FALSE)
        self.assertEqual(BelnapLogic.b_not(BelnapState.FALSE), BelnapState.TRUE)
        self.assertEqual(BelnapLogic.b_not(BelnapState.UNKNOWN), BelnapState.UNKNOWN)
        self.assertEqual(BelnapLogic.b_not(BelnapState.CONFLICTING), BelnapState.CONFLICTING)

        # Conjunction (meet under <=t)
        self.assertEqual(BelnapLogic.b_and(BelnapState.TRUE, BelnapState.FALSE), BelnapState.FALSE)
        self.assertEqual(BelnapLogic.b_and(BelnapState.TRUE, BelnapState.UNKNOWN), BelnapState.UNKNOWN)
        self.assertEqual(BelnapLogic.b_and(BelnapState.FALSE, BelnapState.UNKNOWN), BelnapState.FALSE)
        self.assertEqual(BelnapLogic.b_and(BelnapState.TRUE, BelnapState.CONFLICTING), BelnapState.CONFLICTING)

        # Disjunction (join under <=t)
        self.assertEqual(BelnapLogic.b_or(BelnapState.TRUE, BelnapState.FALSE), BelnapState.TRUE)
        self.assertEqual(BelnapLogic.b_or(BelnapState.FALSE, BelnapState.UNKNOWN), BelnapState.UNKNOWN)

        # Knowledge join (<=k)
        self.assertEqual(BelnapLogic.b_join(BelnapState.TRUE, BelnapState.FALSE), BelnapState.CONFLICTING)
        self.assertEqual(BelnapLogic.b_join(BelnapState.UNKNOWN, BelnapState.TRUE), BelnapState.TRUE)

    def test_belnap_from_bool_collection(self):
        self.assertEqual(BelnapLogic.from_bool_collection([]), BelnapState.UNKNOWN)
        self.assertEqual(BelnapLogic.from_bool_collection([True, True]), BelnapState.TRUE)
        self.assertEqual(BelnapLogic.from_bool_collection([False]), BelnapState.FALSE)
        self.assertEqual(BelnapLogic.from_bool_collection([True, False]), BelnapState.CONFLICTING)

    def test_moore_interval_arithmetic(self):
        ival_budget = NumericalInterval(40000.0, 80000.0)
        self.assertFalse(ival_budget.is_exact())
        self.assertTrue(ival_budget.contains(50000.0))

        # Threshold evaluation: threshold 50,000 lies inside [40k, 80k] -> UNKNOWN
        self.assertEqual(ival_budget.evaluate_greater_than(50000.0), BelnapState.UNKNOWN)
        # Threshold 30,000 is strictly below low bound 40,000 -> definitely TRUE
        self.assertEqual(ival_budget.evaluate_greater_than(30000.0), BelnapState.TRUE)
        # Threshold 90,000 is strictly above high bound 80,000 -> definitely FALSE
        self.assertEqual(ival_budget.evaluate_greater_than(90000.0), BelnapState.FALSE)

    def test_outcome_invariant_net_threshold_resolution(self):
        # Case 1: Gross 80k, missing sponsorship of 40k, threshold 50k
        # Feasible net: [40k, 80k] -> threshold outcome diverges across worlds -> UNKNOWN
        state, net_vals = NumericalVerifier.evaluate_net_expenditure_threshold(
            gross_budget=80000.0,
            itemization_valid=True,
            claimed_sponsorship=40000.0,
            sponsor_evidence_state=BelnapState.UNKNOWN,
            threshold=50000.0
        )
        self.assertEqual(state, BelnapState.UNKNOWN)
        self.assertEqual(net_vals, [40000.0, 80000.0])

        # Case 2: Gross 120k, missing sponsorship of 40k, threshold 50k
        # Feasible net: [80k, 120k] -> ALL feasible worlds exceed 50k!
        # OUTCOME INVARIANCE establishes TRUE despite missing sponsorship!
        state_inv, net_vals_inv = NumericalVerifier.evaluate_net_expenditure_threshold(
            gross_budget=120000.0,
            itemization_valid=True,
            claimed_sponsorship=40000.0,
            sponsor_evidence_state=BelnapState.UNKNOWN,
            threshold=50000.0
        )
        self.assertEqual(state_inv, BelnapState.TRUE)
        self.assertEqual(net_vals_inv, [80000.0, 120000.0])

    def test_dag_cycle_detection(self):
        # Valid acyclic policies
        policies = [
            {"policy_id": "A", "dependencies": []},
            {"policy_id": "B", "dependencies": ["A"]},
            {"policy_id": "C", "dependencies": ["B"]},
        ]
        mgr = DependencyGraphManager(policies)
        self.assertFalse(mgr.has_cycles())
        self.assertEqual(mgr.get_topological_order(), ["A", "B", "C"])

        # Cyclic policies: A -> B -> C -> A
        cyclic_policies = [
            {"policy_id": "A", "dependencies": ["C"]},
            {"policy_id": "B", "dependencies": ["A"]},
            {"policy_id": "C", "dependencies": ["B"]},
        ]
        mgr_cyclic = DependencyGraphManager(cyclic_policies)
        self.assertTrue(mgr_cyclic.has_cycles())
        with self.assertRaises(ValueError):
            mgr_cyclic.get_topological_order()


class DEHVIntegrationAndEndToEndScenarioTests(TestCase):
    """End-to-end integration and workflow scenario tests."""

    def setUp(self):
        self.client = Client()

        # Seed demonstration policies
        SeedDemonstrationPolicies.seed_demo_policies(activate_all=True)

        # Department & Category
        self.dept = Department.objects.create(name="Computer Science & Engineering", code="CSE")
        self.category_tech = Category.objects.create(slug="technical", name="Technical", icon="cpu")
        self.category_cultural = Category.objects.create(slug="cultural", name="Cultural", icon="music")

        # Users
        self.admin = User.objects.create_superuser(
            username="admin_user", email="admin@campus.edu", password="Password123!",
            full_name="System Admin", role="ADMIN"
        )
        self.hod = User.objects.create_user(
            username="hod_user", email="hod@campus.edu", password="Password123!",
            full_name="Prof. Charles Babbage", role="HOD", department_ref=self.dept
        )
        self.dept.hod = self.hod
        self.dept.save()

        self.coordinator = User.objects.create_user(
            username="coord_user", email="coord@campus.edu", password="Password123!",
            full_name="Dr. Ada Lovelace", role="EVENT_COORDINATOR", department_ref=self.dept
        )

        self.student = User.objects.create_user(
            username="student_user", email="student@campus.edu", password="Password123!",
            full_name="Student Linus", role="STUDENT"
        )

    def test_scenario_2_fully_compliant_proposal(self):
        """Scenario 2: Fully compliant event proposal satisfying demonstration policies."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="National Robotics & Autonomous Systems Workshop",
            objectives="Hands-on training in ROS2, autonomous navigation, and robotic perception.",
            description="A comprehensive technical workshop with robotics hardware demonstrations.",
            intended_audience="Engineering Students",
            expected_attendees=150,  # <= 200, so R06 is exempt
            proposed_date=(now + timedelta(days=20)).date(),
            start_time=now + timedelta(days=20, hours=2),
            end_time=now + timedelta(days=20, hours=8),  # Strictly after start
            venue="Robotics Innovation Lab",
            schedule_agenda="10:00 AM Registration\n11:00 AM ROS2 Intro\n02:00 PM Hardware Lab",
            speakers_guests="Internal Faculty Dr. Lovelace",  # Internal only, so R08/R15 exempt
            estimated_budget=25000.00,  # <= 50k, within 85k cap
            budget_breakdown="Hardware kits: INR 15000\nRefreshments: INR 7000\nContingency: INR 3000",  # Sum = 25000
            safety_logistics="Campus first aid certified personnel on standby.",
            additional_notes="Zero sponsorship claimed.",
            status="DRAFT"
        )

        # Add verified venue capacity record
        ProposalEvidence.objects.create(
            proposal=proposal,
            evidence_type=EvidenceType.VENUE_CAPACITY,
            source=EvidenceSource.DATABASE_RECORD,
            text_value="Lab certified seating capacity is 200.",
            numeric_value=200,
            is_verified=True
        )

        # Add clean venue booking snapshot
        ProposalEvidence.objects.create(
            proposal=proposal,
            evidence_type=EvidenceType.VENUE_BOOKING,
            source=EvidenceSource.ADMIN_CONFIRMED,
            text_value="Venue schedule is clear. No reservations recorded.",
            is_verified=True
        )

        verifier = DEHVVerifier()
        run, results = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)

        self.assertEqual(run.non_compliant_count, 0)
        self.assertEqual(run.conflicting_count, 0)
        self.assertEqual(run.unknown_count, 0)
        self.assertGreater(run.compliant_count, 0)
        self.assertEqual(run.summary_verdict, "ADVISORY PASS: All applicable requirements verified.")

        # Check R01, R02, R03, R04, R05, R07, R09 are Compliant
        results_map = {r.requirement_id: r.state for r in results}
        self.assertEqual(results_map["R01"], VerificationState.COMPLIANT)
        self.assertEqual(results_map["R02"], VerificationState.COMPLIANT)
        self.assertEqual(results_map["R03"], VerificationState.COMPLIANT)
        self.assertEqual(results_map["R04"], VerificationState.COMPLIANT)
        self.assertEqual(results_map["R05"], VerificationState.COMPLIANT)
        self.assertEqual(results_map["R07"], VerificationState.COMPLIANT)
        self.assertEqual(results_map["R09"], VerificationState.COMPLIANT)
        # Exempt policies
        self.assertEqual(results_map["R06"], VerificationState.NOT_APPLICABLE)
        self.assertEqual(results_map["R08"], VerificationState.NOT_APPLICABLE)
        self.assertEqual(results_map["R12"], VerificationState.NOT_APPLICABLE)
        self.assertEqual(results_map["R15"], VerificationState.NOT_APPLICABLE)

    def test_scenario_3_missing_sponsorship_evidence_preserves_uncertainty(self):
        """Scenario 3: Sponsorship claimed but evidence is missing -> UNKNOWN in R10 and R11."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="AI Hackathon with Industry Sponsorship",
            objectives="Collaborative AI programming sprint.",
            description="Hackathon challenge with industrial partners.",
            expected_attendees=120,
            proposed_date=(now + timedelta(days=25)).date(),
            start_time=now + timedelta(days=25, hours=2),
            end_time=now + timedelta(days=25, hours=10),
            venue="Auditorium",
            estimated_budget=80000.00,
            budget_breakdown="Cloud compute: INR 40000\nPrizes: INR 40000",
            additional_notes="Sponsorship deduction: INR 40000 from AlphaCorp.",
            status="DRAFT"
        )

        verifier = DEHVVerifier()
        run, results = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        results_map = {r.requirement_id: r.state for r in results}

        # R10 must be UNKNOWN (sponsorship claimed but no confirmation record)
        self.assertEqual(results_map["R10"], VerificationState.UNKNOWN)
        # R11 must be UNKNOWN (feasible net ranges from 40k to 80k across 50k threshold)
        self.assertEqual(results_map["R11"], VerificationState.UNKNOWN)

    def test_scenario_4_contradictory_administrative_records(self):
        """Scenario 4: Opposing evidence records produce CONFLICTING outcome."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="External Industry Keynote Lecture",
            objectives="Keynote presentation by visiting industrialist.",
            description="Lecture series.",
            expected_attendees=100,
            proposed_date=(now + timedelta(days=15)).date(),
            start_time=now + timedelta(days=15, hours=2),
            end_time=now + timedelta(days=15, hours=4),
            venue="Lecture Hall A",
            speakers_guests="External Guest Speaker Dr. Roberts",
            estimated_budget=10000.00,
            budget_breakdown="Honorarium: INR 10000",
            status="DRAFT"
        )

        # Record 1: Speaker confirmed attendance
        ProposalEvidence.objects.create(
            proposal=proposal,
            evidence_type=EvidenceType.SPEAKER,
            source=EvidenceSource.ADMIN_CONFIRMED,
            text_value="Speaker Dr. Roberts confirmed attendance by formal letter.",
            boolean_indicator=True
        )
        # Record 2: Speaker declined / cancelled attendance
        ProposalEvidence.objects.create(
            proposal=proposal,
            evidence_type=EvidenceType.SPEAKER,
            source=EvidenceSource.ADMIN_CONFIRMED,
            text_value="Speaker Dr. Roberts sent email declining attendance due to conflict.",
            boolean_indicator=False
        )

        verifier = DEHVVerifier()
        run, results = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        results_map = {r.requirement_id: r.state for r in results}

        # R08 must evaluate to CONFLICTING, and propagate CONFLICTING to dependent R15
        self.assertEqual(results_map["R08"], VerificationState.CONFLICTING)
        self.assertEqual(results_map["R15"], VerificationState.CONFLICTING)
        self.assertEqual(run.conflicting_count, 2)

    def test_scenario_5_non_compliant_venue_capacity(self):
        """Scenario 5: Expected attendance strictly exceeds verified venue capacity."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="Annual Engineering Symposium",
            objectives="Technical conference.",
            description="Symposium description.",
            expected_attendees=350,  # 350 attendees
            proposed_date=(now + timedelta(days=30)).date(),
            start_time=now + timedelta(days=30, hours=2),
            end_time=now + timedelta(days=30, hours=6),
            venue="Mini Auditorium",
            estimated_budget=20000.00,
            budget_breakdown="Kits: INR 20000",
            status="DRAFT"
        )

        # Venue capacity is only 200
        ProposalEvidence.objects.create(
            proposal=proposal,
            evidence_type=EvidenceType.VENUE_CAPACITY,
            source=EvidenceSource.DATABASE_RECORD,
            text_value="Mini Auditorium capacity is 200 seats.",
            numeric_value=200
        )

        verifier = DEHVVerifier()
        run, results = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        results_map = {r.requirement_id: r.state for r in results}

        self.assertEqual(results_map["R09"], VerificationState.NON_COMPLIANT)
        self.assertGreater(run.non_compliant_count, 0)

    def test_scenario_7_coordinator_correction_workflow(self):
        """Scenario 7: Coordinator corrects a defect, re-verifies, and gets updated report."""
        now = timezone.now()
        # Initial proposal with budget mismatch (Gross 50k vs Itemized 30k)
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="Cloud Architecture Workshop",
            objectives="Cloud systems.",
            description="Description.",
            expected_attendees=50,
            proposed_date=(now + timedelta(days=10)).date(),
            start_time=now + timedelta(days=10, hours=1),
            end_time=now + timedelta(days=10, hours=5),
            venue="Computer Lab 1",
            estimated_budget=50000.00,
            budget_breakdown="Voucher subscriptions: INR 30000",  # Discrepancy!
            status="DRAFT"
        )

        verifier = DEHVVerifier()
        run1, results1 = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        results1_map = {r.requirement_id: r.state for r in results1}
        self.assertEqual(results1_map["R01"], VerificationState.NON_COMPLIANT)

        # Coordinator corrects itemized budget
        proposal.budget_breakdown = "Voucher subscriptions: INR 30000\nHardware lab access: INR 20000"
        proposal.save()

        # Re-verify
        run2, results2 = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        results2_map = {r.requirement_id: r.state for r in results2}
        self.assertEqual(results2_map["R01"], VerificationState.COMPLIANT)

        # Run 1 is now marked is_current=False, Run 2 is current
        run1.refresh_from_db()
        run2.refresh_from_db()
        self.assertFalse(run1.is_current)
        self.assertTrue(run2.is_current)

    def test_scenario_8_hod_review_and_revision_with_findings(self):
        """Scenario 8: HOD accesses review page, DEHV findings are visible, and can request revision."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="Robotics Invitational",
            objectives="Competitive robotics.",
            description="Tournament.",
            expected_attendees=100,
            proposed_date=(now + timedelta(days=14)).date(),
            start_time=now + timedelta(days=14, hours=2),
            end_time=now + timedelta(days=14, hours=6),
            venue="Indoor Sports Hall",
            estimated_budget=40000.00,
            budget_breakdown="Arena setup: INR 40000",
            status="SUBMITTED",
            assigned_hod=self.hod
        )

        # Log in as HOD
        self.client.login(username=self.hod.email, password="Password123!")
        response = self.client.get(f'/hod/proposals/{proposal.id}/review/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('latest_run', response.context)
        self.assertIn('dehv_results', response.context)

        # HOD requests revision with notes
        rev_resp = self.client.post(f'/hod/proposals/{proposal.id}/review/', {
            'action': 'revision',
            'reason': 'Please upload confirmed venue reservation snapshot.'
        }, follow=True)
        self.assertEqual(rev_resp.status_code, 200)

        proposal.refresh_from_db()
        self.assertEqual(proposal.status, 'REVISION_REQUESTED')
        self.assertIn('Please upload confirmed venue reservation', proposal.revision_notes)

    def test_scenario_9_policy_configuration_change_preserves_historical_snapshots(self):
        """Scenario 9: Admin edits policy threshold; historical verification run remains unchanged."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="Department Coding Contest",
            objectives="Coding challenge.",
            description="Contest.",
            expected_attendees=80,
            proposed_date=(now + timedelta(days=15)).date(),
            start_time=now + timedelta(days=15, hours=2),
            end_time=now + timedelta(days=15, hours=5),
            venue="Lab 3",
            estimated_budget=60000.00,  # 60k
            budget_breakdown="Prizes: INR 60000",
            status="DRAFT"
        )

        verifier = DEHVVerifier()
        run1, results1 = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)

        # Historical run snapshot
        self.assertEqual(run1.policy_version_snapshot, 1)

        # Admin updates policy R07 version
        pol_r07 = InstitutionalPolicy.objects.get(policy_id="R07")
        pol_r07.version = 2
        pol_r07.save()

        # Re-verify creates a new run with version 2, leaving run1 intact
        run2, results2 = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        run1.refresh_from_db()

        self.assertEqual(run1.policy_version_snapshot, 1)
        self.assertEqual(run2.policy_version_snapshot, 2)

    def test_scenario_10_semantic_service_unavailable_handled_gracefully(self):
        """Scenario 10: Semantic verifier in disabled or fallback mode handles gracefully without crashing."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="Campus Hackathon",
            objectives="Software development sprint.",
            description="Hackathon challenge.",
            expected_attendees=60,
            proposed_date=(now + timedelta(days=20)).date(),
            start_time=now + timedelta(days=20, hours=1),
            end_time=now + timedelta(days=20, hours=4),
            venue="Hall 2",
            estimated_budget=15000.00,
            budget_breakdown="Cloud vouchers: INR 15000",
            status="DRAFT"
        )

        # Initialize verifier with 'disabled' semantic mode
        disabled_semantic = RefinedSemanticVerifier(engine_type="disabled")
        verifier = DEHVVerifier(semantic_verifier=disabled_semantic, semantic_mode="disabled")

        run, results = verifier.verify_proposal(proposal=proposal, user=self.coordinator, persist=True)
        results_map = {r.requirement_id: r.state for r in results}

        # R05 returns UNKNOWN when disabled, with clear explanation
        self.assertEqual(results_map["R05"], VerificationState.UNKNOWN)
        r05_res = [r for r in results if r.requirement_id == "R05"][0]
        self.assertIn("Insufficient", r05_res.explanation)

    def test_unauthorized_user_cannot_access_report_or_evidence(self):
        """Security: Non-participating student cannot view or verify proposal."""
        now = timezone.now()
        proposal = EventProposal.objects.create(
            coordinator=self.coordinator,
            department=self.dept,
            category=self.category_tech,
            title="Private Staff Workshop",
            objectives="Internal faculty discussion.",
            description="Description.",
            expected_attendees=20,
            proposed_date=(now + timedelta(days=10)).date(),
            start_time=now + timedelta(days=10, hours=1),
            end_time=now + timedelta(days=10, hours=3),
            venue="Room 101",
            status="DRAFT"
        )

        self.client.login(username=self.student.email, password="Password123!")

        # Attempt to verify -> Forbidden
        verify_resp = self.client.post(f'/coordinator/proposals/{proposal.id}/verify/')
        self.assertEqual(verify_resp.status_code, 403)

        # Attempt to view report -> Forbidden
        report_resp = self.client.get(f'/coordinator/proposals/{proposal.id}/report/')
        self.assertEqual(report_resp.status_code, 403)

        # Attempt to access evidence -> Forbidden
        ev_resp = self.client.get(f'/coordinator/proposals/{proposal.id}/evidence/')
        self.assertEqual(ev_resp.status_code, 403)
