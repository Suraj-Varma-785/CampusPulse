"""
Evidence extraction, accumulation, and record parsing for DEHV.
Extracts typed factual observations from Proposal fields and attached ProposalEvidence records.
"""

from typing import List, Dict, Tuple, Optional, Any
import re
from dehv.models import ProposalEvidence, EvidenceType, BelnapState
from dehv.services.logic import BelnapLogic


class EvidenceExtractor:
    """Extracts typed factual observations from attached supporting records."""

    @staticmethod
    def extract_sponsor_records(records: List[ProposalEvidence]) -> Tuple[BelnapState, List[str], List[float]]:
        """Parses sponsorship evidence records."""
        sponsor_recs = [r for r in records if r.evidence_type == EvidenceType.SPONSOR]
        if not sponsor_recs:
            return BelnapState.UNKNOWN, [], []

        bool_obs = []
        ref_ids = []
        amounts = []
        for r in sponsor_recs:
            ref_ids.append(f"EV-{r.id}")
            if r.numeric_value is not None:
                amounts.append(float(r.numeric_value))

            if r.boolean_indicator is not None:
                bool_obs.append(r.boolean_indicator)
            else:
                text_lower = r.text_value.lower()
                amt_match = re.search(r'(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)', text_lower)
                if amt_match and r.numeric_value is None:
                    amounts.append(float(amt_match.group(1)))

                if any(w in text_lower for w in ["confirmed", "granted", "approved", "committed"]):
                    bool_obs.append(True)
                elif any(w in text_lower for w in ["rejected", "denied", "withdrawn", "declined"]):
                    bool_obs.append(False)

        state = BelnapLogic.from_bool_collection(bool_obs)
        return state, ref_ids, amounts

    @staticmethod
    def extract_finance_records(records: List[ProposalEvidence]) -> Tuple[BelnapState, List[str]]:
        """Parses finance office approval records."""
        recs = [r for r in records if r.evidence_type == EvidenceType.FINANCE]
        if not recs:
            return BelnapState.UNKNOWN, []

        bool_obs = []
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.boolean_indicator is not None:
                bool_obs.append(r.boolean_indicator)
            else:
                text_lower = r.text_value.lower()
                if any(w in text_lower for w in ["granted", "approved", "confirmed", "sanctioned"]):
                    bool_obs.append(True)
                elif any(w in text_lower for w in ["denied", "rejected", "withheld", "disapproved"]):
                    bool_obs.append(False)

        return BelnapLogic.from_bool_collection(bool_obs), ref_ids

    @staticmethod
    def extract_registry_records(records: List[ProposalEvidence]) -> Tuple[BelnapState, List[str]]:
        """Parses institutional registry records for approval reference registration."""
        recs = [r for r in records if r.evidence_type == EvidenceType.REGISTRY]
        if not recs:
            return BelnapState.UNKNOWN, []

        bool_obs = []
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.boolean_indicator is not None:
                bool_obs.append(r.boolean_indicator)
            else:
                text_lower = r.text_value.lower()
                if any(w in text_lower for w in ["registered", "confirmed", "recorded", "entered"]):
                    bool_obs.append(True)
                elif any(w in text_lower for w in ["rejected", "denied", "unregistered", "invalid reference"]):
                    bool_obs.append(False)

        return BelnapLogic.from_bool_collection(bool_obs), ref_ids

    @staticmethod
    def extract_release_records(records: List[ProposalEvidence]) -> Tuple[BelnapState, List[str]]:
        """Parses expenditure release authorization records."""
        recs = [r for r in records if r.evidence_type == EvidenceType.RELEASE]
        if not recs:
            return BelnapState.UNKNOWN, []

        bool_obs = []
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.boolean_indicator is not None:
                bool_obs.append(r.boolean_indicator)
            else:
                text_lower = r.text_value.lower()
                if any(w in text_lower for w in ["authorized", "released", "approved", "disbursed"]):
                    bool_obs.append(True)
                elif any(w in text_lower for w in ["denied", "rejected", "withheld", "blocked"]):
                    bool_obs.append(False)

        return BelnapLogic.from_bool_collection(bool_obs), ref_ids

    @staticmethod
    def extract_speaker_records(records: List[ProposalEvidence]) -> Tuple[BelnapState, List[str]]:
        """Parses external speaker attendance confirmation records."""
        recs = [r for r in records if r.evidence_type == EvidenceType.SPEAKER]
        if not recs:
            return BelnapState.UNKNOWN, []

        bool_obs = []
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.boolean_indicator is not None:
                bool_obs.append(r.boolean_indicator)
            else:
                text_lower = r.text_value.lower()
                if any(w in text_lower for w in ["confirmed", "accepted", "agreed", "attending"]):
                    bool_obs.append(True)
                elif any(w in text_lower for w in ["declined", "rejected", "cancelled", "unavailable"]):
                    bool_obs.append(False)

        return BelnapLogic.from_bool_collection(bool_obs), ref_ids

    @staticmethod
    def extract_travel_records(records: List[ProposalEvidence]) -> Tuple[BelnapState, List[str]]:
        """Parses guest speaker travel clearance records."""
        recs = [r for r in records if r.evidence_type == EvidenceType.TRAVEL]
        if not recs:
            return BelnapState.UNKNOWN, []

        bool_obs = []
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.boolean_indicator is not None:
                bool_obs.append(r.boolean_indicator)
            else:
                text_lower = r.text_value.lower()
                if any(w in text_lower for w in ["granted", "approved", "cleared", "booked", "ticket confirmed"]):
                    bool_obs.append(True)
                elif any(w in text_lower for w in ["denied", "rejected", "cancelled", "unauthorized"]):
                    bool_obs.append(False)

        return BelnapLogic.from_bool_collection(bool_obs), ref_ids

    @staticmethod
    def extract_department_caps(records: List[ProposalEvidence], dept_code: str, policy_cap: Optional[float] = None) -> Tuple[float, List[str]]:
        """Parses department budget cap records."""
        recs = [r for r in records if r.evidence_type == EvidenceType.DEPARTMENT_CAP]
        cap_val = policy_cap
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.numeric_value is not None:
                cap_val = float(r.numeric_value)
            else:
                match = re.search(r'(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)', r.text_value, re.IGNORECASE)
                if match:
                    cap_val = float(match.group(1))

        default_caps = {'CSE': 85000.0, 'ECE': 80000.0, 'MECH': 75000.0, 'ME': 75000.0, 'BBA': 70000.0}
        if cap_val is None:
            cap_val = default_caps.get(dept_code, 75000.0)

        return cap_val, ref_ids

    @staticmethod
    def extract_venue_capacities(records: List[ProposalEvidence]) -> Tuple[List[int], List[str]]:
        """Parses venue capacity records."""
        recs = [r for r in records if r.evidence_type == EvidenceType.VENUE_CAPACITY]
        caps = []
        ref_ids = []
        for r in recs:
            ref_ids.append(f"EV-{r.id}")
            if r.numeric_value is not None:
                caps.append(int(r.numeric_value))
            else:
                match = re.search(r'capacity\s*(?:is|:)?\s*(\d+)', r.text_value, re.IGNORECASE)
                if match:
                    caps.append(int(match.group(1)))
                else:
                    match2 = re.search(r'(\d+)\s*(?:seats|capacity|people)', r.text_value, re.IGNORECASE)
                    if match2:
                        caps.append(int(match2.group(1)))

        return caps, ref_ids

    @staticmethod
    def extract_booking_records(records: List[ProposalEvidence]) -> Tuple[List[str], List[str]]:
        """Parses venue booking reservation snapshots."""
        recs = [r for r in records if r.evidence_type == EvidenceType.VENUE_BOOKING]
        booking_texts = [r.text_value for r in recs]
        ref_ids = [f"EV-{r.id}" for r in recs]
        return booking_texts, ref_ids
