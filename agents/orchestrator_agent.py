import os
import httpx
import asyncio
import time
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from openai import OpenAI
from anthropic import Anthropic
import json

app = FastAPI(title="Orchestrator Agent", description="Routes requests to appropriate agents")

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GRAFANA_AGENT_URL = os.getenv("GRAFANA_AGENT_URL", "http://localhost:8001")
PROMETHEUS_AGENT_URL = os.getenv("PROMETHEUS_AGENT_URL", "http://localhost:8002")
KUBERNETES_AGENT_URL = os.getenv("KUBERNETES_AGENT_URL", "http://localhost:8003")
LOKI_AGENT_URL = os.getenv("LOKI_AGENT_URL", "http://localhost:8004")
POSTGRES_AGENT_URL = os.getenv("POSTGRES_AGENT_URL", "http://localhost:8005")

# Initialize LLM clients
openai_client = OpenAI(api_key=OPENAI_API_KEY)
anthropic_client = Anthropic(api_key=ANTHROPIC_API_KEY) if ANTHROPIC_API_KEY else None


class ChatRequest(BaseModel):
    message: str
    conversation_history: Optional[List[dict]] = []
    llm_config: Optional[Dict[str, Any]] = {
        "provider": "openai",
        "model": "gpt-4o",
        "temperature": 0.7
    }
    preferred_agent: Optional[str] = "auto"


class ChatResponse(BaseModel):
    response: str
    agent_used: Optional[str] = None
    data: Optional[Any] = None


# Tools for the orchestrator to route requests
ROUTING_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "route_to_grafana",
            "description": """Route the request to the Grafana agent. Use this for:
- Questions about dashboards (listing, viewing, details)
- Grafana datasource information
- Grafana alerts and alert rules
- Visualizations and panels
- Anything specifically about Grafana UI or configuration""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The user's query to send to the Grafana agent"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "route_to_prometheus",
            "description": """Route the request to the Prometheus agent. Use this for:
- PromQL queries and metric data
- Available metrics and their metadata
- Label names and values
- Scrape targets and their status
- Prometheus alerts and recording rules
- Time-series data analysis
- Performance metrics and monitoring data""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The user's query to send to the Prometheus agent"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "route_to_kubernetes",
            "description": """Route the request to the Kubernetes agent. Use this for:
- Pod status, listing, and details
- Deployment information and status
- Service and node information
- Namespace queries
- Kubernetes events and current pod logs
- Cluster resource status""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The user's query to send to the Kubernetes agent"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "route_to_loki",
            "description": """Route the request to the Loki agent for HISTORICAL log queries. Use this for:
- Searching historical logs (logs from past hours, days, weeks)
- LogQL queries with time ranges
- Finding errors or exceptions in logs over time
- Analyzing log patterns and trends
- Getting logs from specific time periods (e.g., "logs from 3 days ago")
- Full-text search across all logs
- Log aggregation and statistics
- Comparing logs across different time periods

