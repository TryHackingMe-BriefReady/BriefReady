"""Safe text extraction for uploaded client request files (.txt, .md, .docx)."""

from __future__ import annotations

import base64
import binascii
import io
from pathlib import Path

from docx import Document

from app.schemas import MAX_REQUEST_CHARS

MAX_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB raw file cap
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".log"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {".docx"}


def extract_text_from_upload(filename: str, content_base64: str) -> tuple[str, bool]:
    """Decode base64 file content and extract plain text safely.

    Returns (extracted_text, truncated). Raises ValueError on unsupported or invalid files.
    """
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Upload .txt, .md, or .docx."
        )

    payload = content_base64.split(",", 1)[1] if "," in content_base64 else content_base64
    payload = payload.strip()
    if len(payload) > MAX_UPLOAD_BYTES * 2:
        raise ValueError("Uploaded file exceeds the 2 MB size limit.")

    try:
        raw_bytes = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Uploaded file payload is not valid base64.") from exc

    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded file exceeds the 2 MB size limit.")

    if ext in TEXT_EXTENSIONS:
        text = raw_bytes.decode("utf-8", errors="replace").strip()
    else:
        try:
            doc = Document(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ValueError("Could not read .docx file. Ensure it is a valid Word document.") from exc
        blocks: list[str] = []
        for para in doc.paragraphs:
            if para.text.strip():
                blocks.append(para.text.strip())
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    blocks.append(" | ".join(cells))
        text = "\n".join(blocks).strip()

    if not text:
        raise ValueError("No readable text found inside the uploaded file.")

    truncated = False
    if len(text) > MAX_REQUEST_CHARS:
        text = text[:MAX_REQUEST_CHARS]
        truncated = True
    return text, truncated
