from fastapi import HTTPException

from app.services.document_management import get_document_for_user


APPROVAL_ROLES = {"admin", "legal"}


def _public_document(document: dict) -> dict:
    return {
        key: value
        for key, value in document.items()
        if key not in {"storage_path", "extracted_text"}
    }


def _rpc_error(exc: Exception) -> HTTPException:
    message = str(exc)
    lowered = message.lower()
    if "already has this approval status" in lowered:
        return HTTPException(
            status_code=409,
            detail="Document already has this approval status.",
        )
    if "cannot be changed" in lowered:
        return HTTPException(
            status_code=409,
            detail="Document approval status cannot be changed.",
        )
    if "rejection reason is required" in lowered:
        return HTTPException(
            status_code=400,
            detail="Rejection reason is required.",
        )
    if "document not found" in lowered:
        return HTTPException(status_code=404, detail="Document not found")
    return HTTPException(
        status_code=503,
        detail="Unable to persist document approval status.",
    )


def _review_document(
    client,
    document_id: str,
    new_status: str,
    rejection_reason: str | None,
    user: dict,
) -> dict:
    if user["role"] not in APPROVAL_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    get_document_for_user(client, document_id, user)
    reason = rejection_reason.strip() if rejection_reason else ""
    if new_status == "rejected" and not reason:
        raise HTTPException(
            status_code=400,
            detail="Rejection reason is required.",
        )

    reviewer_name = (
        (user.get("full_name") or "").strip()
        or (user.get("email") or "").strip()
        or "Unknown reviewer"
    )
    try:
        response = client.rpc(
            "review_document_status",
            {
                "p_document_id": document_id,
                "p_new_status": new_status,
                "p_reviewer_id": user["id"],
                "p_reviewer_name": reviewer_name,
                "p_rejection_reason": reason or None,
            },
        ).execute()
    except Exception as exc:
        raise _rpc_error(exc) from exc

    document = response.data
    if isinstance(document, list):
        document = document[0] if document else None
    if not document:
        raise HTTPException(
            status_code=503,
            detail="Approval status was not returned by the database.",
        )
    return {"document": _public_document(document)}


def approve_document(client, document_id: str, user: dict) -> dict:
    return _review_document(
        client,
        document_id,
        "approved",
        None,
        user,
    )


def reject_document(
    client,
    document_id: str,
    rejection_reason: str,
    user: dict,
) -> dict:
    return _review_document(
        client,
        document_id,
        "rejected",
        rejection_reason,
        user,
    )