NOTE: For CURRENT/LIVE pod logs, use Kubernetes agent. For HISTORICAL logs, use Loki agent.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The user's query to send to the Loki agent"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "route_to_postgres",
            "description": """Route the request to the Postgres agent. Use this for:
- Database schema information (tables, columns, indexes)
- SQL queries and data retrieval
- Database health checks
- Query performance analysis
- Index recommendations
- Slow query identification
- Any PostgreSQL database related questions""",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The user's query to send to the Postgres agent"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "general_response",
            "description": """Use this when the query doesn't require routing to a specific agent.
For example: general greetings, explanations about monitoring concepts, or clarification questions.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "response": {"type": "string", "description": "The response to give to the user"}
                },
                "required": ["response"]
            }
        }
    }
]


async def call_grafana_agent(query: str, conversation_history: List[dict]) -> dict:
    """Forward request to Grafana agent"""
    async with httpx.AsyncClient() as http_client:
        try:
            response = await http_client.post(
                f"{GRAFANA_AGENT_URL}/chat",
                json={"message": query, "conversation_history": conversation_history},
                timeout=60.0
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"response": f"Error connecting to Grafana agent: {str(e)}", "data": None}


async def call_prometheus_agent(query: str, conversation_history: List[dict]) -> dict:
    """Forward request to Prometheus agent"""
    async with httpx.AsyncClient() as http_client:
        try:
            response = await http_client.post(
                f"{PROMETHEUS_AGENT_URL}/chat",
                json={"message": query, "conversation_history": conversation_history},
                timeout=60.0
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"response": f"Error connecting to Prometheus agent: {str(e)}", "data": None}


async def call_kubernetes_agent(query: str, conversation_history: List[dict]) -> dict:
    """Forward request to Kubernetes agent"""
    async with httpx.AsyncClient() as http_client:
        try:
            response = await http_client.post(
                f"{KUBERNETES_AGENT_URL}/chat",
                json={"message": query, "conversation_history": conversation_history},
                timeout=60.0
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"response": f"Error connecting to Kubernetes agent: {str(e)}", "data": None}


async def call_loki_agent(query: str, conversation_history: List[dict]) -> dict:
    """Forward request to Loki agent"""
    async with httpx.AsyncClient() as http_client:
        try:
            response = await http_client.post(
                f"{LOKI_AGENT_URL}/chat",
                json={"message": query, "conversation_history": conversation_history},
                timeout=60.0
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"response": f"Error connecting to Loki agent: {str(e)}", "data": None}


async def call_postgres_agent(query: str, conversation_history: List[dict]) -> dict:
    """Forward request to Postgres agent"""
    async with httpx.AsyncClient() as http_client:
        try:
            response = await http_client.post(
                f"{POSTGRES_AGENT_URL}/chat",
                json={"message": query, "conversation_history": conversation_history},
                timeout=60.0
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"response": f"Error connecting to Postgres agent: {str(e)}", "data": None}


async def route_directly(agent: str, query: str, conversation_history: List[dict]) -> dict:
    """Route directly to a specific agent without AI routing"""
    agent_map = {
        "grafana": call_grafana_agent,
        "prometheus": call_prometheus_agent,
        "kubernetes": call_kubernetes_agent,
        "loki": call_loki_agent,
        "postgres": call_postgres_agent
    }

    agent_func = agent_map.get(agent)
    if not agent_func:
        return {"response": f"Unknown agent: {agent}", "data": None}

    return await agent_func(query, conversation_history)


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Process a chat message and route to appropriate agent"""

    # Handle direct agent routing (user explicitly selected an agent)
    if request.preferred_agent and request.preferred_agent != "auto":
        result = await route_directly(request.preferred_agent, request.message, request.conversation_history)
        return ChatResponse(
            response=result.get("response", "No response"),
            agent_used=request.preferred_agent,
            data=result.get("data")
        )

    # AI-powered routing (existing logic)
    messages = [
        {
            "role": "system",
            "content": """You are an orchestrator for observability and infrastructure tools. Route user requests to the appropriate agent:

1. **Grafana Agent**: Dashboards, Grafana alerts, visualizations, datasources
2. **Prometheus Agent**: Metrics, PromQL queries, scrape targets, Prometheus alerts, time-series data
3. **Kubernetes Agent**: Pods, deployments, services, nodes, namespaces, cluster status, CURRENT pod logs
4. **Loki Agent**: HISTORICAL log queries, log search over time periods, log analysis from past hours/days/weeks
5. **Postgres Agent**: Database queries, schema info, tables, SQL execution, database health, query performance

Guidelines:
- Metrics/data queries → Prometheus
- Dashboards/visualizations → Grafana
- Cluster/pod/deployment queries → Kubernetes
- Current/live pod logs → Kubernetes
- Historical logs (past hours/days) → Loki
- Log search across time periods → Loki
- Database/SQL/table queries → Postgres
- General questions → Respond directly

Important: Use Kubernetes for CURRENT logs, Loki for HISTORICAL logs

You can route to MULTIPLE agents if the query spans different domains."""
        }
    ]

    # Add conversation history
    for msg in request.conversation_history:
        messages.append({"role": msg["role"], "content": msg["content"]})

    # Add current message
    messages.append({"role": "user", "content": request.message})

    # Call OpenAI to determine routing
    response = openai_client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        tools=ROUTING_TOOLS,
        tool_choice="auto"
    )

    agents_used = []
    collected_data = {}
    responses = []

    # Check if we need to route to agents
    if response.choices[0].message.tool_calls:
        tool_calls = response.choices[0].message.tool_calls

        # Separate agent calls from general responses
        agent_tasks = []
        agent_names = []

        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments)

            if tool_name == "route_to_grafana":
                agent_tasks.append(call_grafana_agent(arguments["query"], request.conversation_history))
                agent_names.append("grafana")
            elif tool_name == "route_to_prometheus":
                agent_tasks.append(call_prometheus_agent(arguments["query"], request.conversation_history))
                agent_names.append("prometheus")
            elif tool_name == "route_to_kubernetes":
                agent_tasks.append(call_kubernetes_agent(arguments["query"], request.conversation_history))
                agent_names.append("kubernetes")
            elif tool_name == "route_to_loki":
                agent_tasks.append(call_loki_agent(arguments["query"], request.conversation_history))
                agent_names.append("loki")
            elif tool_name == "route_to_postgres":
                agent_tasks.append(call_postgres_agent(arguments["query"], request.conversation_history))
                agent_names.append("postgres")
            elif tool_name == "general_response":
                responses.append(arguments["response"])
                agents_used.append("orchestrator")

        # Execute all agent calls in parallel
        if agent_tasks:
            agent_responses = await asyncio.gather(*agent_tasks)
            for agent_name, agent_response in zip(agent_names, agent_responses):
                agents_used.append(agent_name)
                resp_text = agent_response.get("response", f"No response from {agent_name} agent")
                responses.append(resp_text)
                if agent_response.get("data"):
                    collected_data[agent_name] = agent_response.get("data")

        # Combine all responses
        final_response = "\n\n---\n\n".join(responses) if len(responses) > 1 else (responses[0] if responses else "")
    else:
        # No tool call, use direct response
        agents_used = ["orchestrator"]
        final_response = response.choices[0].message.content

    return ChatResponse(
        response=final_response,
        agent_used=", ".join(agents_used) if agents_used else None,
        data=collected_data if collected_data else None
    )


@app.get("/health")
async def health():
    """Health check endpoint"""
    return {"status": "healthy", "agent": "orchestrator"}


@app.get("/agents")
async def list_agents():
    """List available agents with detailed health metrics"""
    agents = {}
    agent_urls = {
        "grafana": GRAFANA_AGENT_URL,
        "prometheus": PROMETHEUS_AGENT_URL,
        "kubernetes": KUBERNETES_AGENT_URL,
        "loki": LOKI_AGENT_URL,
        "postgres": POSTGRES_AGENT_URL
    }

    async with httpx.AsyncClient(timeout=5.0) as http_client:
        for name, url in agent_urls.items():
            try:
                start_time = time.time()
                resp = await http_client.get(f"{url}/health")
                response_time = (time.time() - start_time) * 1000  # Convert to milliseconds

                agents[name] = {
                    "status": "healthy" if resp.status_code == 200 else "error",
                    "response_time_ms": round(response_time, 2),
                    "url": url,
                    "last_check": datetime.now().isoformat()
                }
            except Exception as e:
                agents[name] = {
                    "status": "offline",
                    "error": str(e),
                    "url": url,
                    "last_check": datetime.now().isoformat()
                }

    return agents


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
