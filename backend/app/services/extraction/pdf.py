from io import BytesIO

import pypdfium2 as pdfium
from pypdf import PdfReader

from .errors import CorruptedDocumentError, OCRUnavailableError
from .ocr import ocr_image
from .types import ExtractedDocument, PageText


def extract_pdf(content: bytes) -> ExtractedDocument:
    try:
        reader = PdfReader(BytesIO(content))
        direct_pages = [
            page.extract_text() or ""
            for page in reader.pages
        ]
    except Exception as exc:
        raise CorruptedDocumentError("The PDF could not be read.") from exc

    if not direct_pages:
        raise CorruptedDocumentError("The PDF contains no pages.")

    pages = []
    used_ocr = False
    try:
        pdf_document = pdfium.PdfDocument(content)
        for index, direct_text in enumerate(direct_pages):
            text = direct_text.strip()
            if not text:
                page = pdf_document[index]
                image = page.render(scale=2).to_pil()
                text = ocr_image(image).strip()
                used_ocr = True
            pages.append(PageText(index + 1, text))
    except Exception as exc:
        if isinstance(exc, (CorruptedDocumentError, OCRUnavailableError)):
            raise
        raise CorruptedDocumentError("The PDF could not be rendered.") from exc

    return ExtractedDocument(
        text="\n".join(page.text for page in pages),
        pages=tuple(pages),
        method="pdf_ocr" if used_ocr else "pdf_text",
    )
