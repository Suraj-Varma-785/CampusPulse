"""
Seed Demonstration Policies — Synthetic Research Configuration.
Provides the 15 research policy rules (R01–R15) and their dependency DAG.
Clearly labeled as synthetic demonstration policies with administrator-controlled toggles.
"""

from typing import List, Dict, Any
from dehv.models import (
    InstitutionalPolicy, PolicyDependency, PolicyCategory, PolicySeverity
)

DEMO_POLICIES_SPEC = [
    {
        "policy_id": "R01",
        "name": "Budget Itemization Consistency",
        "description": "Itemized expenditure line items must equal declared gross estimated budget within rounding tolerance.",
        "category": PolicyCategory.FINANCIAL,
        "rule_type": "BUDGET_ITEMIZATION",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {"tolerance": 1.0},
        "source_justification": "Institutional Financial Governance Manual (Clause 4.1)",
        "dependencies": [],
    },
    {
        "policy_id": "R02",
        "name": "Event Time Chronology",
        "description": "Scheduled event end time must strictly occur after the event start time.",
        "category": PolicyCategory.TEMPORAL,
        "rule_type": "EVENT_TIME_VALIDITY",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Institutional Scheduling Regulations (Clause 2.3)",
        "dependencies": [],
    },
    {
        "policy_id": "R03",
        "name": "Submission Lead Time Precedence",
        "description": "Proposed event date must occur after or at the proposal submission date.",
        "category": PolicyCategory.TEMPORAL,
        "rule_type": "EVENT_CHRONOLOGY",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Prior-Approval Governance Guideline (Clause 1.2)",
        "dependencies": [],
    },
    {
        "policy_id": "R04",
        "name": "Venue Availability & Collision Verification",
        "description": "Requested venue must not conflict with existing authorized venue booking snapshots during scheduled hours.",
        "category": PolicyCategory.VENUE,
        "rule_type": "VENUE_COLLISION",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Campus Facilities Reservation SOP (Section 3)",
        "dependencies": ["R02"],  # Gated by valid interval
    },
    {
        "policy_id": "R05",
        "name": "Semantic Category Consistency",
        "description": "Stated educational objectives and description must be semantically consistent with the declared event category.",
        "category": PolicyCategory.SEMANTIC,
        "rule_type": "SEMANTIC_CONSISTENCY",
        "severity": PolicySeverity.ADVISORY,
        "parameters": {"entailment_threshold": 0.50},
        "source_justification": "Academic Affairs Classification Guidelines (Clause 5.4)",
        "dependencies": [],
    },
    {
        "policy_id": "R06",
        "name": "Crowd Safety & Logistics Plan",
        "description": "Events exceeding 200 expected attendees must include a formal crowd-management and safety plan.",
        "category": PolicyCategory.SAFETY,
        "rule_type": "CROWD_SAFETY",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {"attendee_threshold": 200},
        "source_justification": "Campus Safety & Security Directives (Clause 8.1)",
        "dependencies": [],
    },
    {
        "policy_id": "R07",
        "name": "Department Budget Cap Verification",
        "description": "Proposed gross expenditure must not exceed the department's authorized ceiling.",
        "category": PolicyCategory.FINANCIAL,
        "rule_type": "DEPARTMENT_BUDGET_CAP",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {"fallback_cap": 75000.0},
        "source_justification": "Annual Departmental Expenditure Allocations",
        "dependencies": [],
    },
    {
        "policy_id": "R08",
        "name": "External Speaker Confirmation",
        "description": "Events featuring external guest resource persons must provide official speaker confirmation records.",
        "category": PolicyCategory.SPEAKER,
        "rule_type": "EXTERNAL_SPEAKER_CONFIRMATION",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Invited Dignitaries & Speakers Protocol",
        "dependencies": [],
    },
    {
        "policy_id": "R09",
        "name": "Venue Capacity Compliance",
        "description": "Expected attendee headcount must not exceed verified physical venue seating capacity.",
        "category": PolicyCategory.VENUE,
        "rule_type": "VENUE_CAPACITY",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Fire Safety & Physical Infrastructure Standards",
        "dependencies": [],
    },
    {
        "policy_id": "R10",
        "name": "Sponsorship Deduction Confirmation",
        "description": "Claimed external sponsorship deduction amounts must be corroborated by official sponsor commitment letters.",
        "category": PolicyCategory.SPONSORSHIP,
        "rule_type": "SPONSORSHIP_CONFIRMATION",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Institutional Sponsorship Acceptance Regulations",
        "dependencies": [],
    },
    {
        "policy_id": "R11",
        "name": "Net Institutional Expenditure Implication",
        "description": "Determines whether net university expenditure (gross budget minus verified sponsorship) exceeds INR 50,000.",
        "category": PolicyCategory.FINANCIAL,
        "rule_type": "NET_FINANCE_THRESHOLD",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {"threshold": 50000.0},
        "source_justification": "Institutional Financial Authority Delegation (Threshold 50k)",
        "dependencies": ["R01", "R10"],  # Depends on valid budget itemization and sponsorship facts
    },
    {
        "policy_id": "R12",
        "name": "Mandatory Finance Office Approval",
        "description": "Events exceeding net INR 50,000 must obtain formal written approval from the Finance Office / Dean.",
        "category": PolicyCategory.APPROVALS,
        "rule_type": "FINANCE_APPROVAL_VERIFICATION",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {"threshold": 50000.0},
        "source_justification": "Institutional Financial Regulations (Rule 12.2)",
        "dependencies": ["R11"],  # Applicable only if R11 threshold triggered
    },
    {
        "policy_id": "R13",
        "name": "Approval Reference Registration",
        "description": "Formal finance approval must be logged with an official registration reference in the institutional register.",
        "category": PolicyCategory.APPROVALS,
        "rule_type": "APPROVAL_REGISTRATION",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Central Administrative Document Registration System",
        "dependencies": ["R12"],  # Applicable only if R12 approval confirmed
    },
    {
        "policy_id": "R14",
        "name": "Expenditure Release Authorization",
        "description": "Formal expenditure release authorization must be granted by the Accounts section.",
        "category": PolicyCategory.APPROVALS,
        "rule_type": "EXPENDITURE_RELEASE",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Institutional Fund Disbursement Protocols",
        "dependencies": ["R13"],  # Applicable only if R13 registered
    },
    {
        "policy_id": "R15",
        "name": "External Speaker Travel Clearance",
        "description": "Confirmed on-site visiting external speakers must have institutional travel clearance documentation.",
        "category": PolicyCategory.SPEAKER,
        "rule_type": "TRAVEL_CLEARANCE",
        "severity": PolicySeverity.MANDATORY,
        "parameters": {},
        "source_justification": "Visiting Faculty & Guest Speaker Travel Directives",
        "dependencies": ["R08"],  # Applicable only if R08 external speaker confirmed
    },
]


