"""
Belnap-Dunn B4 Bilattice Logic Engine for DEHV.
Implements truth ordering, knowledge ordering, operators, and evidence accumulation.
"""

from typing import Tuple, Set, Any, List
from dehv.models import BelnapState, VerificationState


class BelnapLogic:
    """
    Implements Nuel Belnap's four-valued paraconsistent logic (B4).
    Each state is represented as an evidence indicator pair:
    TRUE = (1, 0), FALSE = (0, 1), UNKNOWN = (0, 0), CONFLICTING = (1, 1).
    """

    STATE_MAP = {
        (1, 0): BelnapState.TRUE,
        (0, 1): BelnapState.FALSE,
        (0, 0): BelnapState.UNKNOWN,
        (1, 1): BelnapState.CONFLICTING,
    }

    PAIR_MAP = {
        BelnapState.TRUE: (1, 0),
        BelnapState.FALSE: (0, 1),
        BelnapState.UNKNOWN: (0, 0),
        BelnapState.CONFLICTING: (1, 1),
    }

    @classmethod
    def from_indicators(cls, pos: int, neg: int) -> BelnapState:
        p = 1 if pos > 0 else 0
        n = 1 if neg > 0 else 0
        return cls.STATE_MAP[(p, n)]

    @classmethod
    def b_not(cls, state: BelnapState) -> BelnapState:
        """Invert positive and negative evidence: not <e+, e-> = <e-, e+>."""
        p, n = cls.PAIR_MAP[state]
        return cls.STATE_MAP[(n, p)]

    @classmethod
    def b_and(cls, a: BelnapState, b: BelnapState) -> BelnapState:
        """Conjunction: meet under truth ordering <=t."""
        p1, n1 = cls.PAIR_MAP[a]
        p2, n2 = cls.PAIR_MAP[b]
        return cls.STATE_MAP[(p1 * p2, max(n1, n2))]

    @classmethod
    def b_or(cls, a: BelnapState, b: BelnapState) -> BelnapState:
        """Disjunction: join under truth ordering <=t."""
        p1, n1 = cls.PAIR_MAP[a]
        p2, n2 = cls.PAIR_MAP[b]
        return cls.STATE_MAP[(max(p1, p2), n1 * n2)]

    @classmethod
    def b_join(cls, a: BelnapState, b: BelnapState) -> BelnapState:
        """Information accumulation (knowledge join <=k): fuses evidence for identical claim."""
        p1, n1 = cls.PAIR_MAP[a]
        p2, n2 = cls.PAIR_MAP[b]
        return cls.STATE_MAP[(max(p1, p2), max(n1, n2))]

    @classmethod
    def from_bool_collection(cls, values: List[bool]) -> BelnapState:
        """
        Converts a collection of boolean evidence observations into a BelnapState.
        Empty list -> UNKNOWN.
        Only True -> TRUE.
        Only False -> FALSE.
        Both True and False -> CONFLICTING.
        """
        if not values:
            return BelnapState.UNKNOWN
        unique = set(values)
        if len(unique) > 1:
            return BelnapState.CONFLICTING
        if True in unique:
            return BelnapState.TRUE
        return BelnapState.FALSE

    @classmethod
    def to_verification_state(cls, state: BelnapState, is_applicable: bool = True) -> VerificationState:
        """Maps BelnapState to final VerificationState given applicability status."""
        if not is_applicable:
            return VerificationState.NOT_APPLICABLE
        if state == BelnapState.TRUE:
            return VerificationState.COMPLIANT
        if state == BelnapState.FALSE:
            return VerificationState.NON_COMPLIANT
        if state == BelnapState.UNKNOWN:
            return VerificationState.UNKNOWN
        return VerificationState.CONFLICTING
