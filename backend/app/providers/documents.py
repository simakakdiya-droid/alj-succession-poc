"""Document reading abstraction. Local: pypdf text extraction from digital PDFs.
AWS target: Amazon Textract (handles scans). Also generates fictional sample reports."""
import io
from typing import Protocol

from pypdf import PdfReader


class DocumentReader(Protocol):
    def extract_text(self, data: bytes) -> str: ...


class LocalPdfReader:
    def extract_text(self, data: bytes) -> str:
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((pg.extract_text() or "") for pg in reader.pages[:30])


def get_document_reader() -> DocumentReader:
    return LocalPdfReader()


def render_assessment_pdf(*, person: str, role: str, provider: str, assessment_type: str, assessed_on: str,
                          overall: float, strengths: list[str], gaps: list[str], fit: str) -> bytes:
    """Generate a fictional assessment report (sample data only)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buf = io.BytesIO()
    st = getSampleStyleSheet()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=f"{assessment_type} assessment - {person}")
    parts = [
        Paragraph(f"{provider} — {assessment_type.title()} Assessment Report", st["Title"]),
        Paragraph("FICTIONAL SAMPLE DATA — generated for the ALJ Succession POC", st["Italic"]),
        Spacer(1, 8),
        Paragraph(f"Participant: {person}", st["Normal"]),
        Paragraph(f"Current role: {role}", st["Normal"]),
        Paragraph(f"Assessment date: {assessed_on}", st["Normal"]),
        Paragraph(f"Overall score: {overall:.1f} / 5", st["Normal"]),
        Spacer(1, 10),
        Paragraph("Key Strengths", st["Heading2"]),
        *[Paragraph(f"- {s}", st["Normal"]) for s in strengths],
        Paragraph("Development Areas", st["Heading2"]),
        *[Paragraph(f"- {g}", st["Normal"]) for g in gaps],
        Paragraph("Fit to Role", st["Heading2"]),
        Paragraph(fit, st["Normal"]),
        Spacer(1, 10),
        Paragraph("Note: values and character are not assessed by this report.", st["Italic"]),
    ]
    doc.build(parts)
    return buf.getvalue()
