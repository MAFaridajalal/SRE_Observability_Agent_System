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
LOKI_MCP_URL = os.getenv("LOKI_MCP_URL", "http://localhost:3103")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# OpenAI client
openai_client = OpenAI(api_key=OPENAI_API_KEY)

# Global MCP client manager
mcp_manager: Optional[MCPClientManager] = None


class LokiRequest(BaseModel):
    message: str
    conversation_history: Optional[List[dict]] = []


class LokiResponse(BaseModel):
    response: str
    data: Optional[Any] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage MCP client lifecycle."""
    global mcp_manager
    mcp_manager = MCPClientManager(LOKI_MCP_URL, "loki-mcp")
    await mcp_manager.connect()
    if mcp_manager.is_connected:
        await mcp_manager.discover_tools()
        logger.info(f"Loki agent started with {len(mcp_manager.get_openai_tools())} MCP tools")
    else:
        logger.warning("Loki agent started without MCP connection - will retry on requests")
    yield
    await mcp_manager.disconnect()


app = FastAPI(
    title="Loki Agent",
    description="Agent for querying historical logs via Loki MCP",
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
        return {"error": "Cannot connect to Loki MCP server"}

    return await mcp_manager.call_tool(tool_name, arguments)


@app.post("/chat", response_model=LokiResponse)
async def chat(request: LokiRequest):
    """Process a chat message and query Loki for logs."""
    global mcp_manager

    # Ensure MCP connection
    if mcp_manager and not mcp_manager.is_connected:
        await mcp_manager.ensure_connected()

    # Get tools from MCP server
    openai_tools = mcp_manager.get_openai_tools() if mcp_manager else []

    if not openai_tools:
        logger.warning("No tools available from MCP server")
        return LokiResponse(
            response="Unable to connect to Loki MCP server. Please check the configuration.",
            data=None
        )

    messages = [
        {
            "role": "system",
            "content": """You are a Loki log analysis assistant. You help users query and analyze historical logs.

Key capabilities:
- Query logs using LogQL with time ranges (e.g., last 1h, 24h, 7 days)
- Search for specific text across all logs
- Find error logs and exceptions
- Query logs for specific Kubernetes pods
- Get log statistics and patterns
- Provide log context around specific events

Time formats:
- Use relative times: "1h" (1 hour), "24h" (24 hours), "7d" (7 days)
- Or RFC3339: "2026-01-29T10:00:00Z"

LogQL basics:
- Label selectors: {app="nginx"}
- Text filters: {app="nginx"} |~ "error"
- Multiple labels: {namespace="default",pod="api-server"}

Always:
1. Parse user's time requirements carefully
2. Use appropriate LogQL queries
3. Summarize findings clearly
4. Highlight important errors or patterns
5. Suggest follow-up queries if relevant"""
        }
    ]

    # Add conversation history
    messages.extend(request.conversation_history)

    # Add current message
    messages.append({"role": "user", "content": request.message})

    # Call OpenAI with function calling
    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o",
            messages=messages,
            tools=openai_tools,
            tool_choice="auto"
        )

        assistant_message = response.choices[0].message

        # Handle tool calls
        if assistant_message.tool_calls:
            # Execute each tool call
            tool_results = []
            for tool_call in assistant_message.tool_calls:
                tool_name = tool_call.function.name
                tool_args = json.loads(tool_call.function.arguments)

                logger.info(f"Executing Loki tool: {tool_name} with args: {tool_args}")

                result = await execute_tool(tool_name, tool_args)
                tool_results.append(result)

                # Add tool call and result to messages
                messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [{
                        "id": tool_call.id,
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "arguments": tool_call.function.arguments
                        }
                    }]
                })
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result)
                })

            # Get final response from assistant
            final_response = openai_client.chat.completions.create(
                model="gpt-4o",
                messages=messages
            )

            return LokiResponse(
                response=final_response.choices[0].message.content,
                data=tool_results
            )
        else:
            # No tool calls, return direct response
            return LokiResponse(
                response=assistant_message.content or "No response generated",
                data=None
            )

    except Exception as e:
        logger.error(f"Error processing request: {e}")
        return LokiResponse(
            response=f"Error: {str(e)}",
            data=None
        )


@app.get("/health")
async def health():
    """Health check endpoint."""
    global mcp_manager

    status = {
        "status": "healthy",
        "mcp_connected": mcp_manager.is_connected if mcp_manager else False,
        "tools_available": len(mcp_manager.get_openai_tools()) if mcp_manager else 0
    }

    return status


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "8004"))
    uvicorn.run(app, host="0.0.0.0", port=port)
