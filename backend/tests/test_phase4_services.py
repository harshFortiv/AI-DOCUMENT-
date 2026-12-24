from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.review import approval_service
from app.services.templates import template_service
from app.services.validation import load_default_template
from app.services.validation.deviation_detector import detect_deviations


def test_missing_clause_creates_high_severity_deviation():
    deviations = detect_deviations(
        "SALE AGREEMENT",
        (),
        load_default_template("sale_agreement"),
    )

    assert any(
        deviation["deviation_category"] == "missing_clause"
        and deviation["severity"] == "HIGH"
        for deviation in deviations
    )


def test_modified_financial_clause_creates_deviation():
    deviations = detect_deviations(
        "SALE AGREEMENT\nPayment Schedule: 10% advance",
        (),
        load_default_template("sale_agreement"),
    )

    assert any(
        deviation["deviation_category"] == "financial_condition"
        and deviation["field_or_clause_name"] == "payment_terms"
        for deviation in deviations
    )


def test_risky_clause_wording_is_critical():
    deviations = detect_deviations(
        "SALE AGREEMENT\nPayment Terms: payment at sole discretion",
        (),
        load_default_template("sale_agreement"),
    )

    assert any(
        deviation["severity"] == "CRITICAL"
        and deviation["deviation_category"] == "unusual_wording"
        for deviation in deviations
    )


class FakeTemplateQuery:
    def __init__(self, rows, inserted):
        self.rows = rows
        self.inserted = inserted
        self.operation = None

    def select(self, *_args):
        self.operation = "select"
        return self

    def eq(self, *_args):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def limit(self, *_args):
        return self

    def maybe_single(self):
        return self

    def insert(self, row):
        self.operation = "insert"
        self.inserted.append(row)
        return self

    def update(self, row):
        self.operation = "update"
        self.inserted.append(row)
        return self

    def execute(self):
        if self.operation == "select":
            return SimpleNamespace(data=self.rows)
        if self.operation == "insert":
            row = self.inserted[-1]
            return SimpleNamespace(data=[{
                "id": "template-1",
                **row,
            }])
        return SimpleNamespace(data=[{"id": "template-1", "category": "sale_agreement"}])


class FakeTemplateSupabase:
    def __init__(self):
        self.rows = [{"version": 2}]
        self.inserted = []

    def table(self, _name):
        return FakeTemplateQuery(self.rows, self.inserted)


def test_template_creation_uses_next_version(monkeypatch):
    fake = FakeTemplateSupabase()
    monkeypatch.setattr(template_service, "supabase", fake)
    monkeypatch.setattr(template_service, "log_event", lambda *_args: None)
    payload = SimpleNamespace(
        category="sale_agreement",
        name="Sale Template",
        rules={
            "mandatory_fields": ["buyer_name"],
            "field_rules": {},
            "clauses": [],
        },
        activate=False,
    )

    template = template_service.create_template(
        payload,
        {"id": "admin-1", "role": "admin"},
    )

    assert template["version"] == 3


class FakeApprovalQuery:
    def __init__(self, operation, rows=None):
        self.operation = operation
        self.rows = rows or []
        self.single = False

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def limit(self, *_args):
        return self

    def maybe_single(self):
        self.single = True
        return self

    def execute(self):
        data = self.rows[0] if self.single and self.rows else self.rows
        return SimpleNamespace(data=data)


class FakeApprovalSupabase:
    def table(self, name):
        if name == "review_tasks":
            return FakeApprovalQuery(
                "review_tasks",
                [{"id": "task-1", "document_id": "document-1", "status": "in_review"}],
            )
        if name == "contractual_deviations":
            return FakeApprovalQuery("deviations", [{"id": "deviation-1"}])
        raise AssertionError(name)


def test_critical_deviation_blocks_approval(monkeypatch):
    monkeypatch.setattr(approval_service, "supabase", FakeApprovalSupabase())

    with pytest.raises(HTTPException) as exc_info:
        approval_service.process_review_decision(
            "task-1",
            "approved",
            "Approve",
            {"id": "legal-1", "role": "legal"},
        )

    assert exc_info.value.status_code == 409


def test_viewer_cannot_make_approval_decision():
    with pytest.raises(HTTPException) as exc_info:
        approval_service.process_review_decision(
            "task-1",
            "approved",
            None,
            {"id": "viewer-1", "role": "viewer"},
        )

    assert exc_info.value.status_code == 403
