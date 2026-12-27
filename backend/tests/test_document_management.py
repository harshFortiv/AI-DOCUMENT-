from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pypdf import PdfWriter

from app.services.document_management import (
    delete_document,
    download_document,
    preview_document,
)


class Query:
    def __init__(self, client, table):
        self.client = client
        self.table = table

    def select(self, *_args):
        return self

    def eq(self, column, value):
        self.client.filters.append((self.table, column, value))
        return self

    def maybe_single(self):
        return self

    def delete(self):
        self.client.deleted.append(self.table)
        return self

    def execute(self):
        if self.client.document is None:
            return SimpleNamespace(data=None)
        return SimpleNamespace(data=self.client.document)


class Storage:
    def __init__(self, content=b"file", missing=False):
        self.content = content
        self.missing = missing
        self.removed = []

    def from_(self, _bucket):
        return self

    def download(self, _path):
        if self.missing:
            exc = RuntimeError("object does not exist")
            exc.status = 404
            raise exc
        return self.content

    def create_signed_url(self, _path, _expires):
        return {"signedURL": "https://preview.example/document"}

    def remove(self, paths):
        self.removed.extend(paths)


class Client:
    def __init__(self, document, content=b"file", missing=False):
        self.document = document
        self.storage = Storage(content, missing)
        self.filters = []
        self.deleted = []

    def table(self, name):
        return Query(self, name)


def document(filename="document.txt", owner="owner"):
    return {
        "id": "document-1",
        "owner_id": owner,
        "filename": filename,
        "storage_path": "owner/document-1/document.txt",
        "mime_type": "text/plain",
    }


def pdf_bytes():
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def docx_bytes():
    value = Document()
    value.add_heading("Property Agreement", level=1)
    value.add_paragraph("Buyer Name: Alice")
    value.add_table(rows=1, cols=2)
    value.tables[0].cell(0, 0).text = "Field"
    value.tables[0].cell(0, 1).text = "Value"
    output = BytesIO()
    value.save(output)
    return output.getvalue()


def xlsx_bytes():
    workbook = Workbook()
    workbook.active.title = "Property"
    workbook.active.append(["Field", "Value"])
    workbook.active.append(["Buyer", "Alice"])
    workbook.create_sheet("Dates").append(["Date", "2025-01-01"])
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def pptx_bytes():
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    box = slide.shapes.add_textbox(0, 0, 100, 100)
    box.text_frame.text = "Lease Agreement"
    output = BytesIO()
    presentation.save(output)
    return output.getvalue()


def test_preview_pdf_returns_signed_inline_url():
    client = Client(document("agreement.pdf"), pdf_bytes())
    result = preview_document(
        client,
        "document-1",
        {"id": "owner", "role": "viewer"},
    )

    assert result["kind"] == "pdf"
    assert result["page_count"] == 1
    assert result["url"] == "https://preview.example/document"


@pytest.mark.parametrize(
    ("filename", "content", "kind"),
    [
        ("agreement.docx", docx_bytes(), "docx"),
        ("workbook.xlsx", xlsx_bytes(), "xlsx"),
        ("slides.pptx", pptx_bytes(), "pptx"),
        ("agreement.txt", b"LEASE AGREEMENT\nBuyer: Alice", "txt"),
    ],
    ids=["docx", "xlsx", "pptx", "txt"],
)
def test_preview_supported_formats(filename, content, kind):
    client = Client(document(filename), content)
    result = preview_document(
        client,
        "document-1",
        {"id": "owner", "role": "viewer"},
    )

    assert result["kind"] == kind


def test_preview_unsupported_format_returns_clear_message():
    client = Client(document("legacy.csv"), b"a,b\n1,2")
    result = preview_document(
        client,
        "document-1",
        {"id": "owner", "role": "viewer"},
    )

    assert result["kind"] == "unsupported"
    assert "Download" in result["message"]


def test_download_returns_original_content_and_filename():
    client = Client(document("agreement.txt"), b"LEASE AGREEMENT")
    result = download_document(
        client,
        "document-1",
        {"id": "owner", "role": "viewer"},
    )

    assert result.content == b"LEASE AGREEMENT"
    assert result.filename == "agreement.txt"


def test_delete_removes_document_embeddings_and_storage():
    client = Client(document("agreement.txt"))
    result = delete_document(
        client,
        "document-1",
        {"id": "owner", "role": "viewer"},
    )

    assert result["deleted"] is True
    assert ("document_chunks", "document_id", "document-1") in client.filters
    assert ("document_embeddings", "document_id", "document-1") in client.filters
    assert ("documents", "id", "document-1") in client.filters
    assert client.storage.removed == ["owner/document-1/document.txt"]


def test_missing_document_returns_404():
    client = Client(None)
    with pytest.raises(HTTPException) as exc_info:
        preview_document(
            client,
            "missing",
            {"id": "owner", "role": "viewer"},
        )

    assert exc_info.value.status_code == 404


def test_missing_storage_file_returns_404():
    client = Client(document(), missing=True)
    with pytest.raises(HTTPException) as exc_info:
        download_document(
            client,
            "document-1",
            {"id": "owner", "role": "viewer"},
        )

    assert exc_info.value.status_code == 404


def test_viewer_cannot_preview_another_users_document():
    client = Client(document(owner="other"))
    with pytest.raises(HTTPException) as exc_info:
        preview_document(
            client,
            "document-1",
            {"id": "owner", "role": "viewer"},
        )

    assert exc_info.value.status_code == 403


def test_viewer_cannot_delete_another_users_document():
    client = Client(document(owner="other"))
    with pytest.raises(HTTPException) as exc_info:
        delete_document(
            client,
            "document-1",
            {"id": "owner", "role": "viewer"},
        )

    assert exc_info.value.status_code == 403