class SeedDemonstrationPolicies:
    """Creates or resets the 15 synthetic demonstration policies."""

    @classmethod
    def seed_demo_policies(cls, activate_all: bool = True) -> int:
        created_or_updated = 0
        policy_lookup = {}

        for spec in DEMO_POLICIES_SPEC:
            pol, created = InstitutionalPolicy.objects.update_or_create(
                policy_id=spec["policy_id"],
                defaults={
                    "name": spec["name"],
                    "description": spec["description"],
                    "category": spec["category"],
                    "rule_type": spec["rule_type"],
                    "severity": spec["severity"],
                    "parameters": spec["parameters"],
                    "is_active": activate_all,
                    "is_demonstration": True,
                    "version": 1,
                    "source_justification": spec["source_justification"],
                }
            )
            policy_lookup[pol.policy_id] = pol
            created_or_updated += 1

        # Create DAG dependency edges
        for spec in DEMO_POLICIES_SPEC:
            child = policy_lookup[spec["policy_id"]]
            for parent_id in spec.get("dependencies", []):
                parent = policy_lookup.get(parent_id)
                if parent:
                    PolicyDependency.objects.get_or_create(
                        parent_policy=parent,
                        child_policy=child,
                        defaults={
                            "dependency_type": "PREREQUISITE",
                            "description": f"{parent.policy_id} prerequisite gating for {child.policy_id}"
                        }
                    )

        return created_or_updated
