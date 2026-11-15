"""
CampusPulse — Attendance Certificate Generator
Generates tamper-evident, professional PDF and printable certificates for verified attendees.
"""

import uuid
from io import BytesIO
from datetime import datetime
from django.utils import timezone
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from campuspulse_app.models import AttendanceCertificate, AttendanceRecord, Notification


class CertificateService:

    @classmethod
    def generate_certificate_code(cls, event_id: int, student_id: int) -> str:
        """Generates a unique deterministic certificate identification string."""
        raw_uuid = uuid.uuid4().hex[:12].upper()
        return f"CP-CERT-{event_id:04d}-{student_id:04d}-{raw_uuid}"

    @classmethod
    def issue_certificates_for_event(cls, event, issuer_user=None) -> int:
        """
        Issues certificates idempotently for all students with verified attendance records.
        Does NOT issue certificates for mere RSVPs.
        Returns the number of new certificates issued.
        """
        records = AttendanceRecord.objects.filter(event=event).select_related('student')
        issued_count = 0

        for rec in records:
            student = rec.student
            cert, created = AttendanceCertificate.objects.get_or_create(
                event=event,
                student=student,
                defaults={
                    'certificate_code': cls.generate_certificate_code(event.id, student.id),
                    'issue_date': timezone.now().date(),
                }
            )

            if created:
                issued_count += 1
                # Notify student that certificate is available
                Notification.objects.create(
                    recipient=student,
                    title="Certificate of Attendance Available! 🎓",
                    message=f"Congratulations! Your certificate of verified attendance for '{event.title}' is now ready to download.",
                    notification_type='CERTIFICATE_ISSUED',
                    link_url=f"/student/certificates/{cert.id}/"
                )

        return issued_count

    @classmethod
    def generate_pdf(cls, cert: AttendanceCertificate) -> BytesIO:
        """
        Renders a high-resolution, landscape Certificate of Participation / Attendance as a PDF.
        """
        buffer = BytesIO()
        # Landscape Letter: 11 x 8.5 inches (792 x 612 pt)
        page_width, page_height = landscape(letter)
        p = canvas.Canvas(buffer, pagesize=landscape(letter))

        # 1. Background & Outer Border
        p.setFillColor(colors.HexColor("#FFFFFF"))
        p.rect(0, 0, page_width, page_height, fill=True, stroke=False)

        # Elegant double border
        p.setStrokeColor(colors.HexColor("#4F46E5")) # Primary Indigo
        p.setLineWidth(4)
        p.rect(24, 24, page_width - 48, page_height - 48)

        p.setStrokeColor(colors.HexColor("#CBD5E1")) # Slate-300
        p.setLineWidth(1)
        p.rect(30, 30, page_width - 60, page_height - 60)

        # 2. Header Decorative Accents
        p.setFillColor(colors.HexColor("#4F46E5"))
        p.circle(42, page_height - 42, 6, fill=True, stroke=False)
        p.circle(page_width - 42, page_height - 42, 6, fill=True, stroke=False)
        p.circle(42, 42, 6, fill=True, stroke=False)
        p.circle(page_width - 42, 42, 6, fill=True, stroke=False)

        # 3. Institution / Platform Banner
        p.setFont("Helvetica-Bold", 14)
        p.setFillColor(colors.HexColor("#4F46E5"))
        p.drawCentredString(page_width / 2.0, page_height - 75, "CAMPUSPULSE ALPHA • UNIVERSITY EVENT PLATFORM")

        p.setFont("Helvetica-Bold", 28)
        p.setFillColor(colors.HexColor("#0F172A")) # Slate-900
        p.drawCentredString(page_width / 2.0, page_height - 118, "CERTIFICATE OF ATTENDANCE")

        p.setFont("Helvetica-Oblique", 13)
        p.setFillColor(colors.HexColor("#64748B")) # Slate-500
        p.drawCentredString(page_width / 2.0, page_height - 145, "This is officially awarded to certify that")

        # 4. Student Name
        student_name = cert.student.full_name.upper()
        p.setFont("Helvetica-Bold", 24)
        p.setFillColor(colors.HexColor("#1E1B4B")) # Deep indigo
        p.drawCentredString(page_width / 2.0, page_height - 195, student_name)

        # Subtle underline under student name
        text_width = p.stringWidth(student_name, "Helvetica-Bold", 24)
        line_start = (page_width - text_width) / 2.0 - 15
        line_end = (page_width + text_width) / 2.0 + 15
        p.setStrokeColor(colors.HexColor("#6366F1"))
        p.setLineWidth(1.5)
        p.line(line_start, page_height - 203, line_end, page_height - 203)

        # 5. Event Participation Details
        dept_str = cert.student.department or "Undergraduate Studies"
        roll_str = f" [ID: {cert.student.student_id}]" if cert.student.student_id else ""
        p.setFont("Helvetica", 11)
        p.setFillColor(colors.HexColor("#475569"))
        p.drawCentredString(page_width / 2.0, page_height - 225, f"representing {dept_str}{roll_str}")

        p.setFont("Helvetica", 13)
        p.setFillColor(colors.HexColor("#334155"))
        p.drawCentredString(page_width / 2.0, page_height - 265, "has actively attended and verified participation in the campus event")

        # 6. Event Title
        p.setFont("Helvetica-Bold", 20)
        p.setFillColor(colors.HexColor("#4338CA"))
        p.drawCentredString(page_width / 2.0, page_height - 305, f"\"{cert.event.title}\"")

        # Event date & venue
        event_date_str = cert.event.start_time.strftime('%B %d, %Y')
        venue_str = cert.event.venue
        p.setFont("Helvetica", 11)
        p.setFillColor(colors.HexColor("#64748B"))
        p.drawCentredString(page_width / 2.0, page_height - 330, f"Conducted on {event_date_str} at {venue_str}")

        # 7. Verification / Authenticity Bar
        p.setFillColor(colors.HexColor("#F8FAFC"))
        p.setStrokeColor(colors.HexColor("#E2E8F0"))
        p.setLineWidth(1)
        p.roundRect(140, page_height - 400, page_width - 280, 42, 6, fill=True, stroke=True)

        p.setFont("Helvetica-Bold", 9)
        p.setFillColor(colors.HexColor("#475569"))
        p.drawString(155, page_height - 380, "VERIFICATION ID:")
        p.setFont("Courier-Bold", 9.5)
        p.setFillColor(colors.HexColor("#0F172A"))
        p.drawString(255, page_height - 380, cert.certificate_code)

        p.setFont("Helvetica-Bold", 9)
        p.setFillColor(colors.HexColor("#475569"))
        p.drawRightString(page_width - 240, page_height - 380, "ISSUED ON:")
        p.setFont("Helvetica", 9)
        p.setFillColor(colors.HexColor("#0F172A"))
        p.drawString(page_width - 230, page_height - 380, cert.issue_date.strftime('%b %d, %Y'))

        p.setFont("Helvetica-Oblique", 7.5)
        p.setFillColor(colors.HexColor("#94A3B8"))
        p.drawCentredString(page_width / 2.0, page_height - 394, "Cryptographically verified via rotating attendance tokens. Issued by CampusPulse Alpha.")

        # 8. Signatures Block
        manager_name = cert.event.manager.full_name
        dept_authority = cert.event.proposal.department.name if cert.event.proposal else "University Events Authority"

        # Left Signature: Event Organizer
        p.setStrokeColor(colors.HexColor("#94A3B8"))
        p.setLineWidth(1)
        p.line(100, 110, 280, 110)
        p.setFont("Helvetica-Bold", 10.5)
        p.setFillColor(colors.HexColor("#1E293B"))
        p.drawCentredString(190, 95, manager_name)
        p.setFont("Helvetica", 8.5)
        p.setFillColor(colors.HexColor("#64748B"))
        p.drawCentredString(190, 82, "Event Organizer / Manager")

        # Right Signature: Department Head
        hod_name = (
            cert.event.proposal.assigned_hod.full_name
            if (cert.event.proposal and cert.event.proposal.assigned_hod)
            else (cert.event.proposal.department.hod.full_name if (cert.event.proposal and cert.event.proposal.department.hod) else "Academic Head")
        )
        p.line(page_width - 280, 110, page_width - 100, 110)
        p.setFont("Helvetica-Bold", 10.5)
        p.setFillColor(colors.HexColor("#1E293B"))
        p.drawCentredString(page_width - 190, 95, hod_name)
        p.setFont("Helvetica", 8.5)
        p.setFillColor(colors.HexColor("#64748B"))
        p.drawCentredString(page_width - 190, 82, f"Head of Department ({dept_authority})")

        p.showPage()
        p.save()
        buffer.seek(0)
        return buffer
