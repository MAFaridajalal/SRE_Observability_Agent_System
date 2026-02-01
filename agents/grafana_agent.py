import os
import sys
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, Any, List
from openai import OpenAI
import json

# Add parent directory to path for shared imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shared.mcp_client import MCPClientManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
GRAFANA_MCP_URL = os.getenv("GRAFANA_MCP_URL", "http://localhost:3101")
GRAFANA_URL = os.getenv("GRAFANA_URL", "http://localhost:3000")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# OpenAI client
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# Global MCP client manager
mcp_manager: Optional[MCPClientManager] = None


class GrafanaRequest(BaseModel):
    message: str
    conversation_history: Optional[List[dict]] = []


class GrafanaResponse(BaseModel):
    response: str
    data: Optional[Any] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage MCP client lifecycle."""
    global mcp_manager
    mcp_manager = MCPClientManager(GRAFANA_MCP_URL, "grafana-mcp")
    await mcp_manager.connect()
    if mcp_manager.is_connected:
        await mcp_manager.discover_tools()
        logger.info(f"Grafana agent started with {len(mcp_manager.get_openai_tools())} MCP tools")
    else:
        logger.warning("Grafana agent started without MCP connection - will retry on requests")
    yield
    await mcp_manager.disconnect()


app = FastAPI(
    title="Grafana Agent",
    description="Agent for interacting with Grafana via MCP",
    lifespan=lifespan
)


async def execute_tool(tool_name: str, arguments: dict) -> dict:
    """Execute a tool via MCP server."""
    global mcp_manager
    if mcp_manager is None:
        return {"error": "MCP client not initialized"}

    # Ensure connected
    if not mcp_manager.is_connected:
        await mcp_manager.ensure_connected()

    if not mcp_manager.is_connected:
        return {"error": "Cannot connect to Grafana MCP server"}

    return await mcp_manager.call_tool(tool_name, arguments)


@app.post("/chat", response_model=GrafanaResponse)
async def chat(request: GrafanaRequest):
    """Process a chat message and interact with Grafana via MCP."""
    global mcp_manager

    # Ensure MCP connection
    if mcp_manager and not mcp_manager.is_connected:
        await mcp_manager.ensure_connected()

    # Get tools from MCP server
    openai_tools = mcp_manager.get_openai_tools() if mcp_manager else []

    if not openai_tools:
        logger.warning("No tools available from MCP server")
        return GrafanaResponse(
            response="Unable to connect to Grafana MCP server. Please check the configuration.",
            data=None
        )

    messages = [
        {
            "role": "system",
            "content": f"""You are a Grafana assistant. You help users interact with their Grafana instance.

**IMPORTANT - Grafana Instance URL:** {GRAFANA_URL}

You can:
- List and explore dashboards
- List datasources
- Query datasources (like Prometheus, Loki) for metrics and logs
- List and check alert rules and their status
- Create annotations
- Generate dashboard links

**CRITICAL:** When providing dashboard URLs, you MUST use the exact base URL: {GRAFANA_URL}
Format: {GRAFANA_URL}/d/{{uid}}/{{slug}}
Example: {GRAFANA_URL}/d/adclhkd/petclinic

Never use placeholder URLs like "your-grafana-instance" - always use {GRAFANA_URL}

Always use the available tools to fetch real data from Grafana before responding.
Provide clear, concise responses with the relevant data."""
        }
    ]

    # Add conversation history
    for msg in request.conversation_history:
        messages.append({"role": msg["role"], "content": msg["content"]})

    # Add current message
    messages.append({"role": "user", "content": request.message})

    collected_data = []

    # Call OpenAI with dynamically discovered tools
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        tools=openai_tools,
        tool_choice="auto"
    )

    # Process tool calls if any
    while response.choices[0].message.tool_calls:
        tool_calls = response.choices[0].message.tool_calls
        messages.append(response.choices[0].message)

        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)

            logger.info(f"Executing tool: {tool_name} with args: {arguments}")

            # Execute the tool via MCP
            result = await execute_tool(tool_name, arguments)
            collected_data.append({"tool": tool_name, "result": result})

            # Add tool result to messages
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(result)
            })

        # Get next response
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            tools=openai_tools,
            tool_choice="auto"
        )

    final_response = response.choices[0].message.content

    return GrafanaResponse(
        response=final_response,
        data=collected_data if collected_data else None
    )


@app.get("/health")
async def health():
    """Health check endpoint with MCP connection status."""
    global mcp_manager
    mcp_connected = mcp_manager is not None and mcp_manager.is_connected
    tools_count = len(mcp_manager.get_openai_tools()) if mcp_manager else 0

    return {
        "status": "healthy" if mcp_connected else "degraded",
        "agent": "grafana",
        "mcp_connected": mcp_connected,
        "mcp_server": GRAFANA_MCP_URL,
        "tools_available": tools_count
    }


@app.get("/tools")
async def list_tools():
    """List available tools from MCP server."""
    global mcp_manager
    if mcp_manager and mcp_manager.is_connected:
        return {"tools": mcp_manager.get_mcp_tools()}
    return {"tools": [], "error": "Not connected to MCP server"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
