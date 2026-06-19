"""Storage Service - Generates PDF/DOCX exports and uploads to S3."""
import io
import json
import logging
from datetime import datetime
from typing import Optional
import boto3
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class PDFGenerator:
    def generate(self, mom: dict, meeting_id: str) -> bytes:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
        from reportlab.lib.enums import TA_CENTER, TA_LEFT

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=inch, rightMargin=inch,
                                topMargin=inch, bottomMargin=inch)
        styles = getSampleStyleSheet()
        story = []

        # Header
        title_style = ParagraphStyle("title", parent=styles["Title"], fontSize=20,
                                     textColor=colors.HexColor("#1e40af"), spaceAfter=6)
        story.append(Paragraph(mom.get("title", "Minutes of Meeting"), title_style))
        story.append(Paragraph(f"Date: {mom.get('date', '')}", styles["Normal"]))
        story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1e40af")))
        story.append(Spacer(1, 12))

        # Participants
        if mom.get("participants"):
            story.append(Paragraph("Participants", styles["Heading2"]))
            story.append(Paragraph(", ".join(mom["participants"]), styles["Normal"]))
            story.append(Spacer(1, 10))

        # Agenda
        if mom.get("agenda"):
            story.append(Paragraph("Agenda", styles["Heading2"]))
            for item in mom["agenda"]:
                story.append(Paragraph(f"• {item}", styles["Normal"]))
            story.append(Spacer(1, 10))

        # Key Discussion Points
        if mom.get("key_discussion_points"):
            story.append(Paragraph("Key Discussion Points", styles["Heading2"]))
            for point in mom["key_discussion_points"]:
                story.append(Paragraph(f"<b>{point.get('topic', '')}</b>", styles["Normal"]))
                story.append(Paragraph(point.get("details", ""), styles["Normal"]))
                story.append(Spacer(1, 6))

        # Decisions
        if mom.get("decisions_made"):
            story.append(Paragraph("Decisions Made", styles["Heading2"]))
            for d in mom["decisions_made"]:
                story.append(Paragraph(f"✓ {d}", styles["Normal"]))
            story.append(Spacer(1, 10))

        # Action Items table
        if mom.get("action_items"):
            story.append(Paragraph("Action Items", styles["Heading2"]))
            table_data = [["Task", "Owner", "Deadline", "Priority"]]
            for item in mom["action_items"]:
                table_data.append([
                    item.get("task", ""),
                    item.get("owner", "TBD"),
                    item.get("deadline", "TBD"),
                    item.get("priority", "medium").upper(),
                ])
            t = Table(table_data, repeatRows=1, colWidths=[3*inch, 1.5*inch, 1.5*inch, inch])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e40af")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eff6ff")]),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(t)
            story.append(Spacer(1, 10))

        # Summary
        if mom.get("summary"):
            story.append(Paragraph("Executive Summary", styles["Heading2"]))
            story.append(Paragraph(mom["summary"], styles["Normal"]))

        doc.build(story)
        return buf.getvalue()


class DOCXGenerator:
    def generate(self, mom: dict, meeting_id: str) -> bytes:
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH

        doc = Document()
        doc.core_properties.title = mom.get("title", "Minutes of Meeting")

        # Title
        title = doc.add_heading(mom.get("title", "Minutes of Meeting"), 0)
        title.runs[0].font.color.rgb = RGBColor(0x1e, 0x40, 0xaf)

        doc.add_paragraph(f"Date: {mom.get('date', '')}")
        doc.add_paragraph(f"Participants: {', '.join(mom.get('participants', []))}")
        doc.add_paragraph()

        sections = [
            ("Agenda", [f"• {a}" for a in mom.get("agenda", [])]),
            ("Key Discussion Points", [f"{p.get('topic', '')}: {p.get('details', '')}"
                                       for p in mom.get("key_discussion_points", [])]),
            ("Decisions Made", [f"✓ {d}" for d in mom.get("decisions_made", [])]),
        ]
        for heading, items in sections:
            if items:
                doc.add_heading(heading, 1)
                for item in items:
                    doc.add_paragraph(item)

        # Action items table
        if mom.get("action_items"):
            doc.add_heading("Action Items", 1)
            table = doc.add_table(rows=1, cols=4)
            table.style = "Table Grid"
            hdr = table.rows[0].cells
            for i, h in enumerate(["Task", "Owner", "Deadline", "Priority"]):
                hdr[i].text = h
            for item in mom["action_items"]:
                row = table.add_row().cells
                row[0].text = item.get("task", "")
                row[1].text = item.get("owner", "TBD")
                row[2].text = item.get("deadline", "TBD")
                row[3].text = item.get("priority", "medium").upper()

        if mom.get("summary"):
            doc.add_heading("Executive Summary", 1)
            doc.add_paragraph(mom["summary"])

        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()


class S3Storage:
    def __init__(self):
        self._client = boto3.client(
            "s3",
            region_name=settings.aws_region,
            aws_access_key_id=settings.aws_access_key_id,
            aws_secret_access_key=settings.aws_secret_access_key,
        )

    def upload(self, data: bytes, key: str, content_type: str) -> str:
        self._client.put_object(
            Bucket=settings.s3_bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )
        return f"https://{settings.s3_bucket}.s3.{settings.aws_region}.amazonaws.com/{key}"


class StorageService:
    def __init__(self):
        self._pdf = PDFGenerator()
        self._docx = DOCXGenerator()
        self._s3 = S3Storage() if settings.aws_access_key_id else None

    async def export_mom(self, mom: dict, meeting_id: str) -> dict:
        """Generate PDF and DOCX exports, upload to S3, return URLs."""
        urls = {}
        try:
            pdf_bytes = self._pdf.generate(mom, meeting_id)
            if self._s3:
                urls["pdf_url"] = self._s3.upload(pdf_bytes, f"mom/{meeting_id}.pdf", "application/pdf")
            else:
                urls["pdf_bytes"] = pdf_bytes  # return raw for local dev
        except Exception as e:
            logger.error("PDF generation failed: %s", e)

        try:
            docx_bytes = self._docx.generate(mom, meeting_id)
            if self._s3:
                urls["docx_url"] = self._s3.upload(
                    docx_bytes,
                    f"mom/{meeting_id}.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            else:
                urls["docx_bytes"] = docx_bytes
        except Exception as e:
            logger.error("DOCX generation failed: %s", e)

        return urls
