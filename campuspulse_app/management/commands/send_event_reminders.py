"""
CampusPulse — Event Start Reminder Management Command
Finds upcoming published events starting within the reminder window and delivers
in-app notifications to all registered students without creating duplicate reminders.

Usage:
    python manage.py send_event_reminders [--minutes 30]
"""

from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from campuspulse_app.models import Event, EventRSVP, Notification


class Command(BaseCommand):
    help = "Dispatches in-app event reminders to students who have confirmed RSVPs."

    def add_arguments(self, parser):
        parser.add_argument(
            '--minutes',
            type=int,
            default=30,
            help="Lookahead threshold window in minutes for upcoming events (default: 30)."
        )

    def handle(self, *args, **options):
        minutes = options['minutes']
        now = timezone.now()
        window_end = now + timedelta(minutes=minutes)

        self.stdout.write(f"Checking events starting between {now.strftime('%I:%M %p')} and {window_end.strftime('%I:%M %p')}...")

        upcoming_events = Event.objects.filter(
            status='PUBLISHED',
            start_time__gte=now,
            start_time__lte=window_end
        ).prefetch_related('rsvps__student')

        reminders_sent = 0

        for event in upcoming_events:
            rsvps = event.rsvps.filter(status='REGISTERED')
            event_link = f"/events/{event.id}/"

            for rsvp in rsvps:
                student = rsvp.student

                # Check for existing reminder notification to avoid duplicates
                already_reminded = Notification.objects.filter(
                    recipient=student,
                    notification_type='EVENT_REMINDER',
                    link_url=event_link
                ).exists()

                if not already_reminded:
                    time_fmt = event.start_time.strftime('%I:%M %p')
                    Notification.objects.create(
                        recipient=student,
                        title=f"Reminder: {event.title} starts soon! ⏰",
                        message=(
                            f"The event '{event.title}' begins at {time_fmt} at {event.venue}. "
                            f"Make sure to attend and check in via QR code or manual PIN."
                        ),
                        notification_type='EVENT_REMINDER',
                        link_url=event_link
                    )
                    reminders_sent += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully dispatched {reminders_sent} event start reminders. Sent reminders across {upcoming_events.count()} events."
            )
        )
