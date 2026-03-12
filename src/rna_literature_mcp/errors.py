"""Custom error types for the RNA literature MCP server."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class MCPToolError(Exception):
    """Base error for tool-facing failures."""

    message: str
    error_type: str = "tool_error"
    details: dict[str, Any] = field(default_factory=dict)
    retryable: bool = False

    def __str__(self) -> str:
        return self.message

    def to_result(self) -> dict[str, Any]:
        return {
            "error": {
                "type": self.error_type,
                "message": self.message,
                "details": self.details,
                "retryable": self.retryable,
            }
        }


class ValidationError(MCPToolError):
    """Raised when tool arguments fail validation."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message=message,
            error_type="validation_error",
            details=details or {},
            retryable=False,
        )


class BackendError(MCPToolError):
    """Raised when an external backend call fails."""

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
        retryable: bool = True,
    ) -> None:
        super().__init__(
            message=message,
            error_type="backend_error",
            details=details or {},
            retryable=retryable,
        )


class IdentifierResolutionError(MCPToolError):
    """Raised when identifier parsing or resolution fails."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message=message,
            error_type="identifier_resolution_error",
            details=details or {},
            retryable=False,
        )
