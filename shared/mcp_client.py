"""
MCP Client Wrapper for Observability Agents

Uses the official MCP Python SDK for SSE transport communication.
"""

import logging
import json
from typing import Optional, List
from contextlib import AsyncExitStack

from mcp import ClientSession
from mcp.client.sse import sse_client

logger = logging.getLogger(__name__)


class MCPClientManager:
    """
    Manages MCP client connection and tool execution via SSE transport.
    Uses the official MCP Python SDK.
    """

    def __init__(self, server_url: str, server_name: str = "mcp-server"):
        """
        Initialize MCP client manager.

        Args:
            server_url: Base URL of the MCP server (e.g., http://localhost:3100)
            server_name: Friendly name for logging
        """
        self.server_url = server_url.rstrip('/')
        self.server_name = server_name
        self._tools_cache: List[dict] = []
        self._openai_tools_cache: List[dict] = []
        self._connected = False
        self._session: Optional[ClientSession] = None
        self._exit_stack: Optional[AsyncExitStack] = None

    async def connect(self) -> None:
        """Establish connection to MCP server via SSE."""
        try:
            self._exit_stack = AsyncExitStack()

            # Connect to MCP server via SSE
            sse_url = f"{self.server_url}/sse"
            logger.info(f"Connecting to MCP server {self.server_name} at {sse_url}")

            streams = await self._exit_stack.enter_async_context(
                sse_client(sse_url)
            )

            self._session = await self._exit_stack.enter_async_context(
                ClientSession(streams[0], streams[1])
            )

            # Initialize the session
            await self._session.initialize()

            self._connected = True
            logger.info(f"Connected to MCP server: {self.server_name}")

        except Exception as e:
            logger.error(f"Failed to connect to MCP server {self.server_name}: {e}")
            self._connected = False
            if self._exit_stack:
                await self._exit_stack.aclose()
                self._exit_stack = None

    async def disconnect(self) -> None:
        """Clean up MCP connection."""
        if self._exit_stack:
            await self._exit_stack.aclose()
            self._exit_stack = None
        self._session = None
        self._connected = False
        logger.info(f"Disconnected from MCP server: {self.server_name}")

    async def discover_tools(self) -> List[dict]:
        """Fetch tools from MCP server and cache them."""
        if not self._connected or not self._session:
            logger.warning(f"Not connected to MCP server {self.server_name}")
            return []

        try:
            # Use the MCP SDK to list tools
            result = await self._session.list_tools()

            # Convert to dict format
            self._tools_cache = [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "inputSchema": tool.inputSchema if hasattr(tool, 'inputSchema') else {}
                }
                for tool in result.tools
            ]

            # Convert to OpenAI format
            self._openai_tools_cache = [
                self.mcp_tool_to_openai(tool) for tool in self._tools_cache
            ]

            logger.info(
                f"Discovered {len(self._tools_cache)} tools from {self.server_name}: "
                f"{[t.get('name') for t in self._tools_cache[:5]]}{'...' if len(self._tools_cache) > 5 else ''}"
            )
            return self._tools_cache

        except Exception as e:
            logger.error(f"Failed to discover tools from {self.server_name}: {e}")
            return []

    def get_openai_tools(self) -> List[dict]:
        """Return tools in OpenAI function calling format."""
        return self._openai_tools_cache

    def get_mcp_tools(self) -> List[dict]:
        """Return tools in MCP format."""
        return self._tools_cache

    async def call_tool(self, tool_name: str, arguments: dict) -> dict:
        """Execute a tool on the MCP server."""
        if not self._connected or not self._session:
            return {"error": f"Not connected to MCP server {self.server_name}"}

        try:
            # Use the MCP SDK to call the tool
            result = await self._session.call_tool(tool_name, arguments)

            # Extract content from result
            if result.content and len(result.content) > 0:
                first_content = result.content[0]
                if hasattr(first_content, 'text'):
                    text = first_content.text
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError:
                        return {"result": text}

            return {"result": str(result)}

        except Exception as e:
            logger.error(f"Failed to call tool {tool_name}: {e}")
            return {"error": str(e)}

    @staticmethod
    def mcp_tool_to_openai(mcp_tool: dict) -> dict:
        """Convert MCP tool schema to OpenAI function calling format."""
        input_schema = mcp_tool.get("inputSchema", {})

        if "type" not in input_schema:
            input_schema["type"] = "object"
        if "properties" not in input_schema:
            input_schema["properties"] = {}

        return {
            "type": "function",
            "function": {
                "name": mcp_tool.get("name", "unknown"),
                "description": mcp_tool.get("description", ""),
                "parameters": input_schema
            }
        }

    @property
    def is_connected(self) -> bool:
        """Check if client is connected to MCP server."""
        return self._connected

    async def reconnect(self) -> None:
        """Attempt to reconnect to MCP server."""
        await self.disconnect()
        await self.connect()
        if self._connected:
            await self.discover_tools()

    async def ensure_connected(self) -> bool:
        """Ensure connection is established, attempt reconnect if needed."""
        if not self._connected:
            await self.connect()
            if self._connected:
                await self.discover_tools()
        return self._connected
