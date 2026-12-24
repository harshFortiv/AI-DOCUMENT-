import asyncio
import io
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, UploadFile

from app.api import documents as documents_module


class Query:
    def __init__(self, fail_insert=False):
        self.fail_insert = fail_insert

    def insert(self, _row):
        if self.fail_insert:
            raise RuntimeError("database insert failed")
        return self

    def update(self, _row):
        return self

    def eq(self, *_args):
        return self

    def execute(self):
        return SimpleNamespace(data=[{"id": "document-1"}])


class Storage:
    def __init__(self, fail_upload=False):
        self.fail_upload = fail_upload

    def from_(self, _bucket):
        return self

    def upload(self, *_args, **_kwargs):
        if self.fail_upload:
            raise RuntimeError("storage unavailable")
        return SimpleNamespace(data=None)

    def remove(self, *_args, **_kwargs):
        return SimpleNamespace(data=None)


class Supabase:
    def __init__(self, fail_upload=False, fail_insert=False):
        self.storage = Storage(fail_upload)
        self.fail_insert = fail_insert

    def table(self, _name):
        return Query(self.fail_insert)


def upload(filename="lease.txt", content=b"LEASE AGREEMENT"):
    return UploadFile(
        filename=filename,
        file=io.BytesIO(content),
    )


def run_upload(file, user=None):
    return asyncio.run(
        documents_module.upload_document(
            file=file,
            property_ref="UNIT-1",
            user=user or {"id": "user-123", "role": "viewer"},
            request=None,
        )
    )


def test_invalid_file_returns_400():
    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload(filename="lease.exe"))

    assert exc_info.value.status_code == 400


def test_empty_file_returns_400():
    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload(content=b""))

    assert exc_info.value.status_code == 400


def test_oversized_file_returns_413(monkeypatch):
    monkeypatch.setattr(documents_module.settings, "max_upload_mb", 0)

    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload())

    assert exc_info.value.status_code == 413


def test_storage_failure_returns_502(monkeypatch):
    monkeypatch.setattr(
        documents_module,
        "supabase",
        Supabase(fail_upload=True),
    )

    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload())

    assert exc_info.value.status_code == 502


def test_database_insert_failure_returns_503(monkeypatch):
    monkeypatch.setattr(
        documents_module,
        "supabase",
        Supabase(fail_insert=True),
    )

    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload())

    assert exc_info.value.status_code == 503


def test_processing_failure_returns_500(monkeypatch):
    monkeypatch.setattr(documents_module, "supabase", Supabase())
    monkeypatch.setattr(documents_module, "log_event", lambda *_args: None)
    monkeypatch.setattr(documents_module, "_column_exists", lambda *_args: False)
    monkeypatch.setattr(
        documents_module,
        "process_document",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            RuntimeError("processing failed")
        ),
    )

    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload())

    assert exc_info.value.status_code == 500, repr(exc_info.value.__cause__)


def test_response_serialization_failure_returns_500(monkeypatch):
    class BrokenResult:
        document_type = "lease_agreement"
        classification_confidence = 0.9
        classification_method = "keyword_rules"
        extraction_method = "text"
        extracted_text = "LEASE AGREEMENT"
        fields = {}
        findings = []
        processing_progress = 100
        validation_report = {
            "overall_status": "PASSED",
            "review_required": False,
            "template_id": None,
            "template_version": 1,
        }

        def to_dict(self):
            raise RuntimeError("serialization failed")

    monkeypatch.setattr(documents_module, "supabase", Supabase())
    monkeypatch.setattr(documents_module, "log_event", lambda *_args: None)
    monkeypatch.setattr(documents_module, "_column_exists", lambda *_args: False)
    monkeypatch.setattr(
        documents_module,
        "process_document",
        lambda *_args, **_kwargs: BrokenResult(),
    )

    with pytest.raises(HTTPException) as exc_info:
        run_upload(upload())

    assert exc_info.value.status_code == 500, repr(exc_info.value.__cause__)
