"""
CampusPulse - Rate Limiter Service
Protects login and manual attendance verification against brute-force attacks.
"""

import time
import random
from django.conf import settings
from campuspulse_app.models import RateLimit

class RateLimiter:

    @classmethod
    def check(cls, action_key: str, max_attempts: int = 5, window_seconds: int = 60) -> dict:
        now = int(time.time())
        window_start = (now // window_seconds) * window_seconds

        try:
            # Randomly prune expired entries older than 1 hour (1% chance)
            if random.randint(1, 100) == 1:
                prune_threshold = now - 3600
                RateLimit.objects.filter(window_start__lt=prune_threshold).delete()

            record = RateLimit.objects.filter(action_key=action_key, window_start=window_start).first()
            attempts = record.attempts if record else 0
            remaining = max(0, max_attempts - attempts)
            retry_after = (window_start + window_seconds) - now

            if attempts >= max_attempts:
                return {
                    'allowed': False,
                    'remaining': 0,
                    'retry_after': retry_after,
                    'attempts': attempts
                }

            return {
                'allowed': True,
                'remaining': remaining,
                'retry_after': 0,
                'attempts': attempts
            }
        except Exception as e:
            return {'allowed': True, 'remaining': 1, 'retry_after': 0, 'attempts': 0}

    @classmethod
    def hit(cls, action_key: str, window_seconds: int = 60) -> None:
        now = int(time.time())
        window_start = (now // window_seconds) * window_seconds

        try:
            record, created = RateLimit.objects.get_or_create(
                action_key=action_key,
                window_start=window_start,
                defaults={'attempts': 1}
            )
            if not created:
                record.attempts += 1
                record.save(update_fields=['attempts'])
        except Exception:
            pass

    @classmethod
    def reset(cls, action_key: str) -> None:
        try:
            RateLimit.objects.filter(action_key=action_key).delete()
        except Exception:
            pass
