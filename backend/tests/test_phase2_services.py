from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from app.services.classification import classify_document
from app.services.confidence import score_field
from app.services.extraction import extract_document
from app.services.extraction.errors import (
    CorruptedDocumentError,
    EmptyDocumentError,
    OCRUnavailableError,
    UnsupportedFormatError,
)
from app.services.extraction.pdf import extract_pdf
from app.services.extraction.structured import extract_structured
from app.services.extraction.types import PageText
from app.services.processing import process_document
from app.services.validation import validate_document


def create_pdf(text: str) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    stream = DecodedStreamObject()
    stream.set_data(
        f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    )
    page[NameObject("/Contents")] = writer._add_object(stream)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }),
        }),
    })
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def test_pdf_extraction_returns_text_and_page():
    content = create_pdf("LEASE AGREEMENT")

    result = extract_document("lease.pdf", content)

    assert "LEASE AGREEMENT" in result.text
    assert result.pages[0].page_number == 1
    assert result.method == "pdf_text"


def test_docx_extraction_returns_text():
    document = Document()
    document.add_paragraph("SALE AGREEMENT")
    document.add_paragraph("Buyer Name: Alice")
    output = BytesIO()
    document.save(output)

    result = extract_document("sale.docx", output.getvalue())

    assert "SALE AGREEMENT" in result.text
    assert "Buyer Name: Alice" in result.text
    assert result.method == "docx"


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("LEASE AGREEMENT lessor lessee monthly rent", "lease_agreement"),
        ("RENTAL AGREEMENT tenant landlord monthly rent", "rental_agreement"),
        ("SALE AGREEMENT purchaser vendor consideration", "sale_agreement"),
        ("ALLOTMENT LETTER unit no allotted booking amount", "allotment_letter"),
        ("KYC customer due diligence address proof", "kyc"),
        ("IDENTITY DOCUMENT passport national identity", "identity_document"),
    ],
)
def test_classification_categories(text, category):
    result = classify_document(text)

    assert result.category == category
    assert result.method == "keyword_rules"
    assert 0 < result.confidence <= 0.98


def test_sale_agreement_structured_extraction_has_source_metadata():
    text = (
        "SALE AGREEMENT\n"
        "Buyer Name: Alice Buyer\n"
        "Seller Name: Bob Seller\n"
        "Property ID: PROP-123\n"
        "Agreement Date: 01/01/2025\n"
        "Property Value: ₹5,000,000\n"
        "Registration Number: REG-456\n"
        "Payment Terms: 10% advance\n"
        "Important Clauses: possession and termination\n"
    )

    fields = extract_structured(
        text,
        "sale_agreement",
        (PageText(1, text),),
    )

    assert fields["buyer_name"]["value"] == "Alice Buyer"
    assert fields["property_value"]["value"] == "₹5,000,000"
    assert fields["agreement_date"]["source_page"] == 1
    assert fields["buyer_name"]["verification_status"] == "unverified"
    assert fields["buyer_name"]["field_name"] == "buyer_name"


def test_confidence_score_is_bounded():
    assert score_field("Alice", 0.82, "sale_agreement") == 0.88
    assert score_field("", 0.82, "sale_agreement") == 0.0


def test_missing_information_creates_validation_finding():
    findings = validate_document(
        "sale_agreement",
        {"source_text": {"value": "SALE AGREEMENT", "confidence": 1}},
        0.9,
    )

    assert any(
        finding["code"] == "MISSING_REQUIRED_DATA"
        and finding["field_key"] == "buyer_name"
        for finding in findings
    )


def test_pipeline_returns_processing_metadata():
    content = create_pdf(
        "LEASE AGREEMENT\n"
        "Tenant Name: Alice\n"
        "Landlord Name: Bob\n"
        "Property Address: 10 Main Road\n"
        "Lease Start Date: 01/01/2025\n"
        "Lease End Date: 31/12/2025\n"
        "Monthly Rent: 50000"
    )

    result = process_document("lease.pdf", content)

    assert result.document_type == "lease_agreement"
    assert result.classification_method == "keyword_rules"
    assert result.extraction_method == "pdf_text"
    assert result.processing_progress == 100
    assert result.fields["tenant_name"]["value"] == "Alice"


def test_invalid_and_empty_documents_are_rejected():
    with pytest.raises(UnsupportedFormatError):
        extract_document("document.exe", b"data")
    with pytest.raises(EmptyDocumentError):
        extract_document("empty.txt", b"")
    with pytest.raises(CorruptedDocumentError):
        extract_document("broken.docx", b"not a docx")


def test_scanned_pdf_ocr_failure_is_explicit(monkeypatch):
    content = create_pdf("")
    monkeypatch.setattr(
        "app.services.extraction.pdf.ocr_image",
        lambda _image: (_ for _ in ()).throw(
            OCRUnavailableError("OCR unavailable")
        ),
    )

    with pytest.raises(OCRUnavailableError):
        extract_pdf(content)


def test_scanned_pdf_ocr_fallback_returns_text(monkeypatch):
    content = create_pdf("")

    class FakeRender:
        def to_pil(self):
            return object()

    class FakePage:
        def render(self, scale):
            assert scale == 2
            return FakeRender()

    class FakePdfDocument:
        def __getitem__(self, index):
            assert index == 0
            return FakePage()

    monkeypatch.setattr(
        "app.services.extraction.pdf.pdfium.PdfDocument",
        lambda _content: FakePdfDocument(),
    )
    monkeypatch.setattr(
        "app.services.extraction.pdf.ocr_image",
        lambda _image: "SCANNED LEASE AGREEMENT",
    )

    result = extract_pdf(content)

    assert result.method == "pdf_ocr"
    assert result.text == "SCANNED LEASE AGREEMENT"
