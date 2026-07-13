from fastapi import Request, FastAPI
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from typing import Any, Dict

class CSTAPIException(Exception):
    def __init__(self, status_code: int, message: str, code: str, details: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.code = code
        self.details = details or {}

def register_exception_handlers(app: FastAPI):
    @app.exception_handler(CSTAPIException)
    async def cst_api_exception_handler(request: Request, exc: CSTAPIException) -> JSONResponse:
        from app.core.logging import log_structured_info
        request_id = getattr(request.state, "request_id", None)
        log_structured_info(
            message=f"API error: {exc.message}",
            endpoint=request.url.path,
            request_id=request_id,
            status_code=exc.status_code,
            error=exc.code,
            extra={"details": exc.details}
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "message": exc.message,
                "code": exc.code,
                "details": exc.details,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        from app.core.logging import log_structured_info
        request_id = getattr(request.state, "request_id", None)
        details = exc.errors()
        log_structured_info(
            message="Request validation failed",
            endpoint=request.url.path,
            request_id=request_id,
            status_code=422,
            error="VALIDATION_ERROR",
            extra={"validation_errors": details}
        )
        return JSONResponse(
            status_code=422,
            content={
                "message": "The request payload failed validation checks.",
                "code": "VALIDATION_ERROR",
                "details": details,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        from app.core.logging import log_structured_info
        request_id = getattr(request.state, "request_id", None)
        error_msg = f"{type(exc).__name__}: {str(exc)}"
        log_structured_info(
            message="Unhandled server error occurred",
            endpoint=request.url.path,
            request_id=request_id,
            status_code=500,
            error="INTERNAL_SERVER_ERROR",
            extra={"error_details": error_msg}
        )
        return JSONResponse(
            status_code=500,
            content={
                "message": "An unexpected server error occurred. Please try again later.",
                "code": "INTERNAL_SERVER_ERROR",
                "details": {"type": type(exc).__name__, "message": str(exc)},
            },
        )
