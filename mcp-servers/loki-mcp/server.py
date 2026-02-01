"""
Loki MCP Server for Observability Agent System.

A comprehensive MCP server for querying historical logs from Grafana Loki.
Exposes 10 powerful log query tools via SSE transport.

Capabilities:
- LogQL queries with time ranges
- Log stream discovery
- Full-text log search
- Real-time log tailing
- Log aggregation and statistics
- Label-based filtering
"""

import os
import json
import logging
from typing import Optional
from datetime import datetime, timedelta
import httpx
from mcp.server import Server
from mcp.server.sse import SseServerTransport
from mcp.types import Tool, TextContent
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import JSONResponse
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
LOKI_URL = os.getenv("LOKI_URL", "http://localhost:3100")

# Create MCP server
mcp_server = Server("loki-mcp")

# HTTP client for Loki API
http_client = httpx.AsyncClient(timeout=30.0)


def parse_time(time_str: Optional[str]) -> Optional[str]:
    """Parse human-readable time to RFC3339 nano format."""
    if not time_str:
        return None

    # If already in RFC3339 format, return as-is
    if 'T' in time_str or 'Z' in time_str:
        return time_str

    # Parse relative times like "1h", "24h", "7d"
    now = datetime.utcnow()
    if time_str.endswith('h'):
        hours = int(time_str[:-1])
        dt = now - timedelta(hours=hours)
    elif time_str.endswith('d'):
        days = int(time_str[:-1])
        dt = now - timedelta(days=days)
    elif time_str.endswith('m'):
        minutes = int(time_str[:-1])
        dt = now - timedelta(minutes=minutes)
    else:
        return time_str

    # Convert to RFC3339 nano (Loki format)
    return dt.strftime('%Y-%m-%dT%H:%M:%S.%f') + 'Z'


async def query_loki(endpoint: str, params: dict) -> dict:
    """Query Loki API."""
    url = f"{LOKI_URL}/loki/api/v1/{endpoint}"
    try:
        response = await http_client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as e:
        logger.error(f"Loki API error: {e}")
        return {"status": "error", "error": str(e)}


def format_log_entry(entry: dict) -> dict:
    """Format a log entry for response."""
    return {
        "timestamp": entry[0],
        "line": entry[1],
        "timestamp_ns": entry[0]
    }


def format_stream(stream: dict) -> dict:
    """Format a log stream for response."""
    return {
        "labels": stream.get("stream", {}),
        "entries": [format_log_entry(e) for e in stream.get("values", [])]
    }


@mcp_server.list_tools()
async def list_tools() -> list[Tool]:
    """List available Loki tools."""
    return [
        Tool(
            name="query_logs",
            description="Query logs using LogQL. Supports time ranges and filters.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "LogQL query (e.g., '{app=\"nginx\"}')"},
                    "limit": {"type": "integer", "description": "Max entries to return", "default": 100},
                    "start": {"type": "string", "description": "Start time (e.g., '1h', '24h', '7d' or RFC3339)"},
                    "end": {"type": "string", "description": "End time (optional, defaults to now)"},
                    "direction": {"type": "string", "description": "forward or backward", "default": "backward"}
                },
                "required": ["query"]
            }
        ),
        Tool(
            name="query_range_logs",
            description="Query logs over a time range with aggregations",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "LogQL query with optional aggregations"},
                    "start": {"type": "string", "description": "Start time (e.g., '24h', '7d')"},
                    "end": {"type": "string", "description": "End time (optional)"},
                    "step": {"type": "string", "description": "Query resolution step (e.g., '5m', '1h')", "default": "5m"},
                    "limit": {"type": "integer", "description": "Max results", "default": 100}
                },
                "required": ["query", "start"]
            }
        ),
        Tool(
            name="get_log_labels",
            description="List all available log labels (for filtering)",
            inputSchema={
                "type": "object",
                "properties": {
                    "start": {"type": "string", "description": "Start time (optional)"},
                    "end": {"type": "string", "description": "End time (optional)"}
                }
            }
        ),
        Tool(
            name="get_label_values",
            description="Get all values for a specific label",
            inputSchema={
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Label name"},
                    "start": {"type": "string", "description": "Start time (optional)"},
                    "end": {"type": "string", "description": "End time (optional)"}
                },
                "required": ["label"]
            }
        ),
        Tool(
            name="search_logs",
            description="Full-text search in logs with filters",
            inputSchema={
                "type": "object",
                "properties": {
                    "search_text": {"type": "string", "description": "Text to search for"},
                    "labels": {"type": "object", "description": "Label filters (e.g., {\"app\": \"nginx\"})"},
                    "start": {"type": "string", "description": "Start time (e.g., '1h', '24h')"},
                    "limit": {"type": "integer", "description": "Max results", "default": 100}
                },
                "required": ["search_text"]
            }
        ),
        Tool(
            name="tail_logs",
            description="Get recent logs (tail) from a log stream",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "LogQL selector (e.g., '{namespace=\"default\"}')"},
                    "limit": {"type": "integer", "description": "Number of recent lines", "default": 100}
                },
                "required": ["query"]
            }
        ),
        Tool(
            name="get_log_stats",
            description="Get log statistics over a time range",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "LogQL selector"},
                    "start": {"type": "string", "description": "Start time (e.g., '24h')"},
                    "end": {"type": "string", "description": "End time (optional)"}
                },
                "required": ["query", "start"]
            }
        ),
        Tool(
            name="query_logs_by_pod",
            description="Query logs for a specific Kubernetes pod",
            inputSchema={
                "type": "object",
                "properties": {
                    "pod_name": {"type": "string", "description": "Pod name"},
                    "namespace": {"type": "string", "description": "Namespace", "default": "default"},
                    "container": {"type": "string", "description": "Container name (optional)"},
                    "start": {"type": "string", "description": "Start time (e.g., '1h')", "default": "1h"},
                    "limit": {"type": "integer", "description": "Max entries", "default": 100}
                },
                "required": ["pod_name"]
            }
        ),
        Tool(
            name="query_error_logs",
            description="Find error logs across all sources",
            inputSchema={
                "type": "object",
                "properties": {
                    "start": {"type": "string", "description": "Start time (e.g., '24h')", "default": "24h"},
                    "labels": {"type": "object", "description": "Additional label filters (optional)"},
                    "limit": {"type": "integer", "description": "Max results", "default": 100}
                }
            }
        ),
        Tool(
            name="get_log_context",
            description="Get surrounding log context for a specific timestamp",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "LogQL selector"},
                    "timestamp": {"type": "string", "description": "Center timestamp (RFC3339)"},
                    "before": {"type": "integer", "description": "Lines before", "default": 50},
                    "after": {"type": "integer", "description": "Lines after", "default": 50}
                },
                "required": ["query", "timestamp"]
            }
        )
    ]


