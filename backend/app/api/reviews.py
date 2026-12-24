from fastapi import APIRouter, Depends

from app.core.auth import require_roles
from app.schemas.document import (
    ReviewAssignment,
    ReviewComment,
    ReviewDecision,
)
from app.services.review import (
    add_review_comment,
    assign_review,
    get_review_details,
    get_review_history,
    list_review_tasks,
    process_review_decision,
)


router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.get("")
def pending_reviews(user=Depends(require_roles("admin", "legal", "documentation"))):
    return list_review_tasks(user)


@router.get("/{task_id}")
def review_details(
    task_id: str,
    user=Depends(require_roles("admin", "legal", "documentation")),
):
    return get_review_details(task_id, user)


@router.post("/{task_id}/assign")
def assign(
    task_id: str,
    payload: ReviewAssignment,
    user=Depends(require_roles("admin", "legal")),
):
    return assign_review(task_id, payload.assigned_to, user)


@router.post("/{task_id}/comments")
def comment(
    task_id: str,
    payload: ReviewComment,
    user=Depends(require_roles("admin", "legal", "documentation")),
):
    return add_review_comment(task_id, payload.comment, user)


@router.post("/{task_id}/decision")
def decide(
    task_id: str,
    payload: ReviewDecision,
    user=Depends(require_roles("admin", "legal")),
):
    return process_review_decision(
        task_id,
        payload.decision,
        payload.note,
        user,
    )


@router.get("/{task_id}/history")
def history(
    task_id: str,
    user=Depends(require_roles("admin", "legal", "documentation")),
):
    return get_review_history(task_id, user)
