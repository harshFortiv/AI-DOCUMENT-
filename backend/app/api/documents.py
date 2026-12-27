import uuid
import json
import logging
from functools import lru_cache
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    UploadFile,
    File,
    Form,
    HTTPException,
    Request,
)
from fastapi.responses import StreamingResponse

from app.core.auth import current_user
from app.core.auth import require_roles
from app.core.config import settings
from app.core.supabase import supabase
from app.services.audit import log_event
from app.services.document_management import (
    content_disposition,
    delete_document,
    download_document,
    get_document_for_user,
    preview_document,
)
from app.services.document_approval import (
    approve_document,
    reject_document,
)
from app.services.extraction.errors import (
    CorruptedDocumentError,
    EmptyDocumentError,
    OCRUnavailableError,
    UnsupportedFormatError,
)
from app.services.processing import process_document
from app.services.validation import (
    TemplateUnavailableError,
    load_active_template,
)
from app.schemas.document import DocumentRejection


router = APIRouter(prefix="/documents", tags=["documents"])
ALLOWED = {".pdf", ".docx", ".txt", ".csv", ".xlsx", ".pptx"}
logger = logging.getLogger("propertydoc.upload")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False


def _correlation_id(request: Request | None) -> str:
    if request is not None:
        supplied = request.headers.get("X-Request-ID")
        if supplied:
            return supplied[:128]
    return uuid.uuid4().hex


def _log_failure(
    operation: str,
    correlation_id: str,
    exc: Exception,
) -> None:
    logger.error(
        json.dumps({
            "event": "document_upload_operation_failed",
            "operation": operation,
            "exception_type": type(exc).__name__,
            "correlation_id": correlation_id,
            "safe_message": "Document upload operation failed.",
        }),
    )


def _missing_column(exc: Exception) -> bool:
    return getattr(exc, "code", None) in {"42703", "PGRST204"}


@lru_cache(maxsize=128)
def _column_exists(table_name: str, column_name: str) -> bool:
    try:
        (
            supabase.table(table_name)
            .select(column_name)
            .limit(1)
            .execute()
        )
        return True
    except Exception as exc:
        if _missing_column(exc):
            return False
        raise


@lru_cache(maxsize=64)
def _table_exists(table_name: str) -> bool:
    try:
        (
            supabase.table(table_name)
            .select("*")
            .limit(1)
            .execute()
        )
        return True
    except Exception as exc:
        if getattr(exc, "code", None) in {"PGRST205", "42P01"}:
            return False
        raise


def _remove_storage(
    storage_path: str,
    correlation_id: str,
) -> None:
    try:
        supabase.storage.from_(settings.storage_bucket).remove([storage_path])
    except Exception as exc:
        _log_failure("storage_cleanup", correlation_id, exc)
        raise HTTPException(
            status_code=502,
            detail="Unable to clean up uploaded document storage.",
        ) from exc


def _mark_failed(
    document_id: str,
    message: str,
    correlation_id: str,
) -> None:
    update = {"status": "needs_review"}
    if _column_exists("documents", "processing_error"):
        update["processing_error"] = message
    if _column_exists("documents", "processing_progress"):
        update["processing_progress"] = 100

    try:
        (
            supabase.table("documents")
            .update(update)
            .eq("id", document_id)
            .execute()
        )
    except Exception as exc:
        _log_failure("mark_document_failed", correlation_id, exc)
        raise HTTPException(
            status_code=503,
            detail="Unable to persist document processing failure.",
        ) from exc


