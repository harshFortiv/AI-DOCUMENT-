from fastapi import HTTPException

from app.core.supabase import supabase
from .audit_service import record_review_audit


DECISION_MAP = {
    "approved": "approved",
    "rejected": "rejected",
    "changes_requested": "changes_requested",
    "needs_changes": "changes_requested",
}


def process_review_decision(
    task_id: str,
    decision: str,
    comments: str | None,
    user: dict,
) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    mapped_decision = DECISION_MAP.get(decision)
    if not mapped_decision:
        raise HTTPException(status_code=400, detail="Unsupported review decision")

    task_response = (
        supabase.table("review_tasks")
        .select("*")
        .eq("id", task_id)
        .maybe_single()
        .execute()
    )
    task = task_response.data
    if not task:
        raise HTTPException(status_code=404, detail="Review task not found")

    if mapped_decision == "approved":
        critical = (
            supabase.table("contractual_deviations")
            .select("id")
            .eq("document_id", task["document_id"])
            .eq("severity", "CRITICAL")
            .limit(1)
            .execute()
            .data
            or []
        )
        if critical:
            raise HTTPException(
                status_code=409,
                detail="Critical deviations require legal review and cannot be auto-approved.",
            )

    previous_status = task["status"]
    now = datetime.now(timezone.utc).isoformat()
    (
        supabase.table("review_tasks")
        .update({
            "status": mapped_decision,
            "reviewer_id": user["id"],
            "review_note": comments,
            "updated_at": now,
        })
        .eq("id", task_id)
        .execute()
    )

    document_status = (
        "needs_changes"
        if mapped_decision == "changes_requested"
        else mapped_decision
    )
    (
        supabase.table("documents")
        .update({"status": document_status})
        .eq("id", task["document_id"])
        .execute()
    )

    (
        supabase.table("approval_history")
        .insert({
            "review_task_id": task_id,
            "reviewer_id": user["id"],
            "previous_status": previous_status,
            "new_status": mapped_decision,
            "reviewer_comments": comments,
        })
        .execute()
    )
    record_review_audit(
        user["id"],
        f"review_{mapped_decision}",
        task_id,
        {
            "previous_status": previous_status,
            "new_status": mapped_decision,
            "document_id": task["document_id"],
        },
    )

    return {
        "success": True,
        "status": mapped_decision,
        "previous_status": previous_status,
    }
from datetime import datetime, timezone

