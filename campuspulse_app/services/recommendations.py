"""
CampusPulse - Local Event Recommendation Engine
Computes personalized recommendations based on student department,
academic year, category interests, upcoming deadlines, and event popularity.
"""

from datetime import timedelta
from django.utils import timezone
from campuspulse_app.models import Event, EventRSVP, User

class RecommendationEngine:

    @classmethod
    def get_recommendations_for_student(cls, student: User, limit: int = 6) -> list:
        if not student:
            return cls.get_fallback_popular_events(limit)

        user_interests = [str(i).lower().strip() for i in (student.interests or [])]
        user_dept = (student.department or '').lower().strip()
        user_year = student.year_of_study or 0

        # Exclude events the student is already registered for
        registered_event_ids = set(
            EventRSVP.objects.filter(student=student, status='REGISTERED')
            .values_list('event_id', flat=True)
        )

        now = timezone.now()
        candidates = (
            Event.objects.filter(status='PUBLISHED', start_time__gt=now)
            .exclude(id__in=registered_event_ids)
            .select_related('category')
            .order_by('start_time')[:50]
        )

        if not candidates:
            return []

        scored_events = []

        for event in candidates:
            score = 0
            reasons = []

            cat_slug = event.category.slug.lower()
            event_tags = [t.lower().strip() for t in (event.tags or '').split(',') if t.strip()]
            eligibility = (event.eligibility or '').lower()
            title_and_summary = f"{event.title} {event.summary}".lower()

            # A. Category Match (+35 pts)
            if cat_slug in user_interests:
                score += 35
                reasons.append(f"Matches your interest in {event.category.name}")

            # B. Tag Matches (+15 pts per match, up to 45 pts)
            matched_tags = []
            for interest in user_interests:
                if interest in event_tags or interest in title_and_summary:
                    matched_tags.append(interest)

            if matched_tags:
                tag_points = min(45, len(matched_tags) * 15)
                score += tag_points
                cat_match_msg = f"Matches your interest in {event.category.name}"
                if cat_match_msg not in reasons:
                    reasons.append("Matched tags: #" + ", #".join(matched_tags[:3]))

            # C. Department / Eligibility Match (+20/+25 pts)
            if 'open to all' in eligibility or 'all students' in eligibility:
                score += 15
            elif user_dept and user_dept in eligibility:
                score += 25
                reasons.append(f"Tailored for {student.department} students")

            # D. Year Eligibility (+10 pts)
            if user_year > 0:
                year_strings = {
                    1: ['1st year', 'first year', 'freshman'],
                    2: ['2nd year', 'second year', 'sophomore'],
                    3: ['3rd year', 'third year', 'junior'],
                    4: ['4th year', 'fourth year', 'senior']
                }
                for y_term in year_strings.get(user_year, []):
                    if y_term in eligibility:
                        score += 10
                        break

            # E. Urgency / Imminent Date Bonus (+15 / +8 pts)
            days_until = (event.start_time - now).total_seconds() / 86400.0
            if days_until <= 7:
                score += 15
                reasons.append("Happening this week")
            elif days_until <= 14:
                score += 8

            # F. Popularity Bonus (+0.2 per RSVP, max 15 pts)
            rsvp_count = event.rsvp_count
            score += min(15, int(round(rsvp_count * 0.2)))
            if rsvp_count >= 10 and "Happening this week" not in reasons:
                reasons.append(f"Trending on campus ({rsvp_count} registered)")

            if not reasons:
                reasons.append("Recommended upcoming event")

            event.recommendation_score = score
            event.recommendation_reasons = reasons
            scored_events.append(event)

        scored_events.sort(key=lambda x: x.recommendation_score, reverse=True)
        return scored_events[:limit]

    @classmethod
    def get_fallback_popular_events(cls, limit: int = 6) -> list:
        now = timezone.now()
        events = list(
            Event.objects.filter(status='PUBLISHED', start_time__gt=now)
            .select_related('category')
            .order_by('start_time')[:30]
        )

        for event in events:
            event.recommendation_score = 10
            event.recommendation_reasons = ["Popular upcoming event"]

        events.sort(key=lambda x: x.rsvp_count, reverse=True)
        return events[:limit]
