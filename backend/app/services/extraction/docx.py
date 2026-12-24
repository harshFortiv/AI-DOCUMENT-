from io import BytesIO

from docx import Document

from .errors import CorruptedDocumentError
from .types import ExtractedDocument, PageText


def extract_docx(content: bytes) -> ExtractedDocument:
    try:
        document = Document(BytesIO(content))
        lines = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                lines.append(" | ".join(cell.text for cell in row.cells))
        text = "\n".join(lines)
    except Exception as exc:
        raise CorruptedDocumentError("The DOCX could not be read.") from exc

    return ExtractedDocument(
        text=text,
        pages=(PageText(1, text),),
        method="docx",
    )
