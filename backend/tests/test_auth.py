import asyncio
import io
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi import UploadFile

from app.core import auth as auth_module
from app.api import documents as documents_module


class FakeAuthError(Exception):
    def __init__(self, status):
        super().__init__("authentication failed")
        self.status = status


class FakeProfileQuery:
    def __init__(self, data=None):
        self.data = data

    def select(self, *_args):
        return self

    def eq(self, *_args):
        return self

    def maybe_single(self):
        return self

    def execute(self):
        return SimpleNamespace(data=self.data)


class FakeProfileUpsert:
    def __init__(self, rows):
        self.rows = rows

    def upsert(self, row, **_kwargs):
        self.rows.append(row)
        return self

    def execute(self):
        return SimpleNamespace(data=self.rows)


class FakeWriteQuery:
    def __init__(self, rows=None):
        self.rows = rows if rows is not None else []
        self.selecting = False

    def select(self, *_args):
        self.selecting = True
        return self

    def limit(self, *_args):
        return self

    def insert(self, row):
        self.row = row
        self.rows.append(row)
        return self

    def execute(self):
        if self.selecting:
            return SimpleNamespace(data=[])
        return SimpleNamespace(data=[self.row])

    def update(self, row):
        self.row = row
        return self

    def eq(self, *_args):
        return self


class FakeTableClient:
    def __init__(self, rows=None):
        self.rows = rows if rows is not None else []

    def table(self, name):
        if name == "profiles":
            return FakeProfileQuery({"role": "viewer", "full_name": "Test User"})
        return FakeWriteQuery(self.rows)


class FakeStorage:
    def from_(self, _bucket):
        return self

    def upload(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)

    def remove(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)


class FakeSupabase(FakeTableClient):
    def __init__(self, auth, rows=None):
        super().__init__(rows)
        self.auth = auth
        self.storage = FakeStorage()


def credentials(token):
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def test_missing_token_returns_401():
    with pytest.raises(HTTPException) as exc_info:
        auth_module.current_user(None)

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Missing access token"


@pytest.mark.parametrize("token", ["invalid-token", "expired-token"])
def test_invalid_or_expired_token_returns_401(monkeypatch, token):
    class RejectingAuth:
        def get_user(self, _token):
            raise FakeAuthError(401)

    monkeypatch.setattr(auth_module, "supabase", FakeSupabase(RejectingAuth()))

    with pytest.raises(HTTPException) as exc_info:
        auth_module.current_user(credentials(token))

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Invalid or expired access token"


def test_valid_token_returns_verified_user(monkeypatch):
    class ValidAuth:
        def get_user(self, token):
            assert token == "valid-token"
            return SimpleNamespace(
                user=SimpleNamespace(id="user-123", email="user@example.com")
            )

    monkeypatch.setattr(auth_module, "supabase", FakeSupabase(ValidAuth()))

    user = auth_module.current_user(credentials("valid-token"))

    assert user["id"] == "user-123"
    assert user["email"] == "user@example.com"
    assert user["role"] == "viewer"


def test_missing_profile_is_upserted_with_verified_uuid(monkeypatch):
    rows = []

    class MissingProfileClient:
        def table(self, name):
            assert name == "profiles"
            return FakeProfileQuery(None)

    class ValidAuth:
        def get_user(self, _token):
            return SimpleNamespace(
                user=SimpleNamespace(
                    id="user-123",
                    email="user@example.com",
                    user_metadata={"full_name": "Test User"},
                )
            )

    missing_client = MissingProfileClient()
    missing_client.auth = ValidAuth()
    original_table = missing_client.table

    def table(name):
        query = original_table(name)
        query.upsert = FakeProfileUpsert(rows).upsert
        return query

    missing_client.table = table
    monkeypatch.setattr(auth_module, "supabase", missing_client)

    user = auth_module.current_user(credentials("valid-token"))

    assert user["id"] == "user-123"
    assert user["full_name"] == "Test User"
    assert rows == [{"id": "user-123", "full_name": "Test User"}]


