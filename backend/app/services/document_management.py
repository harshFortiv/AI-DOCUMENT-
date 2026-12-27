from dataclasses import dataclass
from mimetypes import guess_type
from pathlib import Path
from urllib.parse import quote

from fastapi import HTTPException

from app.core.config import settings
from app.services.document_preview import build_preview
from app.services.extraction.errors import CorruptedDocumentError


RELATED_TABLES = (
    ("document_fields", "document_id"),
    ("validation_findings", "document_id"),
    ("review_tasks", "document_id"),
    ("validation_results", "document_id"),
    ("contractual_deviations", "document_id"),
    ("document_chunks", "document_id"),
    ("document_embeddings", "document_id"),
    ("embeddings", "document_id"),
)


@dataclass(frozen=True)
class DocumentDownload:
    content: bytes
    filename: str
    mime_type: str


def _is_missing(exc: Exception) -> bool:
    status = getattr(exc, "status", None)
    status_code = getattr(exc, "status_code", None)
    code = str(getattr(exc, "code", "")).lower()
    message = str(exc).lower()
    return (
        status == 404
        or status_code == 404
        or code in {"404", "pgrst116"}
        or "not found" in message
        or "object does not exist" in message
    )


def _is_missing_table(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    return code in {"PGRST205", "42P01"}


def _can_access(document: dict, user: dict) -> bool:
    return (
        user["role"] != "viewer"
        or document.get("owner_id") == user["id"]
    )


def _fetch_document(client, document_id: str) -> dict:
    try:
        document = (
            client.table("documents")
            .select("*")
            .eq("id", document_id)
            .maybe_single()
            .execute()
            .data
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to load document metadata.",
        ) from exc
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


def _authorized_document(client, document_id: str, user: dict) -> dict:
    document = _fetch_document(client, document_id)
    if not _can_access(document, user):
        raise HTTPException(status_code=403, detail="Not allowed")
    return document


def _download_storage(client, storage_path: str) -> bytes:
    try:
        return client.storage.from_(settings.storage_bucket).download(
            storage_path
        )
    except Exception as exc:
        if _is_missing(exc):
            raise HTTPException(
                status_code=404,
                detail="Stored document file not found",
            ) from exc
        raise HTTPException(
            status_code=502,
            detail="Unable to read the stored document.",
        ) from exc


def get_document_for_user(client, document_id: str, user: dict) -> dict:
    return _authorized_document(client, document_id, user)


def preview_document(client, document_id: str, user: dict) -> dict:
    document = _authorized_document(client, document_id, user)
    content = _download_storage(client, document["storage_path"])
    filename = document["filename"]
    try:
        preview = build_preview(filename, content)
    except CorruptedDocumentError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if preview["kind"] == "pdf":
        try:
            signed = client.storage.from_(settings.storage_bucket).create_signed_url(
                document["storage_path"],
                300,
            )
            url = signed.get("signedURL") or signed.get("signed_url")
            if not url:
                raise RuntimeError("Signed URL response did not include a URL.")
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail="Unable to create a secure document preview URL.",
            ) from exc
        preview["url"] = url
    return preview


def download_document(client, document_id: str, user: dict) -> DocumentDownload:
    document = _authorized_document(client, document_id, user)
    content = _download_storage(client, document["storage_path"])
    mime_type = guess_type(document["filename"])[0]
    return DocumentDownload(
        content=content,
        filename=Path(document["filename"]).name,
        mime_type=mime_type or document.get("mime_type")
        or "application/octet-stream",
    )


def delete_document(client, document_id: str, user: dict) -> dict:
    document = _authorized_document(client, document_id, user)

    for table_name, column_name in RELATED_TABLES:
        try:
            (
                client.table(table_name)
                .delete()
                .eq(column_name, document_id)
                .execute()
            )
        except Exception as exc:
            if _is_missing_table(exc):
                continue
            raise HTTPException(
                status_code=503,
                detail="Unable to remove document processing data.",
            ) from exc

    try:
        (
            client.table("documents")
            .delete()
            .eq("id", document_id)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to delete document metadata.",
        ) from exc

    try:
        client.storage.from_(settings.storage_bucket).remove([
            document["storage_path"]
        ])
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Unable to delete stored document file.",
        ) from exc

    return {
        "id": document_id,
        "filename": document["filename"],
        "deleted": True,
    }


def content_disposition(filename: str, disposition: str) -> str:
    safe_filename = Path(filename).name
    ascii_filename = safe_filename.encode("ascii", "ignore").decode("ascii")
    encoded_filename = quote(safe_filename)
    return (
        f'{disposition}; filename="{ascii_filename}"; '
        f"filename*=UTF-8''{encoded_filename}"
    )
