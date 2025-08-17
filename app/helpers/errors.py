"""Custom domain exceptions and error handling for the application."""

from enum import Enum
from fastapi import Request
from fastapi.responses import JSONResponse


class ErrorCode(str, Enum):
    """Error codes for domain exceptions."""
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    RESOURCE_CONFLICT = "RESOURCE_CONFLICT"
    PRECONDITION_FAILED = "PRECONDITION_FAILED"
    DUPLICATE_RESOURCE = "DUPLICATE_RESOURCE"
    CYCLE_DETECTED = "CYCLE_DETECTED"
    INVALID_ASSEMBLY = "INVALID_ASSEMBLY"
    UNKNOWN_CHILD = "UNKNOWN_CHILD"
    DEPTH_EXCEEDED = "DEPTH_EXCEEDED"


class DomainError(Exception):
    """Base class for all domain errors."""
    
    def __init__(self, code: ErrorCode, message: str, details: dict = None):
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


class ValidationError(DomainError):
    """Raised when validation fails."""
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(ErrorCode.VALIDATION_ERROR, message, details)


class NotFoundError(DomainError):
    """Raised when a resource is not found."""
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(ErrorCode.NOT_FOUND, message, details)


class DuplicatePartError(DomainError):
    """Raised when attempting to create a duplicate part."""
    
    def __init__(self, part_no: str, details: dict = None):
        message = f"Part with part_no '{part_no}' already exists"
        super().__init__(ErrorCode.DUPLICATE_RESOURCE, message, details)


class VersionConflictError(DomainError):
    """Raised when optimistic locking fails due to version mismatch."""
    
    def __init__(self, expected_version: int, details: dict = None):
        message = f"Version conflict. Expected version {expected_version} does not match current version"
        super().__init__(ErrorCode.PRECONDITION_FAILED, message, details)


class ResourceConflictError(DomainError):
    """Raised when a resource cannot be deleted due to dependencies."""
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(ErrorCode.RESOURCE_CONFLICT, message, details)


class CycleDetectedError(DomainError):
    """Raised when a cycle is detected in the BOM graph."""
    
    def __init__(self, message: str = "Cycle detected in BOM hierarchy", details: dict = None):
        super().__init__(ErrorCode.CYCLE_DETECTED, message, details)


class InvalidAssemblyError(DomainError):
    """Raised when the specified part is not an assembly or doesn't exist."""
    
    def __init__(self, assembly_id: str, details: dict = None):
        message = f"Assembly with ID '{assembly_id}' not found or is not an assembly part"
        super().__init__(ErrorCode.INVALID_ASSEMBLY, message, details)


class UnknownChildError(DomainError):
    """Raised when specified child parts don't exist."""
    
    def __init__(self, unknown_parts: list, details: dict = None):
        message = f"Unknown child parts: {', '.join(unknown_parts)}"
        super().__init__(ErrorCode.UNKNOWN_CHILD, message, details)


class DepthExceededError(DomainError):
    """Raised when requested depth exceeds maximum allowed depth."""
    
    def __init__(self, requested_depth: int, max_allowed: int, details: dict = None):
        message = f"Requested depth {requested_depth} exceeds maximum allowed depth {max_allowed}"
        super().__init__(ErrorCode.DEPTH_EXCEEDED, message, details)


def get_http_status_code(error_code: ErrorCode) -> int:
    """Map error codes to HTTP status codes."""
    status_map = {
        ErrorCode.VALIDATION_ERROR: 400,
        ErrorCode.NOT_FOUND: 404,
        ErrorCode.DUPLICATE_RESOURCE: 409,
        ErrorCode.RESOURCE_CONFLICT: 409,
        ErrorCode.PRECONDITION_FAILED: 412,
        ErrorCode.CYCLE_DETECTED: 422,
        ErrorCode.INVALID_ASSEMBLY: 404,
        ErrorCode.UNKNOWN_CHILD: 400,
        ErrorCode.DEPTH_EXCEEDED: 400,
    }
    return status_map.get(error_code, 500)


async def domain_exception_handler(request: Request, exc: DomainError) -> JSONResponse:
    """Convert domain exceptions to HTTP responses."""
    status_code = get_http_status_code(exc.code)
    error_response = {
        "error": {
            "code": exc.code.value,
            "message": exc.message,
            "details": exc.details
        }
    }
    return JSONResponse(status_code=status_code, content=error_response["error"])


# Exception handlers mapping
EXCEPTION_HANDLERS = {
    DomainError: domain_exception_handler,
    ValidationError: domain_exception_handler,
    NotFoundError: domain_exception_handler,
    DuplicatePartError: domain_exception_handler,
    VersionConflictError: domain_exception_handler,
    ResourceConflictError: domain_exception_handler,
    CycleDetectedError: domain_exception_handler,
    InvalidAssemblyError: domain_exception_handler,
    UnknownChildError: domain_exception_handler,
    DepthExceededError: domain_exception_handler,
} 