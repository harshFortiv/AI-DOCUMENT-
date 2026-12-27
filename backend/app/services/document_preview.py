from io import BytesIO
from pathlib import Path

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

from app.services.extraction.errors import CorruptedDocumentError


def _docx_runs(paragraph) -> list[dict]:
    return [
        {
            "text": run.text,
            "bold": bool(run.bold),
            "italic": bool(run.italic),
        }
        for run in paragraph.runs
        if run.text
    ]


def _preview_docx(content: bytes) -> dict:
    try:
        document = Document(BytesIO(content))
        blocks = []
        for paragraph in document.paragraphs:
            if not paragraph.text.strip():
                continue
            style = (paragraph.style.name or "").lower()
            heading = style.startswith("heading")
            level = int(style[-1]) if heading and style[-1].isdigit() else 1
            blocks.append({
                "type": "heading" if heading else "paragraph",
                "level": level,
                "runs": _docx_runs(paragraph),
            })

        for table in document.tables:
            blocks.append({
                "type": "table",
                "rows": [
                    [cell.text for cell in row.cells]
                    for row in table.rows
                ],
            })
    except Exception as exc:
        raise CorruptedDocumentError("The DOCX could not be read.") from exc

    return {
        "kind": "docx",
        "blocks": blocks,
    }


def _preview_xlsx(content: bytes) -> dict:
    try:
        workbook = load_workbook(
            BytesIO(content),
            read_only=True,
            data_only=True,
        )
        sheets = []
        for worksheet in workbook.worksheets:
            rows = [
                ["" if value is None else str(value) for value in row]
                for row in worksheet.iter_rows()
            ]
            sheets.append({
                "name": worksheet.title,
                "rows": rows,
            })
    except Exception as exc:
        raise CorruptedDocumentError("The XLSX could not be read.") from exc

    return {
        "kind": "xlsx",
        "sheets": sheets,
        "sheet_count": len(sheets),
    }


def _preview_pptx(content: bytes) -> dict:
    try:
        presentation = Presentation(BytesIO(content))
        slides = []
        for number, slide in enumerate(presentation.slides, start=1):
            text = [
                shape.text
                for shape in slide.shapes
                if hasattr(shape, "text") and shape.text.strip()
            ]
            slides.append({
                "number": number,
                "text": text,
            })
    except Exception as exc:
        raise CorruptedDocumentError("The PPTX could not be read.") from exc

    return {
        "kind": "pptx",
        "slides": slides,
        "slide_count": len(slides),
    }


def _preview_text(content: bytes) -> dict:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CorruptedDocumentError(
            "The text document is not valid UTF-8."
        ) from exc

    return {
        "kind": "txt",
        "text": text,
    }


def build_preview(filename: str, content: bytes) -> dict:
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        try:
            page_count = len(PdfReader(BytesIO(content)).pages)
        except Exception as exc:
            raise CorruptedDocumentError("The PDF could not be read.") from exc
        return {
            "kind": "pdf",
            "page_count": page_count,
        }
    if extension == ".docx":
        return _preview_docx(content)
    if extension == ".xlsx":
        return _preview_xlsx(content)
    if extension == ".pptx":
        return _preview_pptx(content)
    if extension == ".txt":
        return _preview_text(content)
    return {
        "kind": "unsupported",
        "message": (
            "Preview is unavailable for this file type. "
            "Use Download to open the original document."
        ),
    }