@mcp_server.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    """Execute a Loki tool."""
    try:
        result = await execute_tool(name, arguments)
        return [TextContent(type="text", text=json.dumps(result, indent=2))]
    except Exception as e:
        error = {"error": str(e)}
        logger.error(f"Tool execution error: {e}")
        return [TextContent(type="text", text=json.dumps(error))]


async def execute_tool(name: str, arguments: dict) -> dict:
    """Execute a specific tool and return results."""

    if name == "query_logs":
        query = arguments.get("query")
        limit = arguments.get("limit", 100)
        start = parse_time(arguments.get("start", "1h"))
        end = parse_time(arguments.get("end"))
        direction = arguments.get("direction", "backward")

        params = {
            "query": query,
            "limit": limit,
            "direction": direction
        }
        if start:
            params["start"] = start
        if end:
            params["end"] = end

        result = await query_loki("query_range", params)

        if result.get("status") == "success":
            data = result.get("data", {})
            streams = [format_stream(s) for s in data.get("result", [])]
            return {"streams": streams, "count": len(streams)}
        return result

    elif name == "query_range_logs":
        query = arguments.get("query")
        start = parse_time(arguments.get("start"))
        end = parse_time(arguments.get("end"))
        step = arguments.get("step", "5m")
        limit = arguments.get("limit", 100)

        params = {
            "query": query,
            "start": start,
            "step": step,
            "limit": limit
        }
        if end:
            params["end"] = end

        result = await query_loki("query_range", params)
        return result.get("data", {}) if result.get("status") == "success" else result

    elif name == "get_log_labels":
        start = parse_time(arguments.get("start"))
        end = parse_time(arguments.get("end"))

        params = {}
        if start:
            params["start"] = start
        if end:
            params["end"] = end

        result = await query_loki("labels", params)
        if result.get("status") == "success":
            return {"labels": result.get("data", [])}
        return result

    elif name == "get_label_values":
        label = arguments.get("label")
        start = parse_time(arguments.get("start"))
        end = parse_time(arguments.get("end"))

        params = {}
        if start:
            params["start"] = start
        if end:
            params["end"] = end

        result = await query_loki(f"label/{label}/values", params)
        if result.get("status") == "success":
            return {"label": label, "values": result.get("data", [])}
        return result

    elif name == "search_logs":
        search_text = arguments.get("search_text")
        labels = arguments.get("labels", {})
        start = parse_time(arguments.get("start", "1h"))
        limit = arguments.get("limit", 100)

        # Build LogQL query with filters
        label_filters = ",".join([f'{k}="{v}"' for k, v in labels.items()]) if labels else ""
        query = f'{{{label_filters}}} |~ "{search_text}"'

        params = {
            "query": query,
            "limit": limit,
            "start": start
        }

        result = await query_loki("query_range", params)
        if result.get("status") == "success":
            data = result.get("data", {})
            streams = [format_stream(s) for s in data.get("result", [])]
            return {"search": search_text, "streams": streams, "count": len(streams)}
        return result

    elif name == "tail_logs":
        query = arguments.get("query")
        limit = arguments.get("limit", 100)

        params = {
            "query": query,
            "limit": limit,
            "start": parse_time("5m")
        }

        result = await query_loki("query_range", params)
        if result.get("status") == "success":
            data = result.get("data", {})
            streams = [format_stream(s) for s in data.get("result", [])]
            return {"streams": streams, "recent_count": len(streams)}
        return result

    elif name == "get_log_stats":
        query = arguments.get("query")
        start = parse_time(arguments.get("start"))
        end = parse_time(arguments.get("end"))

        # Use count_over_time for statistics
        stats_query = f'sum(count_over_time({query}[5m]))'

        params = {
            "query": stats_query,
            "start": start
        }
        if end:
            params["end"] = end

        result = await query_loki("query", params)
        return result.get("data", {}) if result.get("status") == "success" else result

    elif name == "query_logs_by_pod":
        pod_name = arguments.get("pod_name")
        namespace = arguments.get("namespace", "default")
        container = arguments.get("container")
        start = parse_time(arguments.get("start", "1h"))
        limit = arguments.get("limit", 100)

        # Build Kubernetes pod query
        if container:
            query = f'{{namespace="{namespace}",pod="{pod_name}",container="{container}"}}'
        else:
            query = f'{{namespace="{namespace}",pod="{pod_name}"}}'

        params = {
            "query": query,
            "limit": limit,
            "start": start,
            "direction": "backward"
        }

        result = await query_loki("query_range", params)
        if result.get("status") == "success":
            data = result.get("data", {})
            streams = [format_stream(s) for s in data.get("result", [])]
            return {"pod": pod_name, "namespace": namespace, "streams": streams}
        return result

    elif name == "query_error_logs":
        start = parse_time(arguments.get("start", "24h"))
        labels = arguments.get("labels", {})
        limit = arguments.get("limit", 100)

        # Build query for error logs
        label_filters = ",".join([f'{k}="{v}"' for k, v in labels.items()]) if labels else ""
        query = f'{{{label_filters}}} |~ "(?i)error|exception|fatal|critical"'

        params = {
            "query": query,
            "limit": limit,
            "start": start,
            "direction": "backward"
        }

        result = await query_loki("query_range", params)
        if result.get("status") == "success":
            data = result.get("data", {})
            streams = [format_stream(s) for s in data.get("result", [])]
            return {"error_logs": streams, "count": len(streams)}
        return result

    elif name == "get_log_context":
        query = arguments.get("query")
        timestamp = arguments.get("timestamp")
        before = arguments.get("before", 50)
        after = arguments.get("after", 50)

        # Query logs before and after the timestamp
        params_before = {
            "query": query,
            "limit": before,
            "end": timestamp,
            "direction": "backward"
        }

        params_after = {
            "query": query,
            "limit": after,
            "start": timestamp,
            "direction": "forward"
        }

        result_before = await query_loki("query_range", params_before)
        result_after = await query_loki("query_range", params_after)

        context = {
            "center_timestamp": timestamp,
            "before": [],
            "after": []
        }

        if result_before.get("status") == "success":
            data = result_before.get("data", {})
            context["before"] = [format_stream(s) for s in data.get("result", [])]

        if result_after.get("status") == "success":
            data = result_after.get("data", {})
            context["after"] = [format_stream(s) for s in data.get("result", [])]

        return context

    else:
        return {"error": f"Unknown tool: {name}"}


