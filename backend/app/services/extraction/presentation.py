from io import BytesIO

from pptx import Presentation

from app.services.extraction.errors import CorruptedDocumentError
from app.services.extraction.types import ExtractedDocument, PageText


def extract_pptx(content: bytes) -> ExtractedDocument:
    try:
        presentation = Presentation(BytesIO(content))
        pages = []
        for number, slide in enumerate(presentation.slides, start=1):
            text = "\n".join(
                shape.text
                for shape in slide.shapes
                if hasattr(shape, "text") and shape.text.strip()
            )
            pages.append(PageText(number, text))
        text = "\n\n".join(
            f"[Slide {page.page_number}]\n{page.text}"
            for page in pages
        )
    except Exception as exc:
        raise CorruptedDocumentError("The PPTX could not be read.") from exc

    return ExtractedDocument(
        text=text,
        pages=tuple(pages),
        method="pptx",
    )
