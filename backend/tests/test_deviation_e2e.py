import asyncio
import io
from types import SimpleNamespace

import pytest
from fastapi import UploadFile

from app.api import documents as documents_module
from app.services.validation.deviation_detector import detect_deviations
from app.services.validation.rules import ValidationTemplate


ORIGINAL_LEASE = """\
LEASE AGREEMENT
Tenant Name: Alice
Landlord Name: Bob
Property Address: 10 Main Road
Lease Start Date: 01/01/2025
Lease End Date: 31/12/2025
Monthly Rent: INR 25,000
Security Deposit: INR 50,000
Deposit Refund: 30 days
Inspection Notice: 24 hours
Termination Notice: 30 days
Subletting: prior written consent required
Property Use: residential only
"""

MODIFIED_LEASE = """\
LEASE AGREEMENT
Tenant Name: Alice
Landlord Name: Bob
Property Address: 10 Main Road
Lease Start Date: 01/01/2025
Lease End Date: 31/12/2025
Monthly Rent: INR 30,000
Security Deposit: INR 75,000
Deposit Refund: 60 days
Inspection Notice: 12 hours
Termination Notice: 60 days
Subletting: prior consent not required
Property Use: residential only
"""


def lease_template() -> ValidationTemplate:
    clauses = []
    original_lines = [
        line.strip()
        for line in ORIGINAL_LEASE.splitlines()
        if line.strip()
    ]
    clause_specs = [
        ("monthly_rent", "Monthly Rent", "financial_condition", "HIGH"),
        ("security_deposit", "Security Deposit", "financial_condition", "HIGH"),
        ("deposit_refund", "Deposit Refund", "refund_period", "MEDIUM"),
        ("inspection_notice", "Inspection Notice", "inspection_notice", "MEDIUM"),
        ("termination_notice", "Termination Notice", "termination_condition", "HIGH"),
        ("subletting", "Subletting", "subletting_terms", "CRITICAL"),
    ]
    for name, label, category, severity in clause_specs:
        expected = next(
            line for line in original_lines
            if label.lower() in line.lower()
        )
        clauses.append({
            "name": name,
            "expected_text": expected,
            "aliases": [label],
            "category": category,
            "severity": severity,
            "confidence": 0.96,
        })

    return ValidationTemplate(
        category="lease_agreement",
        name="Original Synthetic Lease",
        version=1,
        rules={
            "mandatory_fields": [],
            "field_rules": {},
            "clauses": clauses,
        },
    )


def test_original_and_modified_synthetic_lease_deviation_analysis():
    deviations = detect_deviations(
        MODIFIED_LEASE,
        (),
        lease_template(),
    )

    assert len(deviations) == 6
    by_name = {
        deviation["field_or_clause_name"]: deviation
        for deviation in deviations
    }

    assert by_name["monthly_rent"]["original_clause"] == "Monthly Rent: INR 25,000"
    assert by_name["monthly_rent"]["actual_clause"] == "Monthly Rent: INR 30,000"
    assert by_name["monthly_rent"]["deviation_category"] == "financial_condition"
    assert by_name["monthly_rent"]["severity"] == "HIGH"

    assert by_name["security_deposit"]["original_clause"] == "Security Deposit: INR 50,000"
    assert by_name["security_deposit"]["actual_clause"] == "Security Deposit: INR 75,000"
    assert by_name["security_deposit"]["deviation_category"] == "financial_condition"
    assert by_name["security_deposit"]["severity"] == "HIGH"

    assert by_name["deposit_refund"]["original_clause"] == "Deposit Refund: 30 days"
    assert by_name["deposit_refund"]["actual_clause"] == "Deposit Refund: 60 days"
    assert by_name["deposit_refund"]["deviation_category"] == "refund_period"
    assert by_name["deposit_refund"]["severity"] == "MEDIUM"

    assert by_name["inspection_notice"]["original_clause"] == "Inspection Notice: 24 hours"
    assert by_name["inspection_notice"]["actual_clause"] == "Inspection Notice: 12 hours"
    assert by_name["inspection_notice"]["deviation_category"] == "inspection_notice"
    assert by_name["inspection_notice"]["severity"] == "MEDIUM"

    assert by_name["termination_notice"]["original_clause"] == "Termination Notice: 30 days"
    assert by_name["termination_notice"]["actual_clause"] == "Termination Notice: 60 days"
    assert by_name["termination_notice"]["deviation_category"] == "termination_condition"
    assert by_name["termination_notice"]["severity"] == "HIGH"

    assert by_name["subletting"]["original_clause"] == "Subletting: prior written consent required"
    assert by_name["subletting"]["actual_clause"] == "Subletting: prior consent not required"
    assert by_name["subletting"]["deviation_category"] == "subletting_terms"
    assert by_name["subletting"]["severity"] == "CRITICAL"

    assert all(
        deviation["confidence_score"] >= 0.95
        for deviation in deviations
    )


