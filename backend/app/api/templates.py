from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.core.auth import require_roles
from app.schemas.document import (
    ValidationTemplateCreate,
    TemplateMetadataUpdate,
    TemplateRejection,
    ValidationTemplateUpdate,
)
from app.services.templates import (
    activate_template,
    approve_template,
    create_template,
    deactivate_template,
    list_templates,
    register_template_baseline,
    reject_template,
    submit_template,
    update_template,
    update_template_metadata,
)


router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("")
def templates(user=Depends(require_roles("admin", "legal"))):
    return list_templates(user)


@router.post("")
def create(payload: ValidationTemplateCreate, user=Depends(require_roles("admin", "legal"))):
    return create_template(payload, user)


@router.post("/register")
def register(
    name: str = Form(...),
    category: str = Form(...),
    file: UploadFile = File(...),
    user=Depends(require_roles("admin", "legal")),
):
    content = file.file.read()
    return register_template_baseline(
        name,
        category,
        file.filename or "baseline",
        content,
        user,
    )


@router.put("/{template_id}")
def update(
    template_id: str,
    payload: ValidationTemplateUpdate,
    user=Depends(require_roles("admin", "legal")),
):
    return update_template(template_id, payload, user)


@router.patch("/{template_id}")
def update_metadata(
    template_id: str,
    payload: TemplateMetadataUpdate,
    user=Depends(require_roles("admin", "legal")),
):
    return update_template_metadata(template_id, payload.name, user)


@router.post("/{template_id}/submit")
def submit(template_id: str, user=Depends(require_roles("admin", "legal"))):
    return submit_template(template_id, user)


@router.post("/{template_id}/approve")
def approve(template_id: str, user=Depends(require_roles("admin", "legal"))):
    return approve_template(template_id, user)


@router.post("/{template_id}/reject")
def reject(
    template_id: str,
    payload: TemplateRejection,
    user=Depends(require_roles("admin", "legal")),
):
    return reject_template(template_id, payload.reason, user)


@router.put("/{template_id}/activate")
def activate(template_id: str, user=Depends(require_roles("admin", "legal"))):
    return activate_template(template_id, user)


@router.put("/{template_id}/deactivate")
def deactivate(template_id: str, user=Depends(require_roles("admin", "legal"))):
    return deactivate_template(template_id, user)
