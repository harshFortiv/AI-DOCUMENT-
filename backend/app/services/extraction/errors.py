class ExtractionError(Exception):
    pass


class UnsupportedFormatError(ExtractionError):
    pass


class EmptyDocumentError(ExtractionError):
    pass


class CorruptedDocumentError(ExtractionError):
    pass


class OCRUnavailableError(ExtractionError):
    pass