def test_unchanged_clauses_are_not_reported():
    modified = MODIFIED_LEASE.replace(
        "Property Use: residential only",
        "Property Use: residential only",
    )
    template = lease_template()
    template.rules["clauses"].append({
        "name": "property_use",
        "expected_text": "Property Use: residential only",
        "aliases": ["Property Use"],
        "category": "property_use",
        "severity": "LOW",
        "confidence": 0.96,
    })

    deviations = detect_deviations(modified, (), template)

    assert "property_use" not in {
        deviation["field_or_clause_name"]
        for deviation in deviations
    }


class FakeQuery:
    def __init__(self, table_name, rows):
        self.table_name = table_name
        self.rows = rows
        self.row = None

    def insert(self, row):
        self.row = row
        self.rows.setdefault(self.table_name, []).append(row)
        return self

    def update(self, row):
        self.row = row
        return self

    def eq(self, *_args):
        return self

    def execute(self):
        return SimpleNamespace(data=[self.row] if self.row else [])


class FakeStorage:
    def from_(self, _bucket):
        return self

    def upload(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)

    def remove(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)


class FakeSupabase:
    def __init__(self):
        self.rows = {}
        self.storage = FakeStorage()

    def table(self, table_name):
        return FakeQuery(table_name, self.rows)


def test_deviations_persist_with_pending_review(monkeypatch):
    deviations = detect_deviations(
        MODIFIED_LEASE,
        (),
        lease_template(),
    )
    fake = FakeSupabase()
    result = SimpleNamespace(
        document_type="lease_agreement",
        classification_confidence=0.96,
        classification_method="keyword_rules",
        extraction_method="text",
        extracted_text=MODIFIED_LEASE,
        fields={},
        findings=[],
        processing_progress=100,
        deviations=deviations,
        validation_report={
            "overall_status": "PASSED",
            "review_required": False,
            "template_id": None,
            "template_version": 1,
            "completeness_score": 100,
        },
        to_dict=lambda: {
            "document_type": "lease_agreement",
            "classification_confidence": 0.96,
            "classification_method": "keyword_rules",
            "extraction_method": "text",
            "extracted_text": MODIFIED_LEASE,
            "fields": {},
            "findings": [],
            "processing_progress": 100,
            "validation": {
                "overall_status": "PASSED",
                "review_required": False,
                "template_id": None,
                "template_version": 1,
                "completeness_score": 100,
            },
            "deviations": deviations,
        },
    )
    monkeypatch.setattr(documents_module, "supabase", fake)
    monkeypatch.setattr(documents_module, "process_document", lambda *_args, **_kwargs: result)
    monkeypatch.setattr(documents_module, "_column_exists", lambda *_args: False)
    monkeypatch.setattr(
        documents_module,
        "_table_exists",
        lambda table_name: table_name == "contractual_deviations",
    )
    monkeypatch.setattr(documents_module, "log_event", lambda *_args: None)

    upload = UploadFile(
        filename="modified-lease.txt",
        file=io.BytesIO(MODIFIED_LEASE.encode("utf-8")),
    )
    response = asyncio.run(
        documents_module.upload_document(
            file=upload,
            property_ref="UNIT-1",
            user={"id": "user-123", "role": "viewer"},
            request=None,
        )
    )

    persisted = fake.rows["contractual_deviations"]
    assert response["status"] == "needs_review"
    assert len(persisted) == 6
    assert all(row["review_status"] == "PENDING" for row in persisted)
    assert {
        row["field_or_clause_name"]
        for row in persisted
    } == {
        "monthly_rent",
        "security_deposit",
        "deposit_refund",
        "inspection_notice",
        "termination_notice",
        "subletting",
    }
