from .clause_validator import validate_clauses
from .field_validator import validate_fields
from .report_generator import generate_report
from .rules import ValidationTemplate


def validate_document(
    category: str,
    fields: dict,
    classification_confidence: float,
    source_text: str,
    pages,
    template: ValidationTemplate,
):
    findings = validate_fields(
        fields,
        template,
        classification_confidence,
    )
    findings.extend(validate_clauses(source_text, pages, template))

    return generate_report(
        findings,
        template.template_id,
        template.version,
        len(template.rules.get("mandatory_fields", [])),
    )