# Health check endpoint
async def health(request):
    """Health check endpoint."""
    try:
        # Quick check - query Loki ready endpoint
        response = await http_client.get(f"{LOKI_URL}/ready", timeout=5.0)
        if response.status_code == 200:
            return JSONResponse({"status": "healthy", "loki": "connected"})
        return JSONResponse({"status": "unhealthy", "error": "Loki not ready"}, status_code=503)
    except Exception as e:
        return JSONResponse({"status": "unhealthy", "error": str(e)}, status_code=503)


# Create Starlette app with SSE transport
sse_transport = SseServerTransport("/messages/")

async def handle_sse(request):
    """Handle SSE connection."""
    async with sse_transport.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await mcp_server.run(
            streams[0], streams[1], mcp_server.create_initialization_options()
        )

async def handle_messages(scope, receive, send):
    """Handle POST messages - ASGI interface."""
    await sse_transport.handle_post_message(scope, receive, send)

app = Starlette(
    routes=[
        Route("/health", health),
        Route("/sse", handle_sse),
    ]
)

# Add the messages route as a raw ASGI mount
original_app = app

async def combined_app(scope, receive, send):
    """Combined app with raw ASGI messages handler."""
    if scope["type"] == "http" and scope["path"].startswith("/messages/"):
        await handle_messages(scope, receive, send)
    else:
        await original_app(scope, receive, send)

app = combined_app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3103"))
    logger.info(f"Starting Loki MCP server on port {port}")
    logger.info(f"Connecting to Loki at {LOKI_URL}")
    uvicorn.run(app, host="0.0.0.0", port=port)