@router.post("")
async def upload_document(
    file: UploadFile = File(...),
    property_ref: str | None = Form(None),
    user=Depends(current_user),
    request: Request = None,
):
    correlation_id = _correlation_id(request)
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED:
        raise HTTPException(
            status_code=400,
            detail="Supported formats: PDF, DOCX, TXT, CSV, XLSX, PPTX",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded document is empty.")
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds upload limit")

    document_id = str(uuid.uuid4())
    storage_path = f"{user['id']}/{document_id}/{Path(file.filename).name}"

    try:
        supabase.storage.from_(settings.storage_bucket).upload(
            storage_path,
            content,
            {
                "content-type": file.content_type or "application/octet-stream",
                "upsert": "false",
            },
        )
    except Exception as exc:
        _log_failure("storage_upload", correlation_id, exc)
        raise HTTPException(
            status_code=502,
            detail="Unable to store the uploaded document.",
        ) from exc

    processing_row = {
        "id": document_id,
        "owner_id": user["id"],
        "filename": file.filename,
        "storage_path": storage_path,
        "mime_type": file.content_type,
        "size_bytes": len(content),
        "property_ref": property_ref,
        "document_type": "other",
        "classification_confidence": 0,
        "status": "processing",
        "approval_status": "pending_review",
    }

    try:
        supabase.table("documents").insert(processing_row).execute()
    except Exception as exc:
        _log_failure("document_insert", correlation_id, exc)
        _remove_storage(storage_path, correlation_id)
        raise HTTPException(
            status_code=503,
            detail="Unable to create the document record.",
        ) from exc

    try:
        result = process_document(
            file.filename or "",
            content,
            template_loader=load_active_template,
        )
    except (UnsupportedFormatError, EmptyDocumentError, CorruptedDocumentError) as exc:
        _log_failure("document_processing_validation", correlation_id, exc)
        _mark_failed(document_id, str(exc), correlation_id)
        _remove_storage(storage_path, correlation_id)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OCRUnavailableError as exc:
        _log_failure("document_processing_ocr", correlation_id, exc)
        _mark_failed(document_id, str(exc), correlation_id)
        _remove_storage(storage_path, correlation_id)
        raise HTTPException(
            status_code=503,
            detail="OCR is unavailable for this scanned document.",
        ) from exc
    except TemplateUnavailableError as exc:
        _log_failure("template_unavailable", correlation_id, exc)
        _mark_failed(document_id, str(exc), correlation_id)
        _remove_storage(storage_path, correlation_id)
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        _log_failure("document_processing", correlation_id, exc)
        _mark_failed(document_id, "Document processing failed.", correlation_id)
        _remove_storage(storage_path, correlation_id)
        raise HTTPException(
            status_code=500,
            detail="Document processing failed.",
        ) from exc

    validation = result.validation_report
    status = (
        "needs_review"
        if validation["review_required"] or getattr(result, "deviations", [])
        else "processed"
    )

    try:
        for field_name, field in result.fields.items():
            field_row = {
                "document_id": document_id,
                "field_key": field_name,
                "field_value": field.get("value"),
                "confidence": field.get("confidence", 0),
            }
            if _column_exists("document_fields", "source_page"):
                field_row["source_page"] = field.get("source_page")
            if _column_exists("document_fields", "verification_status"):
                field_row["verification_status"] = field.get(
                    "verification_status",
                    "unverified",
                )
            supabase.table("document_fields").insert(field_row).execute()

        for finding in result.findings:
            finding_row = {
                "document_id": document_id,
                "severity": finding["severity"],
                "code": finding["code"],
                "message": finding["message"],
                "field_key": finding.get("field_key"),
            }
            optional_finding_columns = {
                "expected_requirement": finding.get("expected_requirement"),
                "actual_value": finding.get("actual_value"),
                "validation_status": finding["validation_status"],
                "source_page": finding.get("source_page"),
                "explanation": finding.get("explanation"),
                "template_id": validation.get("template_id"),
                "template_version": validation["template_version"],
                "clause_name": finding.get("clause_name"),
                "expected_clause": finding.get("expected_clause"),
                "actual_clause": finding.get("actual_clause"),
            }
            for column_name, value in optional_finding_columns.items():
                if _column_exists("validation_findings", column_name):
                    finding_row[column_name] = value
            supabase.table("validation_findings").insert(finding_row).execute()

        if _table_exists("validation_results"):
            supabase.table("validation_results").insert({
                "document_id": document_id,
                "template_id": validation.get("template_id"),
                "template_version": validation["template_version"],
                "overall_status": validation["overall_status"],
                "completeness_score": validation.get("completeness_score", 0),
                "summary": validation,
            }).execute()

        if _table_exists("contractual_deviations"):
            for deviation in getattr(result, "deviations", []):
                supabase.table("contractual_deviations").insert({
                    "document_id": document_id,
                    "field_or_clause_name": deviation["field_or_clause_name"],
                    "original_clause": deviation.get("original_clause"),
                    "actual_clause": deviation.get("actual_clause"),
                    "difference_description": deviation["difference_description"],
                    "deviation_category": deviation["deviation_category"],
                    "severity": deviation["severity"],
                    "confidence_score": deviation["confidence_score"],
                    "source_page": deviation.get("source_page"),
                    "recommended_review_action": deviation[
                        "recommended_review_action"
                    ],
                    "review_status": "PENDING",
                }).execute()

        if status == "needs_review":
            supabase.table("review_tasks").insert({
                "document_id": document_id,
                "assigned_role": "legal",
                "status": "pending",
                "reason": "Validation findings or low-confidence extraction",
            }).execute()

        document_update = {
            "document_type": result.document_type,
            "classification_confidence": result.classification_confidence,
            "extracted_text": result.extracted_text,
            "status": status,
        }
        optional_document_columns = {
            "classification_method": result.classification_method,
            "processing_progress": result.processing_progress,
            "processing_error": None,
            "validation_status": validation["overall_status"],
            "validation_summary": validation,
            "template_id": validation.get("template_id"),
            "template_version": validation["template_version"],
        }
        for column_name, value in optional_document_columns.items():
            if _column_exists("documents", column_name):
                document_update[column_name] = value

        (
            supabase.table("documents")
            .update(document_update)
            .eq("id", document_id)
            .execute()
        )
        log_event(
            user["id"],
            "document_uploaded_and_processed",
            "document",
            document_id,
            {
                "filename": file.filename,
                "document_type": result.document_type,
                "status": status,
            },
        )
    except Exception as exc:
        _log_failure("document_result_persistence", correlation_id, exc)
        _mark_failed(
            document_id,
            "Unable to save processing results.",
            correlation_id,
        )
        _remove_storage(storage_path, correlation_id)
        raise HTTPException(
            status_code=503,
            detail="Unable to save document processing results.",
        ) from exc

    try:
        response = result.to_dict()
    except Exception as exc:
        _log_failure("document_response_serialization", correlation_id, exc)
        raise HTTPException(
            status_code=500,
            detail="Unable to serialize document processing response.",
        ) from exc
    response.update({
        "id": document_id,
        "filename": file.filename,
        "status": status,
        "processing_error": None,
    })
    return response


@router.get("")
def list_documents(user=Depends(current_user)):
    selected_columns = [
        "id",
        "filename",
        "document_type",
        "status",
        "property_ref",
        "created_at",
        "classification_confidence",
    ]
    optional_columns = [
        "classification_method",
        "processing_progress",
        "processing_error",
        "validation_status",
        "validation_summary",
        "template_version",
        "approval_status",
        "approved_by",
        "approved_at",
        "rejection_reason",
        "reviewed_at",
    ]
    selected_columns.extend(
        column
        for column in optional_columns
        if _column_exists("documents", column)
    )

    query = (
        supabase.table("documents")
        .select(",".join(selected_columns))
        .order("created_at", desc=True)
    )
    if user["role"] == "viewer":
        query = query.eq("owner_id", user["id"])
    return query.execute().data or []


@router.get("/{document_id}")
def get_document(document_id: str, user=Depends(current_user)):
    document = get_document_for_user(supabase, document_id, user)
    document_metadata = {
        key: value
        for key, value in document.items()
        if key not in {"storage_path", "extracted_text"}
    }
    document_metadata["extraction_status"] = (
        "completed"
        if document.get("extracted_text")
        else "failed"
        if document.get("processing_error")
        else "pending"
    )

    fields = (
        supabase.table("document_fields")
        .select(
            "field_key,field_value,confidence,"
            "source_page,verification_status"
        )
        .eq("document_id", document_id)
        .execute()
        .data
        or []
    )
    findings = (
        supabase.table("validation_findings")
        .select("*")
        .eq("document_id", document_id)
        .execute()
        .data
        or []
    )
    return {
        "document": document_metadata,
        "fields": fields,
        "findings": findings,
    }


@router.get("/{document_id}/preview")
def preview(document_id: str, user=Depends(current_user)):
    return preview_document(supabase, document_id, user)


@router.get("/{document_id}/download")
def download(document_id: str, user=Depends(current_user)):
    result = download_document(supabase, document_id, user)
    headers = {
        "Content-Disposition": content_disposition(
            result.filename,
            "attachment",
        )
    }
    return StreamingResponse(
        iter([result.content]),
        media_type=result.mime_type,
        headers=headers,
    )


@router.delete("/{document_id}")
def remove(document_id: str, user=Depends(current_user)):
    result = delete_document(supabase, document_id, user)
    log_event(
        user["id"],
        "document_deleted",
        "document",
        document_id,
        {"filename": result.get("filename")},
    )
    return result


@router.patch("/{document_id}/approve")
def approve(
    document_id: str,
    user=Depends(require_roles("admin", "legal")),
):
    return approve_document(supabase, document_id, user)


@router.patch("/{document_id}/reject")
def reject(
    document_id: str,
    payload: DocumentRejection,
    user=Depends(require_roles("admin", "legal")),
):
    return reject_document(
        supabase,
        document_id,
        payload.reason,
        user,
    )
