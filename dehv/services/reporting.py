"""
HOD Pre-Review Advisory Report & Coordinator Corrective Suggestions Generator.
Creates structured advisory summaries for administrative decision support.
"""

from typing import Dict, List, Any
import datetime as dt
from dehv.models import VerificationState


class HODReportGenerator:
    """Generates human-readable advisory pre-review reports for Heads of Department."""

    @staticmethod
    def generate_advisory_summary(results: List[Any]) -> Dict[str, Any]:
        """
        Organizes findings according to institutional review priorities:
        1. Contradictory evidence
        2. Non-compliant requirements
        3. Missing evidence (Unknown)
        4. Compliant requirements
        5. Not applicable requirements
        """
        conflicting = []
        non_compliant = []
        unknown = []
        compliant = []
        not_applicable = []
        recommendations = []

        for r in results:
            if r.state == VerificationState.CONFLICTING:
                conflicting.append(r)
                recommendations.append(f"Resolve Contradiction in {r.requirement_id} ({r.requirement_name}): {r.explanation}")
            elif r.state == VerificationState.NON_COMPLIANT:
                non_compliant.append(r)
                recommendations.append(f"Remediate Defect in {r.requirement_id} ({r.requirement_name}): {r.explanation}")
            elif r.state == VerificationState.UNKNOWN:
                unknown.append(r)
                recommendations.append(f"Request Missing Evidence for {r.requirement_id} ({r.requirement_name}): {r.explanation}")
            elif r.state == VerificationState.COMPLIANT:
                compliant.append(r)
            elif r.state == VerificationState.NOT_APPLICABLE:
                not_applicable.append(r)

        if non_compliant:
            summary = "ACTION REQUIRED: Proposal contains policy non-compliance."
            verdict_badge = "NON_COMPLIANT"
        elif conflicting:
            summary = "ACTION REQUIRED: Multi-source administrative records are in conflict."
            verdict_badge = "CONFLICTING"
        elif unknown:
            summary = "INCOMPLETE EVIDENCE: Supporting records pending verification."
            verdict_badge = "UNKNOWN"
        else:
            summary = "ADVISORY PASS: All applicable institutional checks verified."
            verdict_badge = "COMPLIANT"

        return {
            "summary_verdict": summary,
            "verdict_badge": verdict_badge,
            "conflicting": conflicting,
            "non_compliant": non_compliant,
            "unknown": unknown,
            "compliant": compliant,
            "not_applicable": not_applicable,
            "total_checks": len(results),
            "recommendations": recommendations,
        }


class CoordinatorSuggestionsGenerator:
    """Provides actionable remediation shortcuts and suggested actions for coordinators."""

    SUGGESTION_MAP = {
        "R01": {
            "action": "Edit itemized budget breakdown or declared gross expenditure so the totals match.",
            "field": "budget_breakdown",
            "section": "Budget Planning"
        },
        "R02": {
            "action": "Ensure the scheduled event end time strictly occurs after the start time.",
            "field": "end_time",
            "section": "Schedule & Timing"
        },
        "R03": {
            "action": "Set the proposed event date in advance according to institutional chronology rules.",
            "field": "start_time",
            "section": "Schedule & Timing"
        },
        "R04": {
            "action": "Select an alternative venue or adjust proposed hours to avoid scheduling collisions.",
            "field": "venue",
            "section": "Venue Selection"
        },
        "R05": {
            "action": "Align stated objectives and description with the selected event category.",
            "field": "objectives",
            "section": "Proposal Overview"
        },
        "R06": {
            "action": "Provide detailed crowd-management and safety logistics in the safety field.",
            "field": "safety_logistics",
            "section": "Logistics & Safety"
        },
        "R07": {
            "action": "Adjust the proposed budget to remain within the departmental expenditure limit.",
            "field": "estimated_budget",
            "section": "Budget Planning"
        },
        "R08": {
            "action": "Upload an official confirmation letter or email from the external speaker.",
            "field": "speakers_guests",
            "section": "Speakers & Guests"
        },
        "R09": {
            "action": "Reduce expected attendance or request a larger venue with verified capacity.",
            "field": "venue",
            "section": "Venue & Attendance"
        },
        "R10": {
            "action": "Upload official sponsorship confirmation or revise the claimed sponsorship deduction.",
            "field": "additional_notes",
            "section": "Sponsorship & Finance"
        },
        "R11": {
            "action": "Clarify sponsorship confirmation or adjust expenditure to determine net financial approval applicability.",
            "field": "estimated_budget",
            "section": "Financial Governance"
        },
        "R12": {
            "action": "Upload the Dean/Finance Office financial approval document.",
            "field": "supporting_document",
            "section": "Financial Governance"
        },
        "R13": {
            "action": "Record the official registration number / reference for the financial approval.",
            "field": "additional_notes",
            "section": "Financial Governance"
        },
        "R14": {
            "action": "Obtain expenditure release authorization from the Accounts division.",
            "field": "supporting_document",
            "section": "Financial Governance"
        },
        "R15": {
            "action": "Submit institutional travel clearance documentation for the visiting guest speaker.",
            "field": "speakers_guests",
            "section": "Speakers & Travel"
        },
    }

    @classmethod
    def get_action_for_requirement(cls, req_id: str, default_action: str = "") -> str:
        entry = cls.SUGGESTION_MAP.get(req_id)
        if entry:
            return entry["action"]
        return default_action or "Review and update the proposal details according to institutional policy."
