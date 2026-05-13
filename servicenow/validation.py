from __future__ import annotations

import re

from .errors import ServiceNowError

# ---------------------------------------------------------------------------
# Core patterns
# ---------------------------------------------------------------------------

_TABLE_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_SYS_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_ALLOWED_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE"})

# ---------------------------------------------------------------------------
# API path — allowed namespace prefixes for snow_call_api and batch
# ---------------------------------------------------------------------------

_ALLOWED_API_NAMESPACES = frozenset({
    "/api/now/table/",
    "/api/now/stats/",
    "/api/now/attachment/",
    "/api/now/import/",
    "/api/now/cmdb/",
    "/api/now/ui/",
    "/api/now/v1/batch",
    "/api/sn_sc/",
    "/api/sn_km_api/",
    "/api/sn_chg_rest/",
})

# ---------------------------------------------------------------------------
# Parameter allowlists
# ---------------------------------------------------------------------------

_DISPLAY_VALUE_ALLOWED = frozenset({"true", "false", "all"})
_ASSOCIATION_TYPE_ALLOWED = frozenset({"affected", "impacted", "offering"})
_LANGUAGE_RE = re.compile(r"^[a-z]{2}(-[A-Z]{2})?$")
# Blocks path separators, null bytes, and OS-reserved characters in filenames.
_FILE_NAME_RE = re.compile(r"^[^/\\<>:\"*?|\x00-\x1f]{1,255}$")


# ---------------------------------------------------------------------------
# Validators
# ---------------------------------------------------------------------------

def validate_table(table: str) -> None:
    if not _TABLE_RE.match(table):
        raise ServiceNowError(
            f"Invalid table name {table!r}. Must be alphanumeric/underscore only."
        )


def validate_sys_id(sys_id: str) -> None:
    if not _SYS_ID_RE.match(sys_id):
        raise ServiceNowError(
            f"Invalid sys_id {sys_id!r}. Must be a 32-character lowercase hex string."
        )


def validate_method(method: str) -> str:
    upper = method.upper()
    if upper not in _ALLOWED_METHODS:
        raise ServiceNowError(
            f"HTTP method {method!r} is not allowed. "
            f"Permitted: {', '.join(sorted(_ALLOWED_METHODS))}."
        )
    return upper


def validate_api_path(path: str) -> None:
    """Validate a /api/... path for use in snow_call_api and batch subrequests.

    Checks:
    1. Must start with /api/
    2. Must not contain path traversal (..)
    3. Must match an allowed API namespace
    """
    if not path.startswith("/api/"):
        raise ServiceNowError(
            "path must start with '/api/' to prevent unintended endpoint access."
        )
    if ".." in path:
        raise ServiceNowError("path must not contain '..'.")
    if not any(path.startswith(ns) for ns in _ALLOWED_API_NAMESPACES):
        allowed = ", ".join(sorted(_ALLOWED_API_NAMESPACES))
        raise ServiceNowError(
            f"API path {path!r} is not in the allowed namespace list.\n"
            f"Allowed prefixes: {allowed}\n"
            "Add the namespace to _ALLOWED_API_NAMESPACES in validation.py "
            "if access is intentional."
        )


def validate_display_value(value: str) -> None:
    if value not in _DISPLAY_VALUE_ALLOWED:
        raise ServiceNowError(
            f"display_value must be 'true', 'false', or 'all'; got {value!r}."
        )


def validate_association_type(value: str) -> None:
    if value not in _ASSOCIATION_TYPE_ALLOWED:
        raise ServiceNowError(
            f"association_type must be one of "
            f"{sorted(_ASSOCIATION_TYPE_ALLOWED)}; got {value!r}."
        )


def validate_language(value: str) -> None:
    if not _LANGUAGE_RE.match(value):
        raise ServiceNowError(
            f"language must be an ISO 639-1 code (e.g. 'en', 'de', 'fr-FR'); "
            f"got {value!r}."
        )


def validate_file_name(value: str) -> None:
    if not _FILE_NAME_RE.match(value):
        raise ServiceNowError(
            f"file_name contains invalid or unsafe characters: {value!r}. "
            "Use a plain filename without path separators or control characters."
        )
