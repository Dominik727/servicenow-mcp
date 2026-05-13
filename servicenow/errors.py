from __future__ import annotations


class ServiceNowError(RuntimeError):
    """Raised when ServiceNow returns an error response or a transport failure."""
