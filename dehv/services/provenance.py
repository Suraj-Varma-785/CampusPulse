"""
Evidence Provenance and Audit Trail Constructor.
"""

from typing import List, Dict, Any, Set
from dehv.models import VerificationState


class ProvenanceRecord:
    """Standardized representation of a single requirement verification finding."""
    def __init__(
        self,
        proposal_id: int,
        requirement_id: str,
        requirement_name: str,
        category: str,
        state: VerificationState,
        is_applicable: bool,
        evidence_refs: List[str],
        derived_facts: Dict[str, Any],
        relevant_dependencies: List[str],
        missing_evidence: List[str],
        conflicting_evidence: List[str],
        explanation: str,
        suggested_action: str = "",
        execution_time_ms: float = 0.0,
        method_id: str = "DEHV"
    ):
        self.proposal_id = proposal_id
        self.requirement_id = requirement_id
        self.requirement_name = requirement_name
        self.category = category
        self.state = state
        self.is_applicable = is_applicable
        self.evidence_refs = sorted(list(set(evidence_refs)))
        self.derived_facts = derived_facts
        self.relevant_dependencies = relevant_dependencies
        self.missing_evidence = missing_evidence
        self.conflicting_evidence = conflicting_evidence
        self.explanation = explanation
        self.suggested_action = suggested_action
        self.execution_time_ms = execution_time_ms
        self.method_id = method_id


class ProvenanceManager:
    """Constructs verifiable audit traces for each requirement verdict."""

    @staticmethod
    def build_provenance_trace(
        proposal_id: int,
        req_id: str,
        req_name: str,
        category: str,
        state: VerificationState,
        evidence_refs: List[str],
        derived_facts: Dict[str, Any],
        relevant_deps: List[str],
        explanation: str,
        suggested_action: str = "",
        execution_time_ms: float = 0.0,
        method_id: str = "DEHV"
    ) -> ProvenanceRecord:
        clean_refs = sorted(list(set(evidence_refs)))
        is_applicable = (state != VerificationState.NOT_APPLICABLE)

        missing = derived_facts.get("missing_evidence", [])
        conflicting = derived_facts.get("conflicting_evidence", [])

        return ProvenanceRecord(
            proposal_id=proposal_id,
            requirement_id=req_id,
            requirement_name=req_name,
            category=category,
            state=state,
            is_applicable=is_applicable,
            evidence_refs=clean_refs,
            derived_facts=derived_facts,
            relevant_dependencies=relevant_deps,
            missing_evidence=missing,
            conflicting_evidence=conflicting,
            explanation=explanation,
            suggested_action=suggested_action,
            execution_time_ms=execution_time_ms,
            method_id=method_id
        )
