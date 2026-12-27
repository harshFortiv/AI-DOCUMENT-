from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.document_approval import (
    approve_document,
    reject_document,
)


class DocumentQuery:
    def __init__(self, document):
        self.document = document

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def maybe_single(self):
        return self

    def execute(self):
        return SimpleNamespace(data=self.document)


class RpcQuery:
    def __init__(self, client):
        self.client = client

    def execute(self):
        if self.client.error:
            raise RuntimeError(self.client.error)
        return SimpleNamespace(data=self.client.updated_document)


class ApprovalClient:
    def __init__(self, document, updated_document=None, error=None):
        self.document = document
        self.updated_document = updated_document
        self.error = error
        self.rpc_params = None

    def table(self, _name):
        return DocumentQuery(self.document)

    def rpc(self, name, params):
        assert name == "review_document_status"
        self.rpc_params = params
        return RpcQuery(self)


def document_record():
    return {
        "id": "document-1",
        "owner_id": "owner",
        "filename": "agreement.pdf",
        "approval_status": "pending_review",
    }


def reviewer():
    return {
        "id": "reviewer-1",
        "role": "legal",
        "full_name": "Legal Reviewer",
        "email": "legal@example.com",
    }


def test_authorized_user_can_approve_document():
    updated = {
        **document_record(),
        "approval_status": "approved",
        "approved_by": "reviewer-1",
        "approved_at": "2026-12-27T00:00:00Z",
        "reviewed_at": "2026-12-27T00:00:00Z",
    }
    client = ApprovalClient(document_record(), updated)

    result = approve_document(client, "document-1", reviewer())

    assert result["document"]["approval_status"] == "approved"
    assert result["document"]["approved_by"] == "reviewer-1"
    assert result["document"]["approved_at"].endswith("Z")
    assert client.rpc_params["p_reviewer_name"] == "Legal Reviewer"


def test_unauthorized_user_cannot_approve_document():
    client = ApprovalClient(document_record())
    with pytest.raises(HTTPException) as exc_info:
        approve_document(
            client,
            "document-1",
            {"id": "viewer-1", "role": "viewer"},
        )

    assert exc_info.value.status_code == 403
    assert client.rpc_params is None


def test_rejection_requires_reason():
    client = ApprovalClient(document_record())
    with pytest.raises(HTTPException) as exc_info:
        reject_document(
            client,
            "document-1",
            "   ",
            reviewer(),
        )

    assert exc_info.value.status_code == 400
    assert client.rpc_params is None


def test_rejection_records_reason_and_reviewer():
    updated = {
        **document_record(),
        "approval_status": "rejected",
        "approved_by": "reviewer-1",
        "rejection_reason": "Missing signature",
        "reviewed_at": "2026-12-27T00:00:00Z",
    }
    client = ApprovalClient(document_record(), updated)

    result = reject_document(
        client,
        "document-1",
        "Missing signature",
        reviewer(),
    )

    assert result["document"]["approval_status"] == "rejected"
    assert result["document"]["rejection_reason"] == "Missing signature"
    assert client.rpc_params["p_rejection_reason"] == "Missing signature"


def test_duplicate_approval_returns_conflict():
    client = ApprovalClient(
        document_record(),
        error="Document already has this approval status",
    )
    with pytest.raises(HTTPException) as exc_info:
        approve_document(client, "document-1", reviewer())

    assert exc_info.value.status_code == 409


def test_document_approval_migration_is_forward_only():
    migration = (
        Path(__file__).resolve().parents[2]
        / "supabase"
        / "migrations"
        / "008_document_approval.sql"
    ).read_text(encoding="utf-8").lower()

    for column in (
        "approval_status",
        "approved_by",
        "approved_at",
        "rejection_reason",
        "reviewed_at",
    ):
        assert f"add column if not exists {column}" in migration

    assert "create or replace function public.review_document_status" in migration
    assert "insert into public.approval_history" in migration
    assert "v_document.approval_status" in migration
    assert "previous_status" in migration
    assert "document_id uuid references public.documents(id)" in migration
    assert "revoke execute on function public.review_document_status" in migration
    assert "grant execute on function public.review_document_status" in migration
    assert "drop table" not in migration
