from app.services.extraction import extract_document

class TextExtractor:
    @staticmethod
    def extract(filename: str, content: bytes) -> str:
        return extract_document(filename, content).text
