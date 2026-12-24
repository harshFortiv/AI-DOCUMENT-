from .errors import CorruptedDocumentError
from .types import ExtractedDocument, PageText


def extract_text(content: bytes, method: str) -> ExtractedDocument:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CorruptedDocumentError(
            "The text document is not valid UTF-8."
        ) from exc

    return ExtractedDocument(
        text=text,
        pages=(PageText(1, text),),
        method=method,
    )
