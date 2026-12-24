from types import SimpleNamespace

from app.services.validation.field_validator import normalize_fields
from app.services.validation.report_service import (
    _build_summary,
    _enrich_findings,
)


def test_field_alias_mapping_uses_canonical_names():
    fields = normalize_fields({
        "tenant": "Alice",
        "landlord": "Bob",
        "property": "10 Main Road",
        "lease_commencement_date": "01/01/2025",
        "lease_termination_date": "31/12/2025",
    })

    assert fields["tenant_name"]["value"] == "Alice"
    assert fields["landlord_name"]["value"] == "Bob"
    assert fields["property_address"]["value"] == "10 Main Road"
    assert fields["lease_start_date"]["value"] == "01/01/2025"
    assert fields["lease_end_date"]["value"] == "31/12/2025"


def test_existing_document_fields_enrich_validation_findings():
    findings = [{
        "field_key": "tenant_name",
        "actual_value": None,
        "validation_status": "NEEDS_REVIEW",
        "code": "FIELD_VALIDATED",
    }]
    fields = [{
        "field_key": "tenant_name",
        "field_value": "Alice",
        "confidence": 0.88,
        "source_page": 2,
    }]

    enriched = _enrich_findings(findings, fields)

    assert enriched[0]["actual_value"] == "Alice"
    assert enriched[0]["confidence"] == 0.88
    assert enriched[0]["source_page"] == 2
    assert enriched[0]["validation_status"] == "PASSED"


def test_summary_counts_actual_validation_findings():
    findings = [
        {
            "field_key": "tenant_name",
            "code": "FIELD_VALIDATED",
            "validation_status": "PASSED",
            "clause_name": None,
        },
        {
            "field_key": "landlord_name",
            "code": "MISSING_REQUIRED_DATA",
            "validation_status": "INCOMPLETE",
            "clause_name": None,
        },
        {
            "field_key": "rent",
            "code": "MISSING_CLAUSE",
            "validation_status": "FAILED",
            "clause_name": "rent",
        },
        {
            "field_key": "lease_start_date",
            "code": "LOW_FIELD_CONFIDENCE",
            "validation_status": "NEEDS_REVIEW",
            "clause_name": None,
        },
    ]

    summary = _build_summary(findings, {})

    assert summary["overall_status"] == "FAILED"
    assert len(summary["passed_checks"]) == 1
    assert len(summary["failed_checks"]) == 1
    assert len(summary["missing_fields"]) == 1
    assert len(summary["needs_review"]) == 1
    assert len(summary["clause_deviations"]) == 1
    assert summary["completeness_score"] == 33.33
