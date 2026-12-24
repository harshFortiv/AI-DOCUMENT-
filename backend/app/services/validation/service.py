from .engine import validate_document as validate_with_engine
from .rules import default_template


def validate_document(
    category: str,
    fields: dict,
    classification_confidence: float,
    source_text: str = "",
    pages=(),
    template=None,
):
    selected_template = template or default_template(category)
    report = validate_with_engine(
        category,
        fields,
        classification_confidence,
        source_text,
        pages,
        selected_template,
    )
    return report.findings
