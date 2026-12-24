from fastapi import HTTPException

from app.core.supabase import supabase
from .audit_service import record_review_audit


def _require_task(task_id: str) -> dict:
    response = (
        supabase.table("review_tasks")
        .select("*")
        .eq("id", task_id)
        .maybe_single()
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=404, detail="Review task not found")
    return response.data


def list_review_tasks(user: dict) -> list:
    query = (
        supabase.table("review_tasks")
        .select(
            "*,documents(id,filename,document_type,status,property_ref,"
            "owner_id)"
        )
        .in_("status", ["pending", "in_review"])
        .order("created_at")
    )
    if user["role"] not in {"admin", "legal", "documentation"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    if user["role"] == "documentation":
        query = query.or_(
            f"assigned_to.eq.{user['id']},assigned_to.is.null"
        )
    return query.execute().data or []


def get_review_details(task_id: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal", "documentation"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    task = _require_task(task_id)
    document = (
        supabase.table("documents")
        .select("*")
        .eq("id", task["document_id"])
        .maybe_single()
        .execute()
        .data
    )
    findings = (
        supabase.table("validation_findings")
        .select("*")
        .eq("document_id", task["document_id"])
        .execute()
        .data
        or []
    )
    deviations = (
        supabase.table("contractual_deviations")
        .select("*")
        .eq("document_id", task["document_id"])
        .execute()
        .data
        or []
    )
    comments = (
        supabase.table("review_comments")
        .select("*")
        .eq("review_task_id", task_id)
        .order("created_at")
        .execute()
        .data
        or []
    )
    history = (
        supabase.table("approval_history")
        .select("*")
        .eq("review_task_id", task_id)
        .order("created_at")
        .execute()
        .data
        or []
    )

    return {
        "task": task,
        "document": document,
        "findings": findings,
        "deviations": deviations,
        "comments": comments,
        "history": history,
    }


def assign_review(task_id: str, assigned_to: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    task = _require_task(task_id)
    now = datetime.now(timezone.utc).isoformat()
    response = (
        supabase.table("review_tasks")
        .update({
            "assigned_to": assigned_to,
            "assigned_at": now,
            "status": "in_review",
            "updated_at": now,
        })
        .eq("id", task_id)
        .execute()
    )
    record_review_audit(
        user["id"],
        "review_assigned",
        task_id,
        {
            "previous_status": task["status"],
            "new_status": "in_review",
            "assigned_to": assigned_to,
        },
    )
    return response.data[0] if response.data else task


def add_review_comment(task_id: str, comment: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal", "documentation"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    _require_task(task_id)
    response = (
        supabase.table("review_comments")
        .insert({
            "review_task_id": task_id,
            "reviewer_id": user["id"],
            "comment": comment,
        })
        .execute()
    )
    record_review_audit(
        user["id"],
        "review_comment_added",
        task_id,
        {"comment_length": len(comment)},
    )
    return response.data[0]


def get_review_history(task_id: str, user: dict) -> dict:
    if user["role"] not in {"admin", "legal", "documentation"}:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    _require_task(task_id)
    comments = (
        supabase.table("review_comments")
        .select("*")
        .eq("review_task_id", task_id)
        .order("created_at")
        .execute()
        .data
        or []
    )
    history = (
        supabase.table("approval_history")
        .select("*")
        .eq("review_task_id", task_id)
        .order("created_at")
        .execute()
        .data
        or []
    )
    return {"comments": comments, "history": history}
from datetime import datetime, timezone