def test_authenticated_document_upload_uses_verified_user(monkeypatch):
    class ValidAuth:
        def get_user(self, _token):
            return SimpleNamespace(
                user=SimpleNamespace(id="user-123", email="user@example.com")
            )

    fake_supabase = FakeSupabase(ValidAuth())
    monkeypatch.setattr(auth_module, "supabase", fake_supabase)
    monkeypatch.setattr(documents_module, "supabase", fake_supabase)
    processing_result = SimpleNamespace(
        document_type="lease_agreement",
        classification_confidence=0.9,
        classification_method="keyword_rules",
        extraction_method="text",
        extracted_text="LEASE AGREEMENT",
        fields={},
        findings=[],
        processing_progress=100,
        validation_report={
            "overall_status": "PASSED",
            "review_required": False,
            "template_id": None,
            "template_version": 1,
            "findings": [],
            "passed_checks": [],
            "failed_checks": [],
            "missing_fields": [],
            "clause_deviations": [],
        },
        to_dict=lambda: {
            "document_type": "lease_agreement",
            "classification_confidence": 0.9,
            "classification_method": "keyword_rules",
            "extraction_method": "text",
            "extracted_text": "LEASE AGREEMENT",
            "fields": {},
            "findings": [],
            "processing_progress": 100,
        },
    )
    monkeypatch.setattr(
        documents_module,
        "process_document",
        lambda *_args, **_kwargs: processing_result,
    )
    monkeypatch.setattr(documents_module, "log_event", lambda *_args: None)

    user = auth_module.current_user(credentials("valid-token"))
    upload = UploadFile(
        filename="lease.txt",
        file=io.BytesIO(b"LEASE AGREEMENT"),
    )
    result = asyncio.run(
        documents_module.upload_document(
            file=upload,
            property_ref="UNIT-1",
            user=user,
        )
    )

    assert result["document_type"] == "lease_agreement"
    assert result["status"] == "processed"


def test_real_pipeline_upload_uses_authenticated_owner(monkeypatch):
    rows = []
    fake_supabase = FakeSupabase(None, rows)
    monkeypatch.setattr(documents_module, "supabase", fake_supabase)
    monkeypatch.setattr(documents_module, "log_event", lambda *_args: None)
    monkeypatch.setattr(
        documents_module,
        "load_active_template",
        lambda category: __import__(
            "app.services.validation",
            fromlist=["load_default_template"],
        ).load_default_template(category),
    )

    upload = UploadFile(
        filename="lease.txt",
        file=io.BytesIO(
            b"LEASE AGREEMENT\n"
            b"Tenant Name: Alice\n"
            b"Landlord Name: Bob\n"
            b"Property Address: 10 Main Road\n"
            b"Lease Start Date: 01/01/2025\n"
            b"Lease End Date: 31/12/2025\n"
            b"Monthly Rent: 50000"
        ),
    )
    result = asyncio.run(
        documents_module.upload_document(
            file=upload,
            property_ref="UNIT-1",
            user={"id": "authenticated-user", "role": "viewer"},
        )
    )

    processing_row = next(
        row for row in rows
        if row.get("status") == "processing"
    )
    assert processing_row["owner_id"] == "authenticated-user"
    assert processing_row["approval_status"] == "pending_review"
    assert result["document_type"] == "lease_agreement"
    assert result["classification_method"] == "keyword_rules"
    assert result["validation"]["overall_status"] == "FAILED"
    assert result["status"] == "needs_review"


def test_viewer_cannot_access_another_users_document(monkeypatch):
    class DocumentQuery:
        def select(self, *_args):
            return self

        def eq(self, *_args):
            return self

        def single(self):
            return self

        def maybe_single(self):
            return self

        def execute(self):
            return SimpleNamespace(
                data={"id": "document-1", "owner_id": "other-user"}
            )

    class DocumentClient:
        def table(self, _name):
            return DocumentQuery()

    monkeypatch.setattr(documents_module, "supabase", DocumentClient())

    with pytest.raises(HTTPException) as exc_info:
        documents_module.get_document(
            "document-1",
            user={"id": "authenticated-user", "role": "viewer"},
        )

    assert exc_info.value.status_code == 403
