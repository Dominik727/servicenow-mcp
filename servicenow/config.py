from __future__ import annotations

import os

from .errors import ServiceNowError


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ServiceNowError(
            f"Missing required environment variable: {name}. "
            "Set SNOW_INSTANCE_URL, SNOW_CLIENT_ID, and SNOW_CLIENT_SECRET "
            "before starting the server."
        )
    return value


INSTANCE_URL: str = _require_env("SNOW_INSTANCE_URL").rstrip("/")
CLIENT_ID: str = _require_env("SNOW_CLIENT_ID")
CLIENT_SECRET: str = _require_env("SNOW_CLIENT_SECRET")
DEFAULT_LIMIT: int = int(os.environ.get("SNOW_DEFAULT_LIMIT", "10"))
REQUEST_TIMEOUT: float = float(os.environ.get("SNOW_REQUEST_TIMEOUT", "30"))

# Maximum number of parallel in-flight HTTP requests to ServiceNow.
# Prevents exhausting the OAuth application's API quota.
MAX_CONCURRENT_REQUESTS: int = int(
    os.environ.get("SNOW_MAX_CONCURRENT_REQUESTS", "5")
)

# Maximum number of subrequests allowed in a single snow_batch call.
MAX_BATCH_SIZE: int = int(os.environ.get("SNOW_MAX_BATCH_SIZE", "20"))

TOKEN_URL = f"{INSTANCE_URL}/oauth_token.do"
API_ROOT = f"{INSTANCE_URL}/api/now"
TABLE_API = f"{API_ROOT}/table"
ATTACHMENT_API = f"{API_ROOT}/attachment"
AGGREGATE_API = f"{API_ROOT}/stats"
IMPORT_API = f"{API_ROOT}/import"
BATCH_API = f"{INSTANCE_URL}/api/now/v1/batch"
CMDB_API = f"{API_ROOT}/cmdb/instance"
SCHEMA_API = f"{API_ROOT}/ui/meta"
CATALOG_API = f"{INSTANCE_URL}/api/sn_sc/servicecatalog"
KNOWLEDGE_API = f"{INSTANCE_URL}/api/sn_km_api/knowledge"
CHANGE_API = f"{INSTANCE_URL}/api/sn_chg_rest/change"
