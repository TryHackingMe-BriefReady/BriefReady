"""Development plan assessment, diagram PDF, and PDF/DOCX exporters."""

from __future__ import annotations

import base64
import binascii
import io

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from fpdf import FPDF
from PIL import Image, UnidentifiedImageError

from app.schemas import AnalysisResponse, DevPlanAssessment

MAX_DIAGRAM_IMAGE_BYTES = 5 * 1024 * 1024
MAX_DIAGRAM_IMAGE_PIXELS = 40_000_000


def _pdf_safe(text: str) -> str:
    """Normalize Unicode punctuation/symbols so core PDF fonts never raise encoding errors."""
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2713": "[OK]",
        "\u2717": "[X]",
        "\u26a0": "[!]",
        "\u00a0": " ",
        "\u2192": "->",
        "\u2026": "...",
    }
    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def _validate_image_bytes(img_bytes: bytes) -> tuple[int, int]:
    """Verify decoded bytes represent a valid, bounded raster image and return (w, h)."""
    if not img_bytes:
        raise ValueError("Diagram image payload is empty.")
    if len(img_bytes) > MAX_DIAGRAM_IMAGE_BYTES:
        raise ValueError("Diagram image payload exceeds 5 MB limit.")
    try:
        with Image.open(io.BytesIO(img_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(img_bytes)) as img:
            w, h = img.size
            if w <= 0 or h <= 0 or (w * h) > MAX_DIAGRAM_IMAGE_PIXELS:
                raise ValueError("Diagram image dimensions are invalid or too large.")
            return w, h
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Diagram image payload is not a valid image.") from exc


def decode_base64_image(raw_b64: str | None) -> bytes | None:
    """Decode base64 (with optional data URL prefix) into validated image bytes."""
    if not raw_b64:
        return None
    payload = raw_b64.split(",", 1)[1] if "," in raw_b64 else raw_b64
    payload = payload.strip()
    if not payload:
        return None
    if len(payload) > MAX_DIAGRAM_IMAGE_BYTES * 2:
        raise ValueError("Diagram image payload exceeds maximum allowed size.")
    try:
        decoded = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Invalid base64 diagram image payload.") from exc
    _validate_image_bytes(decoded)
    return decoded


def assess_dev_plan(analysis: AnalysisResponse) -> DevPlanAssessment:
    """Evaluate requirement certainty and assemble structured development plan sections."""
    r = analysis.readiness
    reasons: list[str] = []

    if r.open_conflict_count > 0:
        reasons.append(
            f"{r.open_conflict_count} unresolved contradiction(s) detected in the client request."
        )
    if r.open_critical_count > 0:
        reasons.append(
            f"{r.open_critical_count} critical requirement/decision item(s) remain open."
        )
    open_unsettled = r.open_unclear_count + r.open_missing_count
    if open_unsettled > r.confirmed_count:
        reasons.append(
            f"More items are unclear/missing ({open_unsettled}) than confirmed ({r.confirmed_count})."
        )
    if r.confirmed_count < 2 and r.resolved_count == 0:
        reasons.append("Fewer than 2 requirements are confirmed from the original text.")

    is_uncertain = len(reasons) > 0
    warning_title = (
        "High Requirement Uncertainty Detected"
        if is_uncertain
        else "Requirements Sufficiently Grounded for Draft Plan"
    )

    brief = analysis.brief
    dev_steps = "\n".join(
        f"- {n.title} [{n.actor} | {n.status.upper()}]: {n.description.replace(chr(10), ' ')}"
        for n in analysis.dev_flow.nodes
    ) or "To be confirmed"

    top_questions = "\n".join(
        f"{idx + 1}. [{q.priority.upper()}] {q.question}"
        for idx, q in enumerate(analysis.questions)
        if q.included
    ) or "No open client questions selected."

    unapproved_recs = [
        r for r in analysis.recommended if not r.dismissed
    ]
    out_of_scope_body = brief.out_of_scope_deferred.content
    if unapproved_recs:
        rec_lines = "\n".join(
            f"- [NOT INCLUDED UNLESS APPROVED] {r.label} ({r.area})"
            for r in unapproved_recs
        )
        prefix = (
            ""
            if out_of_scope_body.strip() == "None recorded."
            else f"{out_of_scope_body}\n\n"
        )
        out_of_scope_body = (
            f"{prefix}Suggested Baseline Items Awaiting Client Approval:\n{rec_lines}"
        )

    sections = [
        {"title": "1. Project Overview & Classification", "body": brief.overview.content},
        {"title": "2. Objective & Target Users", "body": f"Objective:\n{brief.objective.content}\n\nUsers & Roles:\n{brief.users_roles.content}"},
        {"title": "3. Confirmed Requirements (Quote-Backed)", "body": brief.confirmed_requirements.content},
        {"title": "4. Developer-Confirmed Clarifications", "body": brief.developer_confirmed_answers.content},
        {"title": "5. Open Unclear & Conflicting Items (TBC)", "body": brief.unclear_items.content},
        {"title": "6. Missing Decisions (TBC)", "body": brief.missing_decisions.content},
        {"title": "7. Planned Development Sequence", "body": dev_steps},
        {"title": "8. Confirmed Deliverables", "body": brief.deliverables.content},
        {"title": "9. Timeline, Budget & Definition of Done", "body": f"Timeline:\n{brief.timeline.content}\n\nBudget:\n{brief.budget.content}\n\nDefinition of Done:\n{brief.definition_of_done.content}"},
        {"title": "10. Out of Scope / Deferred & Unapproved Baseline", "body": out_of_scope_body},
        {"title": "11. Prioritised Client Questions", "body": top_questions},
    ]

    return DevPlanAssessment(
        is_uncertain=is_uncertain,
        warning_title=warning_title,
        reasons=reasons,
        confirmed_count=r.confirmed_count,
        open_blockers_count=r.open_critical_count + r.open_conflict_count,
        sections=sections,
    )


def render_diagram_only_pdf(diagram_png_bytes: bytes, category: str = "project") -> bytes:
    """Render the Dev Diagram PNG onto a clean landscape A4 PDF page."""
    img_w, img_h = _validate_image_bytes(diagram_png_bytes)

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(
        0,
        8,
        _pdf_safe(
            f"BriefReady - Development Sequence Diagram ({category.replace('_', ' ').title()})"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    avail_w = pdf.w - 20.0
    avail_h = pdf.h - 26.0
    aspect = img_w / max(1, img_h)
    draw_w = avail_w
    draw_h = draw_w / aspect
    if draw_h > avail_h:
        draw_h = avail_h
        draw_w = draw_h * aspect

    x = (pdf.w - draw_w) / 2.0
    y = 20.0 + (avail_h - draw_h) / 2.0
    pdf.image(io.BytesIO(diagram_png_bytes), x=x, y=y, w=draw_w, h=draw_h)
    return bytes(pdf.output())


def render_dev_plan_pdf(
    analysis: AnalysisResponse, diagram_png_bytes: bytes | None = None
) -> bytes:
    """Render an evidence-backed Project Development Plan PDF using fpdf2."""
    assessment = assess_dev_plan(analysis)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(
        0,
        10,
        _pdf_safe(
            f"BriefReady - Project Development Plan ({analysis.classification.category.replace('_', ' ').title()})"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(90, 90, 90)
    pdf.multi_cell(
        0,
        5,
        _pdf_safe(
            "AI-assisted draft - needs client approval. Only quote-backed or developer-confirmed "
            "facts are treated as confirmed; unresolved fields remain marked 'To be confirmed'."
        ),
    )
    pdf.ln(3)

    if assessment.is_uncertain:
        pdf.set_fill_color(254, 243, 199)
        pdf.set_draw_color(217, 119, 6)
        pdf.set_text_color(120, 53, 15)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(
            0,
            7,
            _pdf_safe(f"WARNING: {assessment.warning_title}"),
            border=1,
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_font("Helvetica", "", 9)
        warn_body = "\n".join(f"- {reason}" for reason in assessment.reasons)
        pdf.multi_cell(0, 5, _pdf_safe(warn_body), border=1, fill=True)
        pdf.ln(4)

    pdf.set_text_color(20, 20, 20)
    for sec in assessment.sections:
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_fill_color(241, 245, 249)
        pdf.cell(
            0,
            7,
            _pdf_safe(sec["title"]),
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(1)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.multi_cell(0, 5, _pdf_safe(sec["body"] or "To be confirmed"))

        # Embed diagram image directly under Section 7 when included
        if sec["title"].startswith("7.") and diagram_png_bytes:
            img = Image.open(io.BytesIO(diagram_png_bytes))
            img_w, img_h = img.size
            max_w = pdf.w - pdf.l_margin - pdf.r_margin
            draw_w = max_w
            draw_h = draw_w * (img_h / max(1, img_w))
            if draw_h > 110:
                draw_h = 110
                draw_w = draw_h * (img_w / max(1, img_h))
            if pdf.get_y() + draw_h + 6 > pdf.page_break_trigger:
                pdf.add_page()
            pdf.ln(2)
            pdf.image(
                io.BytesIO(diagram_png_bytes),
                x=pdf.l_margin,
                y=pdf.get_y(),
                w=draw_w,
                h=draw_h,
            )
            pdf.set_y(pdf.get_y() + draw_h + 3)

        pdf.ln(3)

    return bytes(pdf.output())


def render_dev_plan_docx(
    analysis: AnalysisResponse, diagram_png_bytes: bytes | None = None
) -> bytes:
    """Render an evidence-backed Project Development Plan Word document (.docx)."""
    assessment = assess_dev_plan(analysis)
    doc = Document()

    doc.add_heading(
        f"BriefReady - Project Development Plan ({analysis.classification.category.replace('_', ' ').title()})",
        level=0,
    )

    note = doc.add_paragraph(
        "AI-assisted draft - needs client approval. Only quote-backed or developer-confirmed "
        "facts are treated as confirmed; unresolved fields remain marked 'To be confirmed'."
    )
    if note.runs:
        note.runs[0].italic = True
        note.runs[0].font.size = Pt(9.5)

    if assessment.is_uncertain:
        warn_head = doc.add_paragraph()
        r_head = warn_head.add_run(f"WARNING: {assessment.warning_title}")
        r_head.bold = True
        r_head.font.color.rgb = RGBColor(180, 83, 9)
        for reason in assessment.reasons:
            doc.add_paragraph(reason, style="List Bullet")

    for sec in assessment.sections:
        doc.add_heading(sec["title"], level=2)
        doc.add_paragraph(sec["body"] or "To be confirmed")
        if sec["title"].startswith("7.") and diagram_png_bytes:
            doc.add_picture(io.BytesIO(diagram_png_bytes), width=Inches(6.2))

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
