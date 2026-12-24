from app.services.audit import log_event


def record_review_audit(
    reviewer_id: str,
    action: str,
    review_task_id: str,
    metadata: dict,
) -> None:
    log_event(
        reviewer_id,
        action,
        "review_task",
        review_task_id,
        metadata,
    )
