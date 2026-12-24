from app.services.validation import (
    load_default_template,
    validate_document_report,
)


def complete_fields():
    return {
        "buyer_name": {
            "value": "Alice Buyer",
            "confidence": 0.90,
            "source_page": 1,
        },
        "seller_name": {
            "value": "Bob Seller",
            "confidence": 0.90,
            "source_page": 1,
        },
        "property_id": {
            "value": "PROP-123",
            "confidence": 0.90,
            "source_page": 1,
        },
        "agreement_date": {
            "value": "01/01/2025",
            "confidence": 0.90,
            "source_page": 1,
        },
        "property_value": {
            "value": "₹5,000,000",
            "confidence": 0.90,
            "source_page": 1,
        },
    }


def complete_sale_text():
    return (
        "SALE AGREEMENT\n"
        "Payment Terms: 10% advance\n"
        "Possession: 01/02/2025\n"
        "Termination: Written notice\n"
    )


def test_complete_document_passes_template_validation():
    report = validate_document_report(
        "sale_agreement",
        complete_fields(),
        0.95,
        complete_sale_text(),
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "PASSED"
    assert report.review_required is False
    assert report.passed_checks


def test_missing_mandatory_fields_are_incomplete():
    fields = complete_fields()
    fields.pop("buyer_name")

    report = validate_document_report(
        "sale_agreement",
        fields,
        0.95,
        complete_sale_text(),
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "INCOMPLETE"
    assert any(
        finding["field_key"] == "buyer_name"
        and finding["validation_status"] == "INCOMPLETE"
        for finding in report.missing_fields
    )


def test_incorrect_formats_fail_validation():
    fields = complete_fields()
    fields["agreement_date"]["value"] = "not-a-date"
    fields["property_id"]["value"] = "bad"
    fields["property_value"]["value"] = "unknown"

    report = validate_document_report(
        "sale_agreement",
        fields,
        0.95,
        complete_sale_text(),
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "FAILED"
    assert {finding["field_key"] for finding in report.failed_checks} >= {
        "agreement_date",
        "property_id",
        "property_value",
    }


def test_missing_clauses_fail_validation():
    report = validate_document_report(
        "sale_agreement",
        complete_fields(),
        0.95,
        "SALE AGREEMENT",
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "FAILED"
    assert any(
        finding["code"] == "MISSING_CLAUSE"
        for finding in report.clause_deviations
    )


def test_modified_clause_needs_review():
    report = validate_document_report(
        "sale_agreement",
        complete_fields(),
        0.95,
        (
            "SALE AGREEMENT\n"
            "Payment Schedule: 10% advance\n"
            "Possession: 01/02/2025\n"
            "Termination: Written notice\n"
        ),
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "NEEDS_REVIEW"
    assert any(
        finding["code"] == "MODIFIED_CLAUSE"
        for finding in report.clause_deviations
    )


def test_low_confidence_extraction_needs_review():
    fields = complete_fields()
    fields["buyer_name"]["confidence"] = 0.40

    report = validate_document_report(
        "sale_agreement",
        fields,
        0.95,
        complete_sale_text(),
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "NEEDS_REVIEW"
    assert any(
        finding["code"] == "LOW_FIELD_CONFIDENCE"
        for finding in report.findings
    )


def test_risky_clause_wording_needs_review():
    report = validate_document_report(
        "sale_agreement",
        complete_fields(),
        0.95,
        (
            "SALE AGREEMENT\n"
            "Payment Terms: payment at sole discretion\n"
            "Possession: 01/02/2025\n"
            "Termination: Written notice\n"
        ),
        (),
        load_default_template("sale_agreement"),
    )

    assert report.overall_status == "NEEDS_REVIEW"
    assert any(
        finding["code"] == "RISKY_CLAUSE_WORDING"
        for finding in report.clause_deviations
    )
