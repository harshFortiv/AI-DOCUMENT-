from PIL import Image
import pytesseract
from app.core.config import settings

from .errors import OCRUnavailableError


def ocr_image(image: Image.Image) -> str:
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    try:
        return pytesseract.image_to_string(image)
    except pytesseract.TesseractNotFoundError as exc:
        raise OCRUnavailableError(
            "OCR engine is unavailable. Install Tesseract or configure it."
        ) from exc
    except Exception as exc:
        raise OCRUnavailableError("OCR failed for a scanned document.") from exc
