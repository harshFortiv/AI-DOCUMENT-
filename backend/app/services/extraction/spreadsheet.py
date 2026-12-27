from io import BytesIO

from openpyxl import load_workbook

from app.services.extraction.errors import CorruptedDocumentError
from app.services.extraction.types import ExtractedDocument, PageText


def extract_xlsx(content: bytes) -> ExtractedDocument:
    try:
        workbook = load_workbook(
            BytesIO(content),
            read_only=True,
            data_only=True,
        )
        pages = []
        for number, worksheet in enumerate(workbook.worksheets, start=1):
            rows = []
            for row in worksheet.iter_rows():
                rows.append(
                    " | ".join(
                        "" if value is None else str(value)
                        for value in row
                    )
                )
            pages.append(PageText(number, "\n".join(rows)))
        text = "\n\n".join(
            f"[Sheet: {worksheet.title}]\n{page.text}"
            for worksheet, page in zip(workbook.worksheets, pages)
        )
    except Exception as exc:
        raise CorruptedDocumentError("The XLSX could not be read.") from exc

    return ExtractedDocument(
        text=text,
        pages=tuple(pages),
        method="xlsx",
    )
