"""
Numerical Interval Reasoning, Budget Parsing, and Threshold Solvers.
Implements Moore interval arithmetic [low, high] and outcome-invariant threshold checking.
"""

from typing import List, Tuple, Set, Optional, Dict, Any
import re
from dehv.models import BelnapState


class NumericalInterval:
    """Interval arithmetic [low, high] for abstract interpretation."""
    def __init__(self, low: float, high: float):
        if low > high:
            raise ValueError(f"Invalid interval: low ({low}) > high ({high})")
        self.low = float(low)
        self.high = float(high)

    def is_exact(self) -> bool:
        return self.low == self.high

    def contains(self, val: float) -> bool:
        return self.low <= val <= self.high

    def subtract(self, other: 'NumericalInterval') -> 'NumericalInterval':
        return NumericalInterval(self.low - other.high, self.high - other.low)

    def add(self, other: 'NumericalInterval') -> 'NumericalInterval':
        return NumericalInterval(self.low + other.low, self.high + other.high)

    def evaluate_greater_than(self, threshold: float) -> BelnapState:
        """
        Evaluates predicate (X > threshold).
        If strictly greater: TRUE.
        If strictly less or equal: FALSE.
        If threshold falls inside interval: UNKNOWN.
        """
        if self.low > threshold:
            return BelnapState.TRUE
        if self.high <= threshold:
            return BelnapState.FALSE
        return BelnapState.UNKNOWN


class NumericalVerifier:
    """Specialized numerical policy solvers."""

    @staticmethod
    def parse_budget_breakdown(breakdown_str: str) -> Tuple[List[float], float]:
        """Parses line-item breakdown e.g. 'Materials: INR 12000' or 'Rs 10,000' and sums them."""
        if not breakdown_str:
            return [], 0.0
        items = []
        for line in breakdown_str.strip().split('\n'):
            line = line.strip()
            if not line:
                continue
            # Match formats: INR 10000, Rs. 10,000, Rs 10000, 10000.00
            clean_line = line.replace(',', '')
            match = re.search(r'(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)', clean_line, re.IGNORECASE)
            if match:
                try:
                    val = float(match.group(1))
                    if val > 0:
                        items.append(val)
                except ValueError:
                    pass
        return items, sum(items)

    @staticmethod
    def verify_budget_itemization(gross_val: Any, breakdown_str: str) -> Tuple[BelnapState, float, float]:
        """
        R01: Verifies that itemized expenses equal declared gross budget.
        Returns: (state, gross_amount, itemized_sum)
        """
        try:
            gross = float(gross_val)
        except (ValueError, TypeError):
            return BelnapState.FALSE, 0.0, 0.0

        _, items_sum = NumericalVerifier.parse_budget_breakdown(breakdown_str or '')
        delta = abs(gross - items_sum)
        # Tolerance of 1.00 currency unit for minor rounding
        if delta <= 1.00:
            return BelnapState.TRUE, gross, items_sum
        return BelnapState.FALSE, gross, items_sum

    @staticmethod
    def parse_claimed_sponsorship(notes: str) -> float:
        """Extracts declared sponsorship deduction from additional notes or text."""
        if not notes:
            return 0.0
        clean = notes.replace(',', '')
        match = re.search(r'sponsorship\s*(?:deduction|amount)?\s*:?\s*(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)', clean, re.IGNORECASE)
        if match:
            return float(match.group(1))
        # Fallback search for any sponsorship mention with an amount
        match2 = re.search(r'sponsor(?:ship)?.*?(?:inr|rs\.?|₹)?\s*(\d+(?:\.\d+)?)', clean, re.IGNORECASE)
        if match2:
            return float(match2.group(1))
        return 0.0

    @staticmethod
    def evaluate_venue_capacity(attendees: int, capacities: List[int]) -> BelnapState:
        """
        R09: Verifies that expected attendees do not exceed venue capacity.
        If all capacities satisfy (att <= c), state is TRUE.
        If all capacities violate (att > c), state is FALSE.
        If capacities disagree across threshold, state is CONFLICTING.
        If no capacities reported, state is UNKNOWN.
        """
        if not capacities:
            return BelnapState.UNKNOWN

        verdicts = [attendees <= c for c in capacities]
        unique_verdicts = set(verdicts)
        if len(unique_verdicts) > 1:
            return BelnapState.CONFLICTING
        if True in unique_verdicts:
            return BelnapState.TRUE
        return BelnapState.FALSE

    @staticmethod
    def evaluate_net_expenditure_threshold(
        gross_budget: float,
        itemization_valid: bool,
        claimed_sponsorship: float,
        sponsor_evidence_state: BelnapState,
        threshold: float = 50000.0
    ) -> Tuple[BelnapState, List[float]]:
        """
        R11: Evaluates net institutional expenditure threshold (> threshold).
        Implements Outcome-Invariant Uncertainty Resolution:
        If all feasible worlds exceed the threshold -> TRUE.
        If all feasible worlds are <= threshold -> FALSE.
        If threshold outcome diverges across worlds -> preserve UNKNOWN or CONFLICTING.
        """
        if not itemization_valid:
            return BelnapState.UNKNOWN, []

        if claimed_sponsorship <= 0:
            feasible_net = [gross_budget]
        else:
            if sponsor_evidence_state == BelnapState.TRUE:
                feasible_net = [max(0.0, gross_budget - claimed_sponsorship)]
            elif sponsor_evidence_state == BelnapState.FALSE:
                feasible_net = [gross_budget]
            else:
                # Sponsorship is UNKNOWN or CONFLICTING: deduction may or may not apply
                feasible_net = [max(0.0, gross_budget - claimed_sponsorship), gross_budget]

        threshold_checks = set(v > threshold for v in feasible_net)
        if len(threshold_checks) == 1:
            # OUTCOME INVARIANT: same verdict in all feasible worlds!
            is_exceeded = True in threshold_checks
            return (BelnapState.TRUE if is_exceeded else BelnapState.FALSE), feasible_net

        # Threshold decision diverges: preserve appropriate uncertainty
        if sponsor_evidence_state == BelnapState.CONFLICTING:
            return BelnapState.CONFLICTING, feasible_net
        return BelnapState.UNKNOWN, feasible_net
