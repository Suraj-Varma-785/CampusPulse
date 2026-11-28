"""
Outcome-Invariant Uncertainty Propagation & Paraconsistent State Resolution.
"""

from typing import Set, Tuple, List, Dict, Any, Callable
from dehv.models import BelnapState, VerificationState


class UncertaintyPropagator:
    """
    Implements outcome-invariant reasoning over dependency chains:
    Resolves decisive verdicts when all feasible completions of uncertain
    prerequisites produce identical administrative decisions.
    """

    @staticmethod
    def resolve_conditional_requirement(
        applicability: BelnapState,
        evidence_state: BelnapState
    ) -> VerificationState:
        """
        Standard mapping for conditional requirements:
        A false prerequisite establishes NOT_APPLICABLE even if evidence is unresolved.
        An active prerequisite evaluates to the evidence state.
        An unresolved prerequisite propagates UNKNOWN or CONFLICTING.
        """
        if applicability == BelnapState.FALSE:
            return VerificationState.NOT_APPLICABLE
        if applicability == BelnapState.TRUE:
            if evidence_state == BelnapState.TRUE:
                return VerificationState.COMPLIANT
            if evidence_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT
            if evidence_state == BelnapState.CONFLICTING:
                return VerificationState.CONFLICTING
            return VerificationState.UNKNOWN

        # Applicability is UNKNOWN or CONFLICTING
        if applicability == BelnapState.CONFLICTING:
            return VerificationState.CONFLICTING
        return VerificationState.UNKNOWN

    @staticmethod
    def resolve_implication_rule(
        condition_state: BelnapState,
        consequent_state: BelnapState
    ) -> VerificationState:
        """
        R11 rule: Threshold implies Approval (Condition => Consequent).
        Outcome-invariant principle:
        1. If condition is FALSE (threshold not exceeded), requirement is satisfied (COMPLIANT)
           regardless of consequent approval status.
        2. If consequent is TRUE (affirmative approval granted), requirement is satisfied (COMPLIANT)
           regardless of whether threshold was exceeded or unknown.
        3. If condition is TRUE and consequent is FALSE -> NON_COMPLIANT.
        4. If condition is TRUE and consequent is UNKNOWN -> UNKNOWN.
        5. If condition is TRUE and consequent is CONFLICTING -> CONFLICTING.
        6. If condition is UNKNOWN and consequent is FALSE -> UNKNOWN.
        7. If condition is CONFLICTING and consequent is FALSE -> CONFLICTING.
        """
        # Case 1: Threshold not exceeded -> COMPLIANT
        if condition_state == BelnapState.FALSE:
            return VerificationState.COMPLIANT

        # Case 2: Approval confirmed -> COMPLIANT (affirmative approval independently satisfies)
        if consequent_state == BelnapState.TRUE:
            return VerificationState.COMPLIANT

        # Case 3: Condition is definitely TRUE
        if condition_state == BelnapState.TRUE:
            if consequent_state == BelnapState.FALSE:
                return VerificationState.NON_COMPLIANT
            if consequent_state == BelnapState.CONFLICTING:
                return VerificationState.CONFLICTING
            return VerificationState.UNKNOWN

        # Case 4: Condition is uncertain, consequent is not TRUE
        if condition_state == BelnapState.CONFLICTING or consequent_state == BelnapState.CONFLICTING:
            return VerificationState.CONFLICTING
        return VerificationState.UNKNOWN

    @staticmethod
    def propagate_chain_applicability(
        parent_applicability: BelnapState,
        parent_satisfaction: BelnapState
    ) -> BelnapState:
        """
        Cascades prerequisite applicability to child requirement in dependency chain.
        If either parent applicability or parent satisfaction is FALSE,
        the prerequisite fails deterministically -> FALSE (child becomes NOT_APPLICABLE).
        If both are TRUE -> TRUE.
        If either is CONFLICTING -> CONFLICTING.
        Otherwise -> UNKNOWN.
        """
        if parent_applicability == BelnapState.FALSE or parent_satisfaction == BelnapState.FALSE:
            return BelnapState.FALSE
        if parent_applicability == BelnapState.TRUE:
            return parent_satisfaction
        if parent_satisfaction == BelnapState.TRUE:
            return parent_applicability
        if BelnapState.CONFLICTING in (parent_applicability, parent_satisfaction):
            return BelnapState.CONFLICTING
        return BelnapState.UNKNOWN
