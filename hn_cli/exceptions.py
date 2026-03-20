"""Custom exceptions for hn-cli."""

from __future__ import annotations


class HNError(RuntimeError):
    """Base exception for CLI/runtime failures."""

    error_code = "api_error"


class InvalidInputError(HNError):
    """Raised when the user passes invalid CLI input."""

    error_code = "invalid_input"


class NotFoundError(HNError):
    """Raised when an item or user cannot be found."""

    error_code = "not_found"


class NetworkError(HNError):
    """Raised on network or transport failures."""

    error_code = "network_error"
