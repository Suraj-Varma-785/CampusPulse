"""
Prerequisite Evaluation and Applicability Logic for Institutional Requirements.
Determines whether a policy is active and mandatory, or demonstrably exempt (NOT_APPLICABLE).
"""

from typing import Dict, Any, Tuple, List, Optional
from dehv.models import BelnapState


class ApplicabilityEvaluator:
    """
    Evaluates whether an institutional requirement is active and mandatory,
    or whether the proposal is demonstrably exempt (NOT_APPLICABLE).
    """

    @staticmethod
    def evaluate_applicability(
        req_id: str,
        proposal_dict: Dict[str, Any],
        context: Dict[str, Any],
        policy_params: Optional[Dict[str, Any]] = None
    ) -> Tuple[BelnapState, List[str], str]:
        """
        Returns: (applicability_state, evidence_refs, explanation)
        applicability_state:
            TRUE -> definitely applicable
            FALSE -> definitely NOT_APPLICABLE
            UNKNOWN -> applicability is unresolved due to missing evidence
            CONFLICTING -> applicability is disputed due to contradictory evidence
        """
        params = policy_params or {}

        # R06: Crowd safety plan applies only if expected_attendees > threshold (default 200)
        if req_id == "R06":
            threshold = params.get("attendee_threshold", 200)
            attendees = proposal_dict.get("expected_attendees", 0)
            if attendees <= threshold:
                return BelnapState.FALSE, ["expected_attendees"], f"Attendees ({attendees}) <= {threshold}; crowd safety plan is exempt."
            return BelnapState.TRUE, ["expected_attendees"], f"Attendees ({attendees}) > {threshold}; crowd safety plan is mandatory."

        # R08: External speaker confirmation applies only if external speaker declared
        if req_id == "R08":
            speaker_text = str(proposal_dict.get("speakers_guests", "")).lower()
            if "external" in speaker_text:
                return BelnapState.TRUE, ["speakers_guests"], "External speaker declared; confirmation is mandatory."
            return BelnapState.FALSE, ["speakers_guests"], "Internal speaker only; external speaker confirmation is exempt."

        # R10: Claimed sponsorship confirmation applies only if claimed sponsorship > 0
        if req_id == "R10":
            from dehv.services.numerical import NumericalVerifier
            claim = NumericalVerifier.parse_claimed_sponsorship(proposal_dict.get("additional_notes", ""))
            if claim > 0:
                return BelnapState.TRUE, ["additional_notes"], f"Sponsorship deduction of INR {claim:.2f} claimed; confirmation is mandatory."
            return BelnapState.FALSE, ["additional_notes"], "No sponsorship deduction claimed; confirmation is exempt."

        # R12: Mandatory finance approval applies if net expenditure threshold exceeded
        if req_id == "R12":
            net_thresh_state = context.get("net_threshold_state", BelnapState.UNKNOWN)
            thresh_val = params.get("threshold", 50000.0)
            if net_thresh_state == BelnapState.FALSE:
                return BelnapState.FALSE, context.get("R11_refs", []), f"Net expenditure <= INR {thresh_val:,.2f}; finance approval is exempt."
            if net_thresh_state == BelnapState.TRUE:
                return BelnapState.TRUE, context.get("R11_refs", []), f"Net expenditure exceeds INR {thresh_val:,.2f}; formal finance approval is mandatory."
            return net_thresh_state, context.get("R11_refs", []), f"Net expenditure threshold state is {net_thresh_state}."

        # R13: Approval reference registration applies where finance approval is required AND confirmed
        if req_id == "R13":
            r12_app = context.get("R12_applicability", BelnapState.UNKNOWN)
            finance_state = context.get("finance_state", BelnapState.UNKNOWN)

            if r12_app == BelnapState.FALSE or finance_state == BelnapState.FALSE:
                return BelnapState.FALSE, context.get("R12_refs", []), "Prerequisite not required or approval denied; registry reference is exempt."
            if r12_app == BelnapState.TRUE and finance_state == BelnapState.TRUE:
                return BelnapState.TRUE, context.get("R12_refs", []), "Finance approval confirmed; registry reference registration is mandatory."
            if BelnapState.CONFLICTING in (r12_app, finance_state):
                return BelnapState.CONFLICTING, context.get("R12_refs", []), "Prerequisite contested by conflicting evidence."
            return BelnapState.UNKNOWN, context.get("R12_refs", []), "Prerequisite unconfirmed due to missing evidence."

        # R14: Expenditure release authorization applies where approval is required, confirmed, and registered
        if req_id == "R14":
            r13_app = context.get("R13_applicability", BelnapState.UNKNOWN)
            registry_state = context.get("registry_state", BelnapState.UNKNOWN)

            if r13_app == BelnapState.FALSE or registry_state == BelnapState.FALSE:
                return BelnapState.FALSE, context.get("R13_refs", []), "Prerequisite not required or registration denied; release authorization is exempt."
            if r13_app == BelnapState.TRUE and registry_state == BelnapState.TRUE:
                return BelnapState.TRUE, context.get("R13_refs", []), "Approval confirmed and registered; expenditure release authorization is mandatory."
            if BelnapState.CONFLICTING in (r13_app, registry_state):
                return BelnapState.CONFLICTING, context.get("R13_refs", []), "Prerequisite contested."
            return BelnapState.UNKNOWN, context.get("R13_refs", []), "Prerequisite unconfirmed."

        # R15: External speaker travel clearance applies to confirmed on-site external speakers
        if req_id == "R15":
            guest_text = str(proposal_dict.get("speakers_guests", "")).lower()
            if "external" not in guest_text:
                return BelnapState.FALSE, ["speakers_guests"], "Internal speaker; travel clearance is exempt."
            if "remote" in guest_text or "video" in guest_text or "virtual" in guest_text:
                return BelnapState.FALSE, ["speakers_guests"], "Remote external speaker; travel clearance is exempt."

            speaker_state = context.get("speaker_state", BelnapState.UNKNOWN)
            if speaker_state == BelnapState.FALSE:
                return BelnapState.FALSE, context.get("R08_refs", []), "Speaker declined attendance; travel clearance is exempt."
            if speaker_state == BelnapState.TRUE:
                return BelnapState.TRUE, context.get("R08_refs", []), "On-site external speaker confirmed; travel clearance is mandatory."
            if speaker_state == BelnapState.CONFLICTING:
                return BelnapState.CONFLICTING, context.get("R08_refs", []), "Speaker attendance contested."
            return BelnapState.UNKNOWN, context.get("R08_refs", []), "Speaker attendance unconfirmed."

        # Base requirements are unconditionally applicable
        return BelnapState.TRUE, [], "Unconditionally applicable institutional requirement."
