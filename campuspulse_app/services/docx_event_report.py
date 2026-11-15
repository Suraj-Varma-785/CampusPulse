"""
CampusPulse — Event Completion DOCX Report Generator
Generates a comprehensive post-event report (.docx) including actual verified attendance,
absentee roaster, retrospective insights, organizer credits, and certificate stats.
"""

from io import BytesIO
from datetime import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls


class DocxBytesIO(BytesIO):
    def __len__(self):
        return self.getbuffer().nbytes

    def __bool__(self):
        return True


class EventReportDocxGenerator:

    @classmethod
    def _set_cell_background(cls, cell, fill_color):
        tc_pr = cell._tc.get_or_add_tcPr()
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_color}"/>')
        tc_pr.append(shd)

    @classmethod
    def _set_cell_margins(cls, cell, top=100, bottom=100, left=140, right=140):
        tc_pr = cell._tc.get_or_add_tcPr()
        tc_mar = parse_xml(
            f'<w:tcMar {nsdecls("w")}>'
            f'<w:top w:w="{top}" w:type="dxa"/>'
            f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
            f'<w:left w:w="{left}" w:type="dxa"/>'
            f'<w:right w:w="{right}" w:type="dxa"/>'
            f'</w:tcMar>'
        )
        tc_pr.append(tc_mar)

    @classmethod
    def generate(cls, event) -> BytesIO:
        doc = Document()

        for section in doc.sections:
            section.top_margin = Inches(0.75)
            section.bottom_margin = Inches(0.75)
            section.left_margin = Inches(0.75)
            section.right_margin = Inches(0.75)

        # Header Title
        title_p = doc.add_paragraph()
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_run = title_p.add_run("CAMPUSPULSE ALPHA — POST-EVENT COMPLETION REPORT")
        title_run.font.name = "Arial"
        title_run.font.size = Pt(16)
        title_run.font.bold = True
        title_run.font.color.rgb = RGBColor(15, 23, 42)

        sub_p = doc.add_paragraph()
        sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_run = sub_p.add_run(f"Comprehensive Audit & Performance Report for {event.title}")
        sub_run.font.name = "Arial"
        sub_run.font.size = Pt(10.5)
        sub_run.font.color.rgb = RGBColor(100, 116, 139)

        doc.add_paragraph()

        # Compute attendance metrics from live database
        rsvps = event.rsvps.filter(status='REGISTERED').select_related('student')
        records = event.attendance_records.all().select_related('student')
        attended_student_ids = {r.student_id for r in records}

        total_rsvps = rsvps.count()
        total_attended = len(attended_student_ids)
        total_absent = max(0, total_rsvps - total_attended)
        turnout_pct = round((total_attended / total_rsvps * 100), 1) if total_rsvps > 0 else 0.0

        qr_count = records.filter(method='QR_SCAN').count()
        manual_count = records.filter(method='MANUAL_CODE').count()
        certificates_count = event.certificates.count()

        # Metadata Table
        meta_table = doc.add_table(rows=4, cols=4)
        meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        meta_table.autofit = False

        dept_name = event.proposal.department.name if event.proposal else (event.manager.department or "Department of Campus Life")
        completion_str = event.completed_at.strftime('%b %d, %Y, %I:%M %p') if event.completed_at else "Recorded Completed"

        meta_data = [
            [("Event ID", True), (f"CP-EVT-{event.id:04d}", False), ("Status", True), (f"{event.status}", False)],
            [("Department / Unit", True), (dept_name, False), ("Category", True), (event.category.name, False)],
            [("Organizing Manager", True), (event.manager.full_name, False), ("Venue", True), (event.venue, False)],
            [("Completion Timestamp", True), (completion_str, False), ("Report Date", True), (datetime.now().strftime('%b %d, %Y'), False)],
        ]

        col_widths = [Inches(1.5), Inches(2.0), Inches(1.5), Inches(2.0)]
        for r_idx, row in enumerate(meta_table.rows):
            for c_idx, cell in enumerate(row.cells):
                cell.width = col_widths[c_idx]
                cls._set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
                text, is_hdr = meta_data[r_idx][c_idx]
                if is_hdr:
                    cls._set_cell_background(cell, "F1F5F9")
                cell_p = cell.paragraphs[0]
                cell_p.paragraph_format.space_before = Pt(0)
                cell_p.paragraph_format.space_after = Pt(0)
                r = cell_p.add_run(text)
                r.font.name = "Arial"
                r.font.size = Pt(9.5)
                r.font.bold = is_hdr
                r.font.color.rgb = RGBColor(71, 85, 105) if is_hdr else RGBColor(15, 23, 42)

        doc.add_paragraph()

        # Section 1: Executive KPI Metrics
        h1 = doc.add_heading("1. Verified Attendance & Turnout Summary", level=1)
        h1.runs[0].font.name = "Arial"
        h1.runs[0].font.size = Pt(13)
        h1.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        kpi_table = doc.add_table(rows=2, cols=4)
        kpi_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        kpi_table.autofit = False

        kpi_headers = ["Total RSVPs", "Verified Present", "Absent / No-Show", "Turnout Rate"]
        kpi_values = [str(total_rsvps), str(total_attended), str(total_absent), f"{turnout_pct}%"]

        for c_idx in range(4):
            hdr_cell = kpi_table.rows[0].cells[c_idx]
            hdr_cell.width = Inches(1.75)
            cls._set_cell_background(hdr_cell, "F8FAFC")
            cls._set_cell_margins(hdr_cell, top=80, bottom=80, left=100, right=100)
            hp = hdr_cell.paragraphs[0]
            hr = hp.add_run(kpi_headers[c_idx])
            hr.font.name = "Arial"
            hr.font.size = Pt(9)
            hr.font.bold = True
            hr.font.color.rgb = RGBColor(100, 116, 139)

            val_cell = kpi_table.rows[1].cells[c_idx]
            val_cell.width = Inches(1.75)
            cls._set_cell_margins(val_cell, top=100, bottom=100, left=100, right=100)
            vp = val_cell.paragraphs[0]
            vr = vp.add_run(kpi_values[c_idx])
            vr.font.name = "Arial"
            vr.font.size = Pt(14)
            vr.font.bold = True
            vr.font.color.rgb = RGBColor(15, 23, 42)

        doc.add_paragraph()

        # Section 2: Verification Breakdown & Certificates
        h2 = doc.add_heading("2. Verification Methods & Certificates Issued", level=1)
        h2.runs[0].font.name = "Arial"
        h2.runs[0].font.size = Pt(13)
        h2.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        detail_table = doc.add_table(rows=3, cols=2)
        detail_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        detail_table.autofit = False

        details = [
            ("QR Camera Scan Check-ins", f"{qr_count} students (verified with 10s cryptographic rotating token)"),
            ("Manual 6-Digit PIN Check-ins", f"{manual_count} students (fallback numeric authentication)"),
            ("Digital Attendance Certificates Issued", f"{certificates_count} tamper-evident verification certificates generated"),
        ]

        d_widths = [Inches(2.5), Inches(4.5)]
        for r_idx, row in enumerate(detail_table.rows):
            for c_idx, cell in enumerate(row.cells):
                cell.width = d_widths[c_idx]
                cls._set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
                if c_idx == 0:
                    cls._set_cell_background(cell, "F8FAFC")
                cell_p = cell.paragraphs[0]
                cell_p.paragraph_format.space_before = Pt(0)
                cell_p.paragraph_format.space_after = Pt(0)
                r = cell_p.add_run(details[r_idx][c_idx])
                r.font.name = "Arial"
                r.font.size = Pt(9.5)
                r.font.bold = (c_idx == 0)

        doc.add_paragraph()

        # Section 3: Verified Attendees Roster (Sample/Table)
        h3 = doc.add_heading("3. Verified Attendees Attendance Roster", level=1)
        h3.runs[0].font.name = "Arial"
        h3.runs[0].font.size = Pt(13)
        h3.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        if records.exists():
            att_table = doc.add_table(rows=1 + min(records.count(), 25), cols=4)
            att_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            att_table.autofit = False

            headers = ["Student Name", "Roll / Student ID", "Department", "Verification Method"]
            att_widths = [Inches(2.2), Inches(1.5), Inches(2.0), Inches(1.3)]

            for c_idx in range(4):
                cell = att_table.rows[0].cells[c_idx]
                cell.width = att_widths[c_idx]
                cls._set_cell_background(cell, "F1F5F9")
                cls._set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
                p = cell.paragraphs[0]
                r = p.add_run(headers[c_idx])
                r.font.name = "Arial"
                r.font.size = Pt(9)
                r.font.bold = True

            for idx, rec in enumerate(records[:25]):
                row = att_table.rows[idx + 1]
                vals = [
                    rec.student.full_name,
                    rec.student.student_id or "—",
                    rec.student.department or "—",
                    rec.method
                ]
                for c_idx in range(4):
                    cell = row.cells[c_idx]
                    cell.width = att_widths[c_idx]
                    cls._set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_before = Pt(0)
                    p.paragraph_format.space_after = Pt(0)
                    r = p.add_run(vals[c_idx])
                    r.font.name = "Arial"
                    r.font.size = Pt(8.5)

            if records.count() > 25:
                note_p = doc.add_paragraph(f"... and {records.count() - 25} additional verified attendees recorded in database.")
                note_p.runs[0].font.italic = True
                note_p.runs[0].font.size = Pt(8.5)
        else:
            doc.add_paragraph("No verified attendance records recorded for this event.")

        doc.add_paragraph()

        # Section 4: Event Retrospective & Outlines
        try:
            retro = event.retrospective
        except Exception:
            retro = None

        if retro and (retro.overview or retro.outcomes or retro.what_went_well or retro.lessons_learned):
            h4 = doc.add_heading("4. Event Retrospective & Outcomes", level=1)
            h4.runs[0].font.name = "Arial"
            h4.runs[0].font.size = Pt(13)
            h4.runs[0].font.color.rgb = RGBColor(30, 41, 59)

            if retro.overview:
                doc.add_paragraph("Executive Summary:").runs[0].bold = True
                doc.add_paragraph(retro.overview).paragraph_format.left_indent = Inches(0.2)
            if retro.outcomes:
                doc.add_paragraph("Key Outcomes & Achievements:").runs[0].bold = True
                doc.add_paragraph(retro.outcomes).paragraph_format.left_indent = Inches(0.2)
            if retro.what_went_well:
                doc.add_paragraph("Success Highlights:").runs[0].bold = True
                doc.add_paragraph(retro.what_went_well).paragraph_format.left_indent = Inches(0.2)
            if retro.lessons_learned:
                doc.add_paragraph("Lessons Learned & Recommendations:").runs[0].bold = True
                doc.add_paragraph(retro.lessons_learned).paragraph_format.left_indent = Inches(0.2)

        # Section 5: Organizing Credits
        credits = event.credits.all()
        if credits.exists():
            h5 = doc.add_heading("5. Organizing Committee & Key Contributors", level=1)
            h5.runs[0].font.name = "Arial"
            h5.runs[0].font.size = Pt(13)
            h5.runs[0].font.color.rgb = RGBColor(30, 41, 59)

            cred_table = doc.add_table(rows=1 + credits.count(), cols=3)
            cred_table.alignment = WD_TABLE_ALIGNMENT.CENTER
            cred_table.autofit = False

            c_widths = [Inches(2.5), Inches(2.2), Inches(2.3)]
            for c_idx, title in enumerate(["Organizer / Volunteer", "Role", "Key Contribution"]):
                cell = cred_table.rows[0].cells[c_idx]
                cell.width = c_widths[c_idx]
                cls._set_cell_background(cell, "F1F5F9")
                cls._set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
                cell.paragraphs[0].add_run(title).bold = True

            for idx, c in enumerate(credits):
                row = cred_table.rows[idx + 1]
                vals = [c.name, c.role, c.contribution or "Event organization and logistics"]
                for c_idx in range(3):
                    cell = row.cells[c_idx]
                    cell.width = c_widths[c_idx]
                    cls._set_cell_margins(cell, top=60, bottom=60, left=100, right=100)
                    cell.paragraphs[0].add_run(vals[c_idx]).font.size = Pt(9)

        # Footer
        footer = doc.sections[0].footer
        footer_p = footer.paragraphs[0]
        footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        f_run = footer_p.add_run(f"CampusPulse Alpha • Event Completion Audit • Generated on {datetime.now().strftime('%b %d, %Y %I:%M %p')}")
        f_run.font.name = "Arial"
        f_run.font.size = Pt(8)
        f_run.font.color.rgb = RGBColor(148, 163, 184)

        bio = DocxBytesIO()
        doc.save(bio)
        bio.seek(0)
        return bio
