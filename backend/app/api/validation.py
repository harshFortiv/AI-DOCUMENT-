from fastapi import APIRouter, Depends

from app.core.auth import current_user
from app.services.validation.report_service import (
    get_contractual_deviations,
    get_validation_findings,
    get_validation_report,
)


router = APIRouter(prefix="/validation", tags=["validation"])


@router.get("/{document_id}")
def report(document_id: str, user=Depends(current_user)):
    return get_validation_report(document_id, user)


@router.get("/{document_id}/findings")
def findings(document_id: str, user=Depends(current_user)):
    return get_validation_findings(document_id, user)


@router.get("/{document_id}/deviations")
def deviations(document_id: str, user=Depends(current_user)):
    return get_contractual_deviations(document_id, user)
