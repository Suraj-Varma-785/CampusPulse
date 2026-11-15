"""
CampusPulse - Duplicate Event & Schedule Collision Detection
Provides explainable warnings based on title similarity, token overlap,
venue collisions, and time conflicts without blocking creation.
"""

import re
from difflib import SequenceMatcher
from datetime import timedelta
from django.utils import timezone
from campuspulse_app.models import Event

class EventSimilarityChecker:

    @classmethod
    def check(cls, event_data: dict) -> dict:
        warnings = []

        title = (event_data.get('title') or '').strip()
        description = (event_data.get('description') or '').strip()
        venue = (event_data.get('venue') or '').strip()
        start_time = event_data.get('start_time')
        end_time = event_data.get('end_time')
        exclude_id = int(event_data.get('id') or 0)

        if not title:
            return {'has_warnings': False, 'warnings': []}

        # Query other active events within past 60 days
        cutoff = timezone.now() - timedelta(days=60)
        query = Event.objects.exclude(status='CANCELLED').filter(start_time__gt=cutoff)
        if exclude_id > 0:
            query = query.exclude(id=exclude_id)

        existing_events = query.all()

        for other in existing_events:
            # 1. Venue & Time Overlap Check (Direct Physical Collision)
            if start_time and end_time and venue and other.venue:
                venue_sim = cls.calculate_string_similarity(venue, other.venue)
                if venue_sim >= 80:
                    start_a = start_time
                    end_a = end_time
                    start_b = other.start_time
                    end_b = other.end_time

                    if hasattr(start_a, 'timestamp') and hasattr(start_b, 'timestamp'):
                        is_overlapping = (start_a < end_b and end_a > start_b)
                        if is_overlapping:
                            warnings.append({
                                'type': 'venue_collision',
                                'severity': 'critical',
                                'title': 'Venue & Time Collision Detected',
                                'message': (
                                    f'The venue "{other.venue}" is already booked for "{other.title}" '
                                    f'between {start_b.strftime("%b %d, %I:%M %p")} and {end_b.strftime("%I:%M %p")}.'
                                ),
                                'evidence': {
                                    'conflicting_event_id': other.id,
                                    'conflicting_event_title': other.title,
                                    'venue': other.venue,
                                    'time_range': f"{start_b.strftime('%b %d, %I:%M %p')} - {end_b.strftime('%I:%M %p')}"
                                }
                            })

            # 2. Title Similarity Check (SequenceMatcher + Token Jaccard)
            title_sim = cls.calculate_string_similarity(title, other.title)
            token_sim = cls.calculate_token_jaccard(title, other.title)
            combined_title_score = max(title_sim, token_sim * 100)

            if combined_title_score >= 70:
                warnings.append({
                    'type': 'title_similarity',
                    'severity': 'warning' if combined_title_score >= 85 else 'info',
                    'title': 'High Title Similarity',
                    'message': f'This event title is {int(combined_title_score)}% similar to an existing event: "{other.title}".',
                    'evidence': {
                        'conflicting_event_id': other.id,
                        'conflicting_event_title': other.title,
                        'similarity_pct': int(combined_title_score)
                    }
                })

            # 3. Description Overlap Check
            if len(description) > 50 and len(other.description) > 50:
                desc_token_score = cls.calculate_token_jaccard(description, other.description)
                if desc_token_score >= 0.65:
                    warnings.append({
                        'type': 'description_similarity',
                        'severity': 'info',
                        'title': 'Substantial Description Overlap',
                        'message': f'The description shares significant wording ({int(desc_token_score * 100)}% vocabulary overlap) with "{other.title}".',
                        'evidence': {
                            'conflicting_event_id': other.id,
                            'conflicting_event_title': other.title
                        }
                    })

        return {
            'has_warnings': len(warnings) > 0,
            'warnings': warnings
        }

    @classmethod
    def calculate_string_similarity(cls, s1: str, s2: str) -> float:
        s1 = s1.lower().strip()
        s2 = s2.lower().strip()
        if s1 == s2:
            return 100.0
        if not s1 or not s2:
            return 0.0

        char_sim = SequenceMatcher(None, s1, s2).ratio() * 100.0
        token_sim = cls.calculate_token_jaccard(s1, s2) * 100.0
        return float(max(char_sim, token_sim))

    @classmethod
    def calculate_token_jaccard(cls, t1: str, t2: str) -> float:
        tokens1 = set(cls.tokenize(t1))
        tokens2 = set(cls.tokenize(t2))
        if not tokens1 and not tokens2:
            return 1.0
        if not tokens1 or not tokens2:
            return 0.0

        intersection = tokens1.intersection(tokens2)
        union = tokens1.union(tokens2)
        return len(intersection) / len(union)

    @staticmethod
    def tokenize(text: str) -> list:
        stop_words = {'the', 'and', 'for', 'with', 'about', 'from', 'this', 'that', 'annual', 'event', 'workshop', 'seminar'}
        cleaned = re.sub(r'[^\w\s]', ' ', text.lower())
        words = cleaned.split()
        return [w for w in set(words) if w not in stop_words]
