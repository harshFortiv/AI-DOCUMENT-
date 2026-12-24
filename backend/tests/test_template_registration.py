from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.templates import template_service
from app.services.validation.deviation_detector import detect_deviations
from app.services.validation import template_loader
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

MODIFIED_LEASE = ORIGINAL_LEASE.replace(
    "INR 25,000",
    "INR 30,000",
).replace(
    "INR 50,000",
    "INR 75,000",
).replace(
    "Deposit Refund: 30 days",
    "Deposit Refund: 60 days",
).replace(
    "Inspection Notice: 24 hours",
    "Inspection Notice: 12 hours",
).replace(
    "Termination Notice: 30 days",
    "Termination Notice: 60 days",
).replace(
    "Subletting: prior written consent required",
    "Subletting: prior consent not required",
)


class FakeQuery:
    def __init__(self, state):
        self.state = state
        self.operation = None
        self.single = False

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
        self.single = True
        return self

    def insert(self, row):
        self.operation = "insert"
        self.state["inserted"] = row
        return self

    def update(self, row):
        self.operation = "update"
        self.state["updated"] = row
        return self

    def execute(self):
        if self.operation == "select":
            data = self.state.get("select", [])
            if self.single and data:
                data = data[0]
            return SimpleNamespace(data=data)
        if self.operation == "insert":
            return SimpleNamespace(data=[{
                "id": "template-1",
                **self.state["inserted"],
            }])
        return SimpleNamespace(data=[{
            "id": "template-1",
            "category": "lease_agreement",
            **self.state.get("updated", {}),
        }])


class FakeStorage:
    def from_(self, _bucket):
        return self

    def upload(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)

    def remove(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)


class FakeSupabase:
    def __init__(self):
        self.state = {"select": []}
        self.storage = FakeStorage()

    def table(self, _name):
        return FakeQuery(self.state)


def test_registration_uses_phase2_extraction(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(template_service, "supabase", fake)
    monkeypatch.setattr(template_service, "log_event", lambda *_args: None)

    template = template_service.register_template_baseline(
        "Residential Lease Agreement",
        "lease_agreement",
        "original-lease.txt",
        ORIGINAL_LEASE.encode("utf-8"),
        {"id": "admin-1", "role": "admin"},
    )

    assert template["lifecycle_status"] == "DRAFT"
    assert template["source_filename"] == "original-lease.txt"
    assert template["extracted_fields"]["tenant_name"]["value"] == "Alice"
    assert template["extracted_fields"]["monthly_rent"]["value"] == "INR 25,000"
    assert template["extracted_clauses"]
    assert any(
        clause["expected_text"] == "Monthly Rent: INR 25,000"
        for clause in template["extracted_clauses"]
    )


def test_registered_template_detects_modified_synthetic_lease(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(template_service, "supabase", fake)
    monkeypatch.setattr(template_service, "log_event", lambda *_args: None)
    template = template_service.register_template_baseline(
        "Residential Lease Agreement",
        "lease_agreement",
        "original-lease.txt",
        ORIGINAL_LEASE.encode("utf-8"),
        {"id": "admin-1", "role": "admin"},
    )
    validation_template = ValidationTemplate(
        category="lease_agreement",
        name=template["name"],
        version=template["version"],
        rules=template["rules"],
    )

    deviations = detect_deviations(
        MODIFIED_LEASE,
        (),
        validation_template,
    )

    assert len(deviations) == 6
    assert {
        deviation["field_or_clause_name"]
        for deviation in deviations
    } == {
        "monthly_rent",
        "security_deposit",
        "deposit_refund",
        "inspection_notice",
        "termination_notice",
        "subletting",
    }


def test_template_lifecycle_requires_approval_before_activation(monkeypatch):
    fake = FakeSupabase()
    fake.state["select"] = [{
        "lifecycle_status": "DRAFT",
        "category": "lease_agreement",
    }]
    monkeypatch.setattr(template_service, "supabase", fake)
    monkeypatch.setattr(template_service, "log_event", lambda *_args: None)

    with pytest.raises(HTTPException) as exc_info:
        template_service.activate_template(
            "template-1",
            {"id": "admin-1", "role": "admin"},
        )

    assert exc_info.value.status_code == 409


def test_template_approval_records_approver(monkeypatch):
    fake = FakeSupabase()
    fake.state["select"] = [{
        "lifecycle_status": "PENDING_APPROVAL",
        "category": "lease_agreement",
    }]
    monkeypatch.setattr(template_service, "supabase", fake)
    monkeypatch.setattr(template_service, "log_event", lambda *_args: None)

    template = template_service.approve_template(
        "template-1",
        {"id": "legal-1", "role": "legal"},
    )

    assert template["lifecycle_status"] == "APPROVED"
    assert template["approved_by"] == "legal-1"


def test_viewer_cannot_register_template(monkeypatch):
    monkeypatch.setattr(template_service, "supabase", FakeSupabase())

    with pytest.raises(HTTPException) as exc_info:
        template_service.register_template_baseline(
            "Residential Lease Agreement",
            "lease_agreement",
            "original-lease.txt",
            ORIGINAL_LEASE.encode("utf-8"),
            {"id": "viewer-1", "role": "viewer"},
        )

    assert exc_info.value.status_code == 403


def test_missing_approved_template_has_clear_error(monkeypatch):
    monkeypatch.setattr(template_loader, "supabase", FakeSupabase())

    with pytest.raises(template_loader.TemplateUnavailableError) as exc_info:
        template_loader.load_active_template("lease_agreement")

    assert "No approved active template" in str(exc_info.value)
