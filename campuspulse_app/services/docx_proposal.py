"""
CampusPulse — Event Proposal DOCX Report Generator
Generates a formal, professional prior-approval report (.docx) for HOD review.
"""

import os
from io import BytesIO
from datetime import datetime
from django.conf import settings
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn


class DocxBytesIO(BytesIO):
    def __len__(self):
        return self.getbuffer().nbytes

    def __bool__(self):
        return True


class ProposalDocxGenerator:

    @classmethod
    def _set_cell_background(cls, cell, fill_color):
        """Set shading background color for a table cell (e.g. 'F1F5F9')."""
        tc_pr = cell._tc.get_or_add_tcPr()
        shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_color}"/>')
        tc_pr.append(shd)

    @classmethod
    def _set_cell_margins(cls, cell, top=120, bottom=120, left=180, right=180):
        """Set cell padding in dxa (1 pt = 20 dxa)."""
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
    def generate(cls, proposal) -> BytesIO:
        doc = Document()

        # Set page margins (0.75 in)
        for section in doc.sections:
            section.top_margin = Inches(0.75)
            section.bottom_margin = Inches(0.75)
            section.left_margin = Inches(0.75)
            section.right_margin = Inches(0.75)

        # Header Title
        title_p = doc.add_paragraph()
        title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_run = title_p.add_run("CAMPUSPULSE ALPHA — OFFICIAL EVENT PROPOSAL")
        title_run.font.name = "Arial"
        title_run.font.size = Pt(16)
        title_run.font.bold = True
        title_run.font.color.rgb = RGBColor(30, 41, 59) # Slate-800

        sub_p = doc.add_paragraph()
        sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub_run = sub_p.add_run("Formal Prior-Approval & Administrative Review Submission")
        sub_run.font.name = "Arial"
        sub_run.font.size = Pt(10.5)
        sub_run.font.color.rgb = RGBColor(100, 116, 139) # Slate-500

        doc.add_paragraph() # Spacing

        # Metadata Table
        meta_table = doc.add_table(rows=4, cols=4)
        meta_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        meta_table.autofit = False

        meta_data = [
            [("Proposal ID", True), (f"CP-PROP-{proposal.id:04d}", False), ("Status", True), (f"{proposal.status}", False)],
            [("Department", True), (proposal.department.name, False), ("Category", True), (proposal.category.name, False)],
            [("Coordinator", True), (proposal.coordinator.full_name, False), ("Submission Date", True), (proposal.submitted_at.strftime('%b %d, %Y') if proposal.submitted_at else "Draft (Unsubmitted)", False)],
            [("Assigned HOD", True), (proposal.assigned_hod.full_name if proposal.assigned_hod else (proposal.department.hod.full_name if proposal.department.hod else "Unassigned"), False), ("Proposed Date", True), (proposal.proposed_date.strftime('%b %d, %Y'), False)],
        ]

        col_widths = [Inches(1.5), Inches(2.0), Inches(1.5), Inches(2.0)]
        for r_idx, row in enumerate(meta_table.rows):
            for c_idx, cell in enumerate(row.cells):
                cell.width = col_widths[c_idx]
                cls._set_cell_margins(cell, top=100, bottom=100, left=140, right=140)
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
                if is_hdr:
                    r.font.color.rgb = RGBColor(71, 85, 105)
                else:
                    r.font.color.rgb = RGBColor(15, 23, 42)

        doc.add_paragraph()

        # Section 1: Event Specification
        h1 = doc.add_heading("1. Event Overview & Specification", level=1)
        h1.runs[0].font.name = "Arial"
        h1.runs[0].font.size = Pt(13)
        h1.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        spec_table = doc.add_table(rows=6, cols=2)
        spec_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        spec_table.autofit = False

        specs = [
            ("Event Title", proposal.title),
            ("Proposed Date & Time", f"{proposal.start_time.strftime('%b %d, %Y, %I:%M %p')} to {proposal.end_time.strftime('%I:%M %p')}"),
            ("Venue / Location", proposal.venue),
            ("Intended Audience", proposal.intended_audience),
            ("Expected Attendees", f"{proposal.expected_attendees} students / delegates"),
            ("Resource Persons / Guests", proposal.speakers_guests or "Internal faculty and student organizers"),
        ]

        spec_widths = [Inches(2.2), Inches(4.8)]
        for r_idx, row in enumerate(spec_table.rows):
            for c_idx, cell in enumerate(row.cells):
                cell.width = spec_widths[c_idx]
                cls._set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
                if c_idx == 0:
                    cls._set_cell_background(cell, "F8FAFC")
                cell_p = cell.paragraphs[0]
                cell_p.paragraph_format.space_before = Pt(0)
                cell_p.paragraph_format.space_after = Pt(0)
                r = cell_p.add_run(specs[r_idx][c_idx])
                r.font.name = "Arial"
                r.font.size = Pt(9.5)
                r.font.bold = (c_idx == 0)

        doc.add_paragraph()

        # Section 2: Objectives & Description
        h2 = doc.add_heading("2. Objectives & Description", level=1)
        h2.runs[0].font.name = "Arial"
        h2.runs[0].font.size = Pt(13)
        h2.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        obj_title = doc.add_paragraph()
        r = obj_title.add_run("Key Objectives:")
        r.font.name = "Arial"
        r.font.bold = True
        r.font.size = Pt(10)

        obj_p = doc.add_paragraph(proposal.objectives)
        obj_p.paragraph_format.left_indent = Inches(0.2)

        desc_title = doc.add_paragraph()
        r = desc_title.add_run("Detailed Description:")
        r.font.name = "Arial"
        r.font.bold = True
        r.font.size = Pt(10)

        desc_p = doc.add_paragraph(proposal.description)
        desc_p.paragraph_format.left_indent = Inches(0.2)

        doc.add_paragraph()

        # Section 3: Schedule & Program Agenda
        h3 = doc.add_heading("3. Program Schedule & Agenda", level=1)
        h3.runs[0].font.name = "Arial"
        h3.runs[0].font.size = Pt(13)
        h3.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        sched_p = doc.add_paragraph(proposal.schedule_agenda)
        sched_p.paragraph_format.left_indent = Inches(0.2)

        doc.add_paragraph()

        # Section 4: Budget & Resource Requirements
        h4 = doc.add_heading("4. Financial & Logistical Requirements", level=1)
        h4.runs[0].font.name = "Arial"
        h4.runs[0].font.size = Pt(13)
        h4.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        res_table = doc.add_table(rows=3, cols=2)
        res_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        res_table.autofit = False

        res_data = [
            ("Estimated Total Budget", f"₹ {proposal.estimated_budget:,.2f}"),
            ("Budget Itemization", proposal.budget_breakdown or "Included in departmental allocation"),
            ("Equipment & Facilities", proposal.equipment_facilities or "Standard classroom / auditorium projection and audio"),
        ]

        for r_idx, row in enumerate(res_table.rows):
            for c_idx, cell in enumerate(row.cells):
                cell.width = spec_widths[c_idx]
                cls._set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
                if c_idx == 0:
                    cls._set_cell_background(cell, "F8FAFC")
                cell_p = cell.paragraphs[0]
                cell_p.paragraph_format.space_before = Pt(0)
                cell_p.paragraph_format.space_after = Pt(0)
                r = cell_p.add_run(res_data[r_idx][c_idx])
                r.font.name = "Arial"
                r.font.size = Pt(9.5)
                r.font.bold = (c_idx == 0)

        doc.add_paragraph()

        # Section 5: Safety & Security
        h5 = doc.add_heading("5. Safety, Security & Crowd Management", level=1)
        h5.runs[0].font.name = "Arial"
        h5.runs[0].font.size = Pt(13)
        h5.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        safety_p = doc.add_paragraph(proposal.safety_logistics or "Standard campus safety protocols and student volunteer management apply.")
        safety_p.paragraph_format.left_indent = Inches(0.2)

        doc.add_paragraph()

        # Section 6: Coordinator Affirmation & Signatures
        h6 = doc.add_heading("6. Declarations & Administrative Signatures", level=1)
        h6.runs[0].font.name = "Arial"
        h6.runs[0].font.size = Pt(13)
        h6.runs[0].font.color.rgb = RGBColor(30, 41, 59)

        sign_table = doc.add_table(rows=3, cols=2)
        sign_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        sign_table.autofit = False

        sign_widths = [Inches(3.5), Inches(3.5)]

        # Row 0: Headers
        sign_table.rows[0].cells[0].paragraphs[0].add_run("SUBMITTED BY (EVENT COORDINATOR)").bold = True
        cls._set_cell_background(sign_table.rows[0].cells[0], "F1F5F9")
        sign_table.rows[0].cells[1].paragraphs[0].add_run("REVIEWED & DECIDED BY (HOD)").bold = True
        cls._set_cell_background(sign_table.rows[0].cells[1], "F1F5F9")

        # Row 1: Details
        c_text = (
            f"Name: {proposal.coordinator.full_name}\n"
            f"Email: {proposal.coordinator.email}\n"
            f"Department: {proposal.department.name}\n"
            f"Submission Date: {proposal.submitted_at.strftime('%b %d, %Y, %I:%M %p') if proposal.submitted_at else 'Draft'}\n\n"
            f"Digital Signature: Verified through CampusPulse Alpha"
        )
        sign_table.rows[1].cells[0].paragraphs[0].add_run(c_text)

        hod_name = proposal.assigned_hod.full_name if proposal.assigned_hod else (proposal.department.hod.full_name if proposal.department.hod else "Head of Department")
        decision_date = proposal.reviewed_at.strftime('%b %d, %Y, %I:%M %p') if proposal.reviewed_at else "Pending Review"
        decision_status = proposal.status

        h_text = (
            f"Name: {hod_name}\n"
            f"Decision: {decision_status}\n"
            f"Decision Date: {decision_date}\n"
            f"Comments/Reason: {proposal.rejection_reason or proposal.revision_notes or 'Proposal complies with academic and safety standards.'}\n\n"
            f"HOD Endorsement Seal: {'APPROVED ✓' if proposal.status == 'APPROVED' else 'PENDING / RECORDED'}"
        )
        sign_table.rows[1].cells[1].paragraphs[0].add_run(h_text)

        for row in sign_table.rows:
            for c_idx, cell in enumerate(row.cells):
                cell.width = sign_widths[c_idx]
                cls._set_cell_margins(cell, top=100, bottom=100, left=140, right=140)
                if cell.paragraphs and cell.paragraphs[0].runs:
                    cell.paragraphs[0].runs[0].font.name = "Arial"
                    cell.paragraphs[0].runs[0].font.size = Pt(9)

        # Footer
        footer = doc.sections[0].footer
        footer_p = footer.paragraphs[0]
        footer_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        f_run = footer_p.add_run(f"CampusPulse Alpha • Generated on {datetime.now().strftime('%b %d, %Y %I:%M %p')} • Page 1")
        f_run.font.name = "Arial"
        f_run.font.size = Pt(8)
        f_run.font.color.rgb = RGBColor(148, 163, 184)

        bio = DocxBytesIO()
        doc.save(bio)
        bio.seek(0)
        return bio
