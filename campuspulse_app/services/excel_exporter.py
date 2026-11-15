"""
CampusPulse - Attendance Excel Report (.xlsx) Exporter
Generates professional spreadsheets with formula injection defense,
summary KPI metrics, frozen panes, and readable auto-sized columns.
"""

import io
from datetime import datetime
from django.http import HttpResponse
from django.utils.text import slugify
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

class AttendanceExcelExporter:

    @staticmethod
    def escape_formula(value) -> str:
        if value is None:
            return ""
        s = str(value)
        if s and s[0] in ('=', '+', '-', '@', '\t', '\r'):
            return f"'{s}"
        return s

    @classmethod
    def export(cls, event, manager) -> HttpResponse:
        # Fetch confirmed RSVPs and attendance records
        registrants = []
        rsvps = event.rsvps.filter(status='REGISTERED').select_related('student').order_by('student__full_name')

        attendance_map = {
            rec.student_id: rec
            for rec in event.attendance_records.all()
        }

        total_registered = rsvps.count()
        present_count = 0

        for rsvp in rsvps:
            u = rsvp.student
            att = attendance_map.get(u.id)
            if att:
                present_count += 1
            registrants.append({
                'full_name': u.full_name,
                'email': u.email,
                'student_code': u.student_id or 'N/A',
                'department': u.department or 'N/A',
                'year_of_study': f"Year {u.year_of_study}" if u.year_of_study else 'N/A',
                'rsvp_status': rsvp.status,
                'registered_at': rsvp.registered_at.strftime('%Y-%m-%d %I:%M %p') if rsvp.registered_at else '',
                'attendance_id': att.id if att else None,
                'verified_at': att.verified_at.strftime('%Y-%m-%d %I:%M %p') if att and att.verified_at else 'Absent',
                'checkin_method': att.method if att else '—',
            })

        absent_count = total_registered - present_count
        turnout_pct = round((present_count / total_registered) * 100, 1) if total_registered > 0 else 0.0

        # Build workbook
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Attendance Roster"

        # Fonts & Fills
        font_brand = Font(name="Calibri", size=16, bold=True, color="1E1B4B")
        font_title = Font(name="Calibri", size=13, bold=True, color="312E81")
        font_sub = Font(name="Calibri", size=10, italic=True, color="4B5563")
        font_bold = Font(name="Calibri", size=11, bold=True, color="111827")
        font_kpi_val = Font(name="Calibri", size=14, bold=True, color="1E1B4B")
        font_kpi_lbl = Font(name="Calibri", size=9, bold=True, color="6B7280")
        font_th = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        font_td = Font(name="Calibri", size=10, color="111827")

        fill_header = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")
        fill_kpi = PatternFill(start_color="EEF2FF", end_color="EEF2FF", fill_type="solid")
        fill_zebra = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")

        thin_side = Side(border_style="thin", color="E5E7EB")
        border_all = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        # Title Block
        ws["A1"] = "CampusPulse — Official Attendance & Turnout Report"
        ws["A1"].font = font_brand
        ws["A2"] = f"Event: {cls.escape_formula(event.title)}"
        ws["A2"].font = font_title
        ws["A3"] = f"Venue: {cls.escape_formula(event.venue)} | Scheduled: {event.start_time.strftime('%b %d, %Y %I:%M %p')} - {event.end_time.strftime('%I:%M %p')}"
        ws["A3"].font = font_sub
        ws["A4"] = f"Event Manager: {cls.escape_formula(manager.full_name)} | Generated: {datetime.now().strftime('%Y-%m-%d %I:%M %p')}"
        ws["A4"].font = font_sub

        # KPI Summary Cards (Row 6-7)
        kpi_metrics = [
            ("A", "B", "TOTAL REGISTERED", str(total_registered)),
            ("C", "D", "PRESENT (CHECKED IN)", str(present_count)),
            ("E", "F", "ABSENT", str(absent_count)),
            ("G", "H", "TURNOUT RATE", f"{turnout_pct}%"),
        ]

        for col1, col2, label, val in kpi_metrics:
            cell_lbl = f"{col1}6"
            cell_val = f"{col1}7"
            ws[cell_lbl] = label
            ws[cell_lbl].font = font_kpi_lbl
            ws[cell_lbl].fill = fill_kpi
            ws[cell_lbl].alignment = Alignment(horizontal="center", vertical="center")

            ws[cell_val] = val
            ws[cell_val].font = font_kpi_val
            ws[cell_val].fill = fill_kpi
            ws[cell_val].alignment = Alignment(horizontal="center", vertical="center")

            ws[cell_lbl].border = border_all
            ws[cell_val].border = border_all

        # Roster Table Header (Row 10)
        headers = [
            ("#", 6),
            ("Student Full Name", 26),
            ("Campus Email", 28),
            ("Roll / Student ID", 18),
            ("Department", 24),
            ("Year", 10),
            ("RSVP Status", 14),
            ("Registration Time", 20),
            ("Verified Check-In", 20),
            ("Method", 14),
        ]

        row_idx = 10
        for col_idx, (h_text, _) in enumerate(headers, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=h_text)
            cell.font = font_th
            cell.fill = fill_header
            cell.alignment = Alignment(horizontal="center" if col_idx in (1, 6, 7, 10) else "left", vertical="center")
            cell.border = border_all

        # Table Rows
        row_idx = 11
        for i, reg in enumerate(registrants, start=1):
            is_present = bool(reg['attendance_id'])
            row_vals = [
                i,
                cls.escape_formula(reg['full_name']),
                cls.escape_formula(reg['email']),
                cls.escape_formula(reg['student_code']),
                cls.escape_formula(reg['department']),
                reg['year_of_study'],
                reg['rsvp_status'],
                reg['registered_at'],
                reg['verified_at'],
                reg['checkin_method'],
            ]

            is_even = (i % 2 == 0)
            for col_idx, val in enumerate(row_vals, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=val)
                cell.font = font_td
                if is_even:
                    cell.fill = fill_zebra
                cell.border = border_all
                if col_idx in (1, 6, 7, 10):
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                elif col_idx in (8, 9):
                    cell.alignment = Alignment(horizontal="center" if not is_present and col_idx == 9 else "left", vertical="center")
                    if col_idx == 9 and not is_present:
                        cell.font = Font(name="Calibri", size=10, color="9CA3AF", italic=True)

            row_idx += 1

        # Freeze Panes at Row 11
        ws.freeze_panes = "A11"

        # Set Column Widths
        for col_idx, (_, width) in enumerate(headers, start=1):
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = width

        # Stream Excel bytes
        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)

        filename = f"Attendance_{slugify(event.title)}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        response = HttpResponse(
            stream.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
