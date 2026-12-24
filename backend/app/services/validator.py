from app.services.validation import validate_document


def validate(doc_type: str, fields: dict, classification_confidence: float):
    return validate_document(doc_type, fields, classification_confidence)
