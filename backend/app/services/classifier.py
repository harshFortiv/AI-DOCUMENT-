from app.services.classification import classify_document


def classify(text: str):
    result = classify_document(text)
    category = "agreement" if result.category == "sale_agreement" else result.category
    return category, result.confidence
