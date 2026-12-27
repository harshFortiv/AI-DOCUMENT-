from pydantic import BaseModel, Field
from typing import Optional, Any

class ReviewDecision(BaseModel):
    decision: str = Field(
        pattern="^(approved|rejected|needs_changes|changes_requested)$"
    )
    note: Optional[str] = None

class ExtractedField(BaseModel):
    key: str
    value: Any = None
    confidence: float = 0.0


class ValidationTemplateCreate(BaseModel):
    category: str = Field(
        pattern="^(sale_agreement|allotment_letter|lease_agreement|kyc|rental_agreement|identity_document|other)$"
    )
    name: str = Field(min_length=1, max_length=120)
    rules: dict
    activate: bool = True


class ValidationTemplateUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    rules: dict
    activate: bool = True


class TemplateMetadataUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class TemplateRejection(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class ReviewAssignment(BaseModel):
    assigned_to: str


class ReviewComment(BaseModel):
    comment: str = Field(min_length=1, max_length=4000)


class DocumentRejection(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
