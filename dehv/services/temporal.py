"""
Temporal Interval Logic and Venue Collision Solver.
"""

from typing import List, Tuple, Optional, Any
import datetime as dt
import re
from dehv.models import BelnapState


class TemporalVerifier:
    """Verifies chronological constraints and interval booking collisions."""

    @staticmethod
    def parse_datetime(val: Any) -> Optional[dt.datetime]:
        """Parses a datetime from ISO string, datetime object, or date object."""
        if val is None:
            return None
        if isinstance(val, dt.datetime):
            return val
        if isinstance(val, dt.date):
            return dt.datetime.combine(val, dt.time.min)
        if isinstance(val, str):
            val = val.strip()
            if not val:
                return None
            try:
                return dt.datetime.fromisoformat(val)
            except Exception:
                try:
                    clean_ts = val.replace("Z", "+00:00")
                    return dt.datetime.fromisoformat(clean_ts)
                except Exception:
                    pass
        return None

    @staticmethod
    def verify_end_after_start(start_val: Any, end_val: Any) -> BelnapState:
        """R02: Verifies that end_time is strictly after start_time."""
        start = TemporalVerifier.parse_datetime(start_val)
        end = TemporalVerifier.parse_datetime(end_val)
        if not start or not end:
            return BelnapState.UNKNOWN
        if end > start:
            return BelnapState.TRUE
        return BelnapState.FALSE

    @staticmethod
    def verify_start_after_submission(start_val: Any, sub_val: Any) -> BelnapState:
        """R03: Verifies that start_time is at or after submitted_at / created_at."""
        start = TemporalVerifier.parse_datetime(start_val)
        sub = TemporalVerifier.parse_datetime(sub_val)
        if not start or not sub:
            return BelnapState.UNKNOWN
        if start >= sub:
            return BelnapState.TRUE
        return BelnapState.FALSE

    @staticmethod
    def verify_venue_booking_collision(
        start_val: Any,
        end_val: Any,
        venue: str,
        booking_records: List[str],
        interval_valid: bool
    ) -> Tuple[BelnapState, Optional[str]]:
        """
        R04: Verifies that there is no overlapping booking in venue reservation snapshots.
        If interval is invalid or no snapshots exist -> UNKNOWN.
        If overlap detected -> FALSE (collision).
        If verified clean -> TRUE.
        """
        if not interval_valid:
            return BelnapState.UNKNOWN, "Proposal start/end interval is chronologically invalid."
        if not booking_records:
            return BelnapState.UNKNOWN, "Missing authorized venue reservation record."

        prop_start = TemporalVerifier.parse_datetime(start_val)
        prop_end = TemporalVerifier.parse_datetime(end_val)
        if not prop_start or not prop_end:
            return BelnapState.UNKNOWN, "Could not parse proposal timestamps."

        for rec_text in booking_records:
            text_lower = rec_text.lower()
            if "no reservations" in text_lower or "fully available" in text_lower or "clear" in text_lower:
                continue
            # Look for reservation patterns: "reserved from <start> to <end>"
            match = re.search(r'reserved\s+from\s+([^\s]+)\s+to\s+([^\s\.]+)', rec_text, re.IGNORECASE)
            if match:
                res_start = TemporalVerifier.parse_datetime(match.group(1))
                res_end = TemporalVerifier.parse_datetime(match.group(2))
                if res_start and res_end:
                    # Interval overlap check: (StartA < EndB) and (EndA > StartB)
                    if (prop_start < res_end) and (prop_end > res_start):
                        return BelnapState.FALSE, f"Collision detected with conflicting reservation {match.group(1)} to {match.group(2)}."

        return BelnapState.TRUE, "No overlapping bookings found in venue reservation records."
