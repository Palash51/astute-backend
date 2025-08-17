"""Exception handlers and error middleware for the application."""

from typing import Dict, Any
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from app.helpers.errors import (
    DomainError,
    ErrorCode,
    ValidationError,
    NotFoundError,
    DuplicatePartError,
    VersionConflictError,
    ResourceConflictError,
)


class ErrorResponse:
    """Standard error response format."""
    
    def __init__(self, code: str, message: str, details: Dict[str, Any] = None):
        self.error = {
            "code": code,
            "message": message,
            "details": details or {}
        }


def get_http_status_code(error_code: ErrorCode) -> int:
    """Map domain error codes to HTTP status codes."""
    status_map = {
        ErrorCode.VALIDATION_ERROR: 400,
        ErrorCode.NOT_FOUND: 404,
        ErrorCode.DUPLICATE_RESOURCE: 409,
        ErrorCode.RESOURCE_CONFLICT: 409,
        ErrorCode.PRECONDITION_FAILED: 412,
    }
    return status_map.get(error_code, 500)


async def domain_exception_handler(request: Request, exc: DomainError) -> JSONResponse:
    """
    Handle domain exceptions and convert them to standardized HTTP responses.
    
    Args:
        request: FastAPI request object
        exc: Domain exception
        
    Returns:
        JSONResponse with error details
    """
    status_code = get_http_status_code(exc.code)
    error_response = ErrorResponse(
        code=exc.code.value,
        message=exc.message,
        details=exc.details
    )
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.error
    )


async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """Handle validation errors."""
    return await domain_exception_handler(request, exc)


async def not_found_exception_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    """Handle not found errors."""
    return await domain_exception_handler(request, exc)


async def duplicate_part_exception_handler(request: Request, exc: DuplicatePartError) -> JSONResponse:
    """Handle duplicate part errors."""
    return await domain_exception_handler(request, exc)


async def version_conflict_exception_handler(request: Request, exc: VersionConflictError) -> JSONResponse:
    """Handle version conflict errors."""
    return await domain_exception_handler(request, exc)


async def resource_conflict_exception_handler(request: Request, exc: ResourceConflictError) -> JSONResponse:
    """Handle resource conflict errors."""
    return await domain_exception_handler(request, exc)


# Exception handler mapping
EXCEPTION_HANDLERS = {
    DomainError: domain_exception_handler,
    ValidationError: validation_exception_handler,
    NotFoundError: not_found_exception_handler,
    DuplicatePartError: duplicate_part_exception_handler,
    VersionConflictError: version_conflict_exception_handler,
    ResourceConflictError: resource_conflict_exception_handler,
} 