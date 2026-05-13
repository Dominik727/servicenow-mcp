"""ServiceNow MCP server entry point.

Run with stdio transport for use from Claude Desktop or MCP Inspector:
    python servicenow_mcp.py

Environment variables:
    SNOW_INSTANCE_URL          Required. e.g. https://your-instance.service-now.com
    SNOW_CLIENT_ID             Required. OAuth 2.0 client ID.
    SNOW_CLIENT_SECRET         Required. OAuth 2.0 client secret.
    SNOW_DEFAULT_LIMIT         Optional. Default page size (default: 10).
    SNOW_REQUEST_TIMEOUT       Optional. HTTP timeout in seconds (default: 30).
    SNOW_MAX_CONCURRENT_REQUESTS  Optional. Max parallel requests (default: 5).
    SNOW_MAX_BATCH_SIZE        Optional. Max subrequests per batch call (default: 20).
    LOG_LEVEL                  Optional. Logging verbosity: DEBUG/INFO/WARNING (default: INFO).
"""

import logging
import os

from servicenow.server import mcp

_LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

logging.basicConfig(
    level=getattr(logging, _LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)-8s %(name)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)

if __name__ == "__main__":
    mcp.run(transport="stdio")
