from app.services.classification import classify_document
from app.services.extraction.structured import extract_structured
from app.services.extraction.types import PageText


def extract_fields(text: str):
    category = classify_document(text).category
    return extract_structured(
        text,
        category,
        (PageText(1, text),),
    )
