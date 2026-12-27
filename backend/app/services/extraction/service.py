from pathlib import Path

from .docx import extract_docx
from .errors import EmptyDocumentError, UnsupportedFormatError
from .pdf import extract_pdf
from .presentation import extract_pptx
from .spreadsheet import extract_xlsx
from .text import extract_text
from .types import ExtractedDocument


def extract_document(filename: str, content: bytes) -> ExtractedDocument:
    extension = Path(filename).suffix.lower()
    if extension not in {".pdf", ".docx", ".txt", ".csv", ".xlsx", ".pptx"}:
        raise UnsupportedFormatError(
            "Unsupported format. Upload PDF, DOCX, TXT, CSV, XLSX or PPTX."
        )
    if not content:
        raise EmptyDocumentError("The uploaded document is empty.")

    if extension == ".pdf":
        result = extract_pdf(content)
    elif extension == ".docx":
        result = extract_docx(content)
    elif extension == ".xlsx":
        result = extract_xlsx(content)
    elif extension == ".pptx":
        result = extract_pptx(content)
    else:
        result = extract_text(content, "csv" if extension == ".csv" else "text")

    if not result.text.strip():
        raise EmptyDocumentError(
            "The document contains no readable text."
        )
    return result
