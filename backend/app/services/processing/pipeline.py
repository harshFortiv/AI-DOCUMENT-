from dataclasses import dataclass

from app.services.classification import classify_document
from app.services.confidence import score_field
from app.services.extraction import extract_document
from app.services.extraction.structured import extract_structured
from app.services.validation import (
    load_default_template,
    validate_document_report,
)
from app.services.validation.deviation_detector import detect_deviations


@dataclass(frozen=True)
class ProcessingResult:
    document_type: str
    classification_confidence: float
    classification_method: str
    extraction_method: str
    extracted_text: str
    fields: dict
    findings: list
    processing_progress: int
    validation_report: dict
    deviations: list

    def to_dict(self) -> dict:
        return {
            "document_type": self.document_type,
            "classification_confidence": self.classification_confidence,
            "classification_method": self.classification_method,
            "extraction_method": self.extraction_method,
            "extracted_text": self.extracted_text,
            "fields": self.fields,
            "findings": self.findings,
            "processing_progress": self.processing_progress,
            "validation": self.validation_report,
            "deviations": self.deviations,
        }


def process_document(
    filename: str,
    content: bytes,
    template_loader=load_default_template,
) -> ProcessingResult:
    extracted = extract_document(filename, content)
    classification = classify_document(extracted.text)
    fields = extract_structured(
        extracted.text,
        classification.category,
        extracted.pages,
    )

    for field in fields.values():
        field["confidence"] = score_field(
            field["value"],
            field["confidence"],
            classification.category,
        )

    template = template_loader(classification.category)
    validation_report = validate_document_report(
        classification.category,
        fields,
        classification.confidence,
        extracted.text[:50000],
        extracted.pages,
        template,
    )
    findings = validation_report.findings
    deviations = detect_deviations(
        extracted.text[:50000],
        extracted.pages,
        template,
    )

    return ProcessingResult(
        document_type=classification.category,
        classification_confidence=classification.confidence,
        classification_method=classification.method,
        extraction_method=extracted.method,
        extracted_text=extracted.text[:50000],
        fields=fields,
        findings=findings,
        processing_progress=100,
        validation_report=validation_report.to_dict(),
        deviations=deviations,
    )
