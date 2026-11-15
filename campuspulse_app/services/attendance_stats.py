"""
CampusPulse - Local Statistical Attendance Prediction Engine
Computes verifiable turnout projections from historical registration and check-in records.
Transparently reports sample size and mathematical confidence interval without hallucinating.
"""

import math
from django.db.models import Count, Q
from campuspulse_app.models import Event, EventRSVP, AttendanceRecord

class AttendancePredictor:

    @classmethod
    def predict_for_event(cls, event_id: int) -> dict:
        event = Event.objects.filter(id=event_id).select_related('category').first()
        if not event:
            return {'status': 'error', 'message': 'Event not found.'}

        current_rsvps = event.rsvps.filter(status='REGISTERED').count()
        category_id = event.category_id

        # Fetch historical completed events
        completed_events = Event.objects.filter(status='COMPLETED')

        history = []
        for ce in completed_events:
            rsvps = ce.rsvps.filter(status='REGISTERED').count()
            attended = ce.attendance_records.count()
            if rsvps > 0:
                history.append({
                    'id': ce.id,
                    'category_id': ce.category_id,
                    'total_rsvps': rsvps,
                    'total_attended': attended,
                })

        sample_size = len(history)

        # Insufficient sample threshold: N < 3
        if sample_size < 3:
            return {
                'status': 'insufficient_data',
                'sample_size': sample_size,
                'current_rsvps': current_rsvps,
                'min_sample_needed': 3,
                'message': (
                    f"Reliable statistical projection is not yet available. Found {sample_size} completed event(s) in "
                    f"historical records; at least 3 completed events are required to establish a statistically valid attendance baseline."
                )
            }

        all_rates = []
        category_rates = []

        for row in history:
            rate = row['total_attended'] / row['total_rsvps'] if row['total_rsvps'] > 0 else 0.0
            all_rates.append(rate)
            if row['category_id'] == category_id:
                category_rates.append(rate)

        use_category_specific = len(category_rates) >= 2
        active_rates = category_rates if use_category_specific else all_rates
        active_sample_count = len(active_rates)

        mean_rate = sum(active_rates) / active_sample_count

        if active_sample_count > 1:
            variance_sum = sum((r - mean_rate) ** 2 for r in active_rates)
            std_dev = math.sqrt(variance_sum / (active_sample_count - 1))
        else:
            std_dev = 0.05

        # Determine base RSVP count: use actual current RSVPs if any, otherwise fallback to average historic RSVPs.
        # If historical average is zero (e.g., no RSVPs in completed events), use a minimal baseline of 1 RSVP.
        if current_rsvps > 0:
            base_rsvps = current_rsvps
        else:
            avg_rsvps = int(round(sum(row['total_rsvps'] for row in history) / sample_size)) if sample_size > 0 else 0
            base_rsvps = avg_rsvps if avg_rsvps > 0 else 1
        point_estimate = int(round(base_rsvps * mean_rate))
        min_expected = int(max(0, round(base_rsvps * max(0.0, mean_rate - std_dev))))
        max_expected = int(min(base_rsvps, round(base_rsvps * min(1.0, mean_rate + std_dev))))

        cat_desc = f"'{event.category.name}' events" if use_category_specific else "campus events across all categories"

        return {
            'status': 'available',
            'sample_size': active_sample_count,
            'total_sample_size': sample_size,
            'current_rsvps': current_rsvps,
            'mean_rate_pct': round(mean_rate * 100, 1),
            'std_dev_pct': round(std_dev * 100, 1),
            'predicted_attendance': point_estimate,
            'confidence_range': {
                'min': min_expected,
                'max': max_expected
            },
            'is_category_specific': use_category_specific,
            'methodology': (
                f"Parametric normal model based on {active_sample_count} completed {cat_desc} "
                f"(Mean turnout: {mean_rate * 100:.1f}%, Std Dev: ±{std_dev * 100:.1f}%). "
                f"Margin calculated at 1-sigma confidence range."
            )
        }
