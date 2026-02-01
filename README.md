# Observability Agent System

An AI-powered multi-agent system for querying observability infrastructure using natural language.

**Ask questions like:**
- "Show me all pods in the cluster"
- "What's the CPU usage?"
- "Find errors from yesterday"
- "List all dashboards"

The system intelligently routes your questions to specialized agents that connect to Prometheus, Grafana, Kubernetes, Loki, and PostgreSQL.

---

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_USERNAME/observability-agent-system.git
cd observability-agent-system

# 2. Copy and configure environment
cp .env.example .env
# Edit .env with your API keys and service URLs

# 3. Start everything
docker-compose up -d --build

# 4. Open the app
open http://localhost:3001
```

For detailed setup instructions, see **[SETUP_GUIDE.md](SETUP_GUIDE.md)**.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND (Port 3001)                            │
│                         Chat UI + Agent Selection                            │
└────────────────────────────────────┬────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ORCHESTRATOR (Port 8000)                           │
│                    Routes requests using GPT-4o function calling             │
└─────┬─────────┬─────────┬─────────┬─────────┬───────────────────────────────┘
      │         │         │         │         │
      ▼         ▼         ▼         ▼         ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  KUBE-  │ │  LOKI   │ │POSTGRES │
│  AGENT  │ │US AGENT │ │ RNETES  │ │  AGENT  │ │  AGENT  │
│ (8001)  │ │ (8002)  │ │  AGENT  │ │ (8004)  │ │ (8005)  │
│         │ │         │ │ (8003)  │ │         │ │         │
└────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
     │           │           │           │           │
     ▼           ▼           ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  KUBE-  │ │  LOKI   │ │POSTGRES │
│   MCP   │ │US MCP   │ │ RNETES  │ │   MCP   │ │   MCP   │
│ (3101)  │ │ (3110)  │ │   MCP   │ │ (3103)  │ │ (3104)  │
│56+ tools│ │ 6 tools │ │ (3102)  │ │ 3 tools │ │ 9 tools │
│         │ │         │ │23 tools │ │         │ │         │
└────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
     │           │           │           │           │
     ▼           ▼           ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  K8S    │ │  LOKI   │ │POSTGRES │
│ SERVER  │ │US SERVER│ │  API    │ │ SERVER  │ │DATABASE │
│(External)│ │(External)│ │(via     │ │(Local/  │ │ (Azure) │
│         │ │         │ │kubeconfig)│ │External)│ │         │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
```

## Components

| Component | Port | Description |
|-----------|------|-------------|
| Frontend | 3001 | Chat UI with agent selection |
| Orchestrator | 8000 | AI-powered request routing |
| Grafana Agent | 8001 | Dashboards, alerts, visualizations |
| Prometheus Agent | 8002 | Metrics, PromQL queries |
| Kubernetes Agent | 8003 | Pods, deployments, cluster status |
| Loki Agent | 8004 | Historical log queries |
| Postgres Agent | 8005 | Database queries, schema info |
| Grafana MCP | 3101 | MCP server for Grafana API |
| Prometheus MCP | 3110 | MCP server for Prometheus API |
| Kubernetes MCP | 3102 | MCP server for Kubernetes API |
| Loki MCP | 3103 | MCP server for Loki API |
| Postgres MCP | 3104 | MCP server for PostgreSQL |

## Quick Start

```bash
# 1. Configure environment
# Edit .env with your API keys and external service URLs

# 2. Start all services
docker-compose up -d

# 3. Open browser
open http://localhost:3001
```

## Configuration

All configuration is centralized in `.env`:

```bash
# =============================================================================
# API KEYS (Required)
# =============================================================================
OPENAI_API_KEY=sk-your-openai-api-key

# =============================================================================
# EXTERNAL SERVICES - UPDATE THESE WHEN REDEPLOYING
# =============================================================================
# Prometheus Server
PROMETHEUS_URL=http://your-prometheus:9090

# Grafana Server
GRAFANA_URL=http://your-grafana:3000
GRAFANA_API_KEY=your-grafana-api-key

# Kubernetes Configuration (path to kubeconfig file)
KUBECONFIG_PATH=~/.kube/config

# PostgreSQL Database (Azure)
POSTGRES_HOST=your-server.postgres.database.azure.com
POSTGRES_PORT=5432
POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password_url_encoded  # URL-encode special chars
POSTGRES_DATABASE=postgres
```

## Agent Routing

The orchestrator intelligently routes queries to the appropriate agent:

| Query Type | Routes To |
|------------|-----------|
| Metrics, PromQL, CPU/memory usage | Prometheus Agent |
| Dashboards, visualizations, Grafana alerts | Grafana Agent |
| Pods, deployments, services, current logs | Kubernetes Agent |
| Historical logs, log search, log analysis | Loki Agent |
| Database queries, tables, SQL, schema | Postgres Agent |
| General questions | Direct response |

You can also manually select an agent from the dropdown in the UI.

## Example Queries

**Prometheus:**
- "What metrics are available?"
- "Show me CPU usage"
- "List all scrape targets"

**Grafana:**
- "List all dashboards"
- "What datasources are configured?"
- "Show me active alerts"

**Kubernetes:**
- "Show me all pods"
- "What deployments are running?"
- "Get logs from my-pod"

**Loki:**
- "Show me errors from yesterday"
- "Search logs for 'exception' in the last 24 hours"

**Postgres:**
- "List all tables"
- "Show me the owners table"
- "Check database health"

## Health Checks

```bash
# All agents status
curl http://localhost:8000/agents

# Individual services
curl http://localhost:8000/health   # Orchestrator
curl http://localhost:8001/health   # Grafana Agent
curl http://localhost:8002/health   # Prometheus Agent
curl http://localhost:8003/health   # Kubernetes Agent
curl http://localhost:8004/health   # Loki Agent
curl http://localhost:8005/health   # Postgres Agent
```

## Folder Structure

```
observability-agent-system/
├── agents/                          # AI Agents (Python)
│   ├── orchestrator_agent.py        #   Request routing
│   ├── grafana_agent.py             #   Grafana queries
│   ├── prometheus_agent.py          #   Prometheus queries
│   ├── kubernetes_agent.py          #   Kubernetes queries
│   ├── loki_agent.py                #   Log queries
│   └── postgres_agent.py            #   Database queries
│
├── mcp-servers/                     # Custom MCP Servers
│   ├── kubernetes-mcp/              #   K8s MCP (23 tools)
│   └── loki-mcp/                    #   Loki MCP (3 tools)
│
├── shared/                          # Shared Code
│   └── mcp_client.py                #   MCP client (SSE)
│
├── frontend/                        # Web UI
│   ├── server.py                    #   FastAPI server
│   └── index.html                   #   Chat interface
│
├── config/                          # Configuration
│   ├── loki-config.yaml             #   Loki config
│   └── promtail-config.yaml         #   Log collector
│
├── Dockerfile.*                     # Container builds
├── docker-compose.yml               # Container orchestration
└── .env                             # Configuration (edit this!)
```

## Documentation

| Document | Description |
|----------|-------------|
| [SETUP_GUIDE.md](SETUP_GUIDE.md) | Step-by-step local setup instructions |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Technical architecture details |
| [PROMPTS.md](PROMPTS.md) | AI system prompts reference |

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Agent shows "offline" | Check MCP server logs: `docker-compose logs <mcp-name>` |
| Kubernetes agent fails | Verify kubeconfig: `KUBECONFIG_PATH` in `.env` |
| Database connection fails | URL-encode special chars in password (@ = %40) |
| No tools available | MCP server may still be starting - wait 30 seconds |


