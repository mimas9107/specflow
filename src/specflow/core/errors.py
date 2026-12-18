"""SpecFlow 領域例外定義。"""

from __future__ import annotations


class SpecFlowError(Exception):
    """SpecFlow 所有業務例外的基底類別。"""

    def __init__(self, message: str, code: str = "SPECFLOW_ERROR", status: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


class NotFoundError(SpecFlowError):
    def __init__(self, message: str, code: str = "NOT_FOUND"):
        super().__init__(message, code=code, status=404)


class ConflictError(SpecFlowError):
    def __init__(self, message: str, code: str = "CONFLICT"):
        super().__init__(message, code=code, status=409)


class ValidationError(SpecFlowError):
    def __init__(self, message: str, code: str = "VALIDATION_ERROR", details: list[dict] | None = None):
        super().__init__(message, code=code, status=422)
        self.details = details or []
