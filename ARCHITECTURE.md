# Observability Agent System - Technical Architecture

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [System Architecture](#system-architecture)
3. [Component Details](#component-details)
4. [Configuration Reference](#configuration-reference)
5. [Data Flow](#data-flow)
6. [Deployment](#deployment)
7. [Operations Guide](#operations-guide)

---

## Executive Summary

### What Is This System?

The **AI-Powered Observability Assistant** is an intelligent conversational interface that enables users to interact with monitoring infrastructure (Grafana, Prometheus, Kubernetes, Loki, PostgreSQL) using natural language queries.

### Key Features

| Feature | Description |
|---------|-------------|
| **Natural Language Queries** | Ask "Show me CPU usage" instead of writing PromQL |
| **MCP Integration** | Uses Model Context Protocol for standardized tool access |
| **Multi-Agent Architecture** | 5 specialized agents for different domains |
| **Dynamic Tool Discovery** | Tools fetched from MCP servers at runtime |
| **Intelligent Routing** | Auto-routes queries to relevant agents |
| **Manual Agent Selection** | Override auto-routing via UI dropdown |

### Technology Stack

```
Frontend:     FastAPI + HTML/CSS/JavaScript
Backend:      Python 3.11 + FastAPI + OpenAI GPT-4o
Protocol:     MCP (Model Context Protocol) via SSE transport
Container:    Docker + Docker Compose
External:     Grafana + Prometheus + Kubernetes + Loki + PostgreSQL
```

---

## System Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              FRONTEND                                        │
│                            (Port 3001)                                       │
│                    Chat UI + Agent Selection Dropdown                        │
└────────────────────────────────┬────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           ORCHESTRATOR                                       │
│                            (Port 8000)                                       │
│                                                                              │
│    Routes requests to appropriate agent(s) using GPT-4o function calling    │
│    Modes: "auto" (AI routing) or direct agent selection                     │
└─────┬─────────┬─────────┬─────────┬─────────┬───────────────────────────────┘
      │         │         │         │         │
      ▼         ▼         ▼         ▼         ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  KUBE-  │ │  LOKI   │ │POSTGRES │
│  AGENT  │ │US AGENT │ │ RNETES  │ │  AGENT  │ │  AGENT  │
│ (8001)  │ │ (8002)  │ │  AGENT  │ │ (8004)  │ │ (8005)  │
│         │ │         │ │ (8003)  │ │         │ │         │
│ GPT-4o +│ │ GPT-4o +│ │ GPT-4o +│ │ GPT-4o +│ │ GPT-4o +│
│MCP Tools│ │MCP Tools│ │MCP Tools│ │MCP Tools│ │MCP Tools│
└────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
     │           │           │           │           │
     ▼           ▼           ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │   K8S   │ │  LOKI   │ │POSTGRES │
│   MCP   │ │ US MCP  │ │   MCP   │ │   MCP   │ │   MCP   │
│ (3101)  │ │ (3110)  │ │ (3102)  │ │ (3103)  │ │ (3104)  │
│56+ tools│ │ 6 tools │ │23 tools │ │ 3 tools │ │ 9 tools │
└────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
     │           │           │           │           │
     ▼           ▼           ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  K8S    │ │  LOKI   │ │POSTGRES │
│ SERVER  │ │US SERVER│ │  API    │ │ SERVER  │ │DATABASE │
│(External)│ │(External)│ │(via    │ │(Local/  │ │ (Azure) │
│         │ │         │ │kubeconfig)│ │External)│ │         │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
```

### Component Summary

| Component | Port | Purpose |
|-----------|------|---------|
| Frontend | 3001 | Web UI for chat interface with agent selection |
| Orchestrator | 8000 | Routes requests to appropriate agent |
| Grafana Agent | 8001 | AI agent for Grafana queries |
| Prometheus Agent | 8002 | AI agent for Prometheus queries |
| Kubernetes Agent | 8003 | AI agent for Kubernetes queries |
| Loki Agent | 8004 | AI agent for log queries |
| Postgres Agent | 8005 | AI agent for database queries |
| Grafana MCP | 3101 | MCP server for Grafana API |
| Prometheus MCP | 3110 | MCP server for Prometheus API |
| Kubernetes MCP | 3102 | MCP server for Kubernetes API |
| Loki MCP | 3103 | MCP server for Loki API |
| Postgres MCP | 3104 | MCP server for PostgreSQL |
| Loki | 3100 | Log aggregation backend |
| Promtail | - | Log collector (sends to Loki) |

---

## Component Details

### 1. MCP Servers

MCP (Model Context Protocol) servers provide a standardized interface for AI agents to access external tools.

#### Prometheus MCP Server

**Image:** `ghcr.io/pab1it0/prometheus-mcp-server:latest`

**Tools Exposed (6 tools):**
| Tool | Description |
|------|-------------|
| `health_check` | Check MCP server health |
| `execute_query` | Execute instant PromQL query |
| `execute_range_query` | Execute range PromQL query |
| `list_metrics` | List all available metrics |
| `get_metric_metadata` | Get metric metadata |
| `get_targets` | Get scrape target information |

#### Grafana MCP Server

**Image:** `mcp/grafana:latest`

**Tools Exposed (56+ tools):**
- Dashboard operations (list, get, create, update)
- Datasource management
- Alert rule management
- Annotation creation
- Incident management
- And many more...

#### Kubernetes MCP Server

**Custom built** - `mcp-servers/kubernetes-mcp/`

**Configuration:** Requires kubeconfig file mounted at `/root/.kube/config`

**Tools Exposed (23 tools):**
| Tool | Description |
|------|-------------|
| `get_pods` | List pods in a namespace |
| `get_pod` | Get details of a specific pod |
| `get_pod_logs` | Get logs from a pod |
| `get_pod_detailed` | Get detailed pod info with conditions |
| `get_pod_previous_logs` | Get logs from previous instance |
| `get_deployments` | List deployments |
| `get_services` | List services |
| `get_nodes` | List cluster nodes |
| `get_namespaces` | List namespaces |
| `get_events` | Get recent events |
| `get_configmaps` | List ConfigMaps |
| `get_configmap` | Get specific ConfigMap |
| `get_secrets` | List Secrets (metadata only) |
| `get_persistent_volumes` | List PVs |
| `get_persistent_volume_claims` | List PVCs |
| `get_ingresses` | List Ingresses |
| `get_statefulsets` | List StatefulSets |
| `get_daemonsets` | List DaemonSets |
| `get_jobs` | List Jobs |
| `get_cronjobs` | List CronJobs |
| `get_resource_quotas` | List Resource Quotas |
| `get_limit_ranges` | List Limit Ranges |
| `get_horizontal_pod_autoscalers` | List HPAs |

#### Loki MCP Server

**Custom built** - `mcp-servers/loki-mcp/`

**Tools Exposed (3 tools):**
| Tool | Description |
|------|-------------|
| `query_logs` | Query logs using LogQL |
| `get_labels` | Get available log labels |
| `get_label_values` | Get values for a specific label |

#### Postgres MCP Server

**Image:** `crystaldba/postgres-mcp:latest`

**Tools Exposed (9 tools):**
| Tool | Description |
|------|-------------|
| `list_schemas` | List database schemas |
| `list_objects` | List tables, views, sequences |
| `get_object_details` | Get columns, constraints, indexes |
| `execute_sql` | Execute read-only SQL queries |
| `explain_query` | Get query execution plans |
| `get_top_queries` | Identify slow queries |
| `analyze_workload_indexes` | Index recommendations |
| `analyze_db_health` | Database health checks |

### 2. Agents

Each agent uses GPT-4o with function calling to interact with its MCP server.

#### Agent Capabilities

| Agent | Domain | Example Queries |
|-------|--------|-----------------|
| **Grafana** | Dashboards, visualizations | "List dashboards", "Show alerts" |
| **Prometheus** | Metrics, PromQL | "Show CPU usage", "List metrics" |
| **Kubernetes** | Cluster resources, live logs | "Show pods", "Get pod logs" |
| **Loki** | Historical logs | "Search errors from yesterday" |
| **Postgres** | Database queries | "Show tables", "Query owners" |

### 3. Orchestrator

The orchestrator intelligently routes requests to the appropriate agent(s).

**Routing Logic:**
| Query Type | Routes To |
|------------|-----------|
| Metrics, PromQL | Prometheus Agent |
| Dashboards, visualizations | Grafana Agent |
| Pods, deployments, live logs | Kubernetes Agent |
| Historical logs | Loki Agent |
| Database, SQL, tables | Postgres Agent |
| General questions | Direct response |

**Routing Modes:**
- `auto` - AI-powered routing using GPT-4o function calling
- `grafana`, `prometheus`, `kubernetes`, `loki`, `postgres` - Direct routing to specific agent

---

## Configuration Reference

### Environment Variables (.env)

All configuration is centralized in the `.env` file:

```bash
# =============================================================================
# API KEYS (Required)
# =============================================================================
OPENAI_API_KEY=sk-your-openai-api-key

# =============================================================================
# EXTERNAL SERVICES - UPDATE THESE WHEN REDEPLOYING
# =============================================================================

# Prometheus Server
PROMETHEUS_URL=http://your-prometheus-server:9090

# Grafana Server
GRAFANA_URL=http://your-grafana-server:3000
GRAFANA_API_KEY=your-grafana-api-key

# Loki Server (optional - uses local container if not set)
# LOKI_URL=http://your-loki-server:3100

# Kubernetes Configuration
# Path to your kubeconfig file for connecting to your Kubernetes cluster
KUBECONFIG_PATH=~/.kube/config

# PostgreSQL Database (Azure)
# Note: Special characters in password must be URL-encoded (@ = %40)
POSTGRES_HOST=your-server.postgres.database.azure.com
POSTGRES_PORT=5432
POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password_url_encoded
POSTGRES_DATABASE=postgres

# =============================================================================
# INTERNAL URLS (Usually No Change Needed)
# =============================================================================
# MCP Server URLs (Docker network)
PROMETHEUS_MCP_URL=http://prometheus-mcp:3100
GRAFANA_MCP_URL=http://grafana-mcp:3101
KUBERNETES_MCP_URL=http://kubernetes-mcp:3102
LOKI_MCP_URL=http://loki-mcp:3103
POSTGRES_MCP_URL=http://postgres-mcp:3104

# Agent URLs (Docker network)
GRAFANA_AGENT_URL=http://grafana-agent:8001
PROMETHEUS_AGENT_URL=http://prometheus-agent:8002
KUBERNETES_AGENT_URL=http://kubernetes-agent:8003
LOKI_AGENT_URL=http://loki-agent:8004
POSTGRES_AGENT_URL=http://postgres-agent:8005
```

### Updating External Endpoints

When Azure/external services are redeployed:

1. Edit `.env` file with new URLs
2. Restart services:
   ```bash
   docker-compose down && docker-compose up -d
   ```

---

## Data Flow

### Request Flow

```
1. User enters message in Frontend
   - Optionally selects specific agent from dropdown
              │
              ▼
2. Frontend POSTs to Orchestrator /chat
   - Includes: message, conversation_history, preferred_agent
              │
              ▼
3. Orchestrator routes request:
   - If preferred_agent != "auto": Route directly to that agent
   - If preferred_agent == "auto": Use GPT-4o to determine routing
              │
              ▼
4. Selected Agent(s) process request:
   a. Gets tools from MCP server (dynamically)
   b. Calls GPT-4o with user query + available tools
   c. GPT-4o decides which tool(s) to call
              │
              ▼
5. Agent calls MCP server tool
              │
              ▼
6. MCP server executes external API call
              │
              ▼
7. Response flows back:
   External API → MCP → Agent → Orchestrator → Frontend → User
```

---

## Deployment

### Docker Compose (Local Development)

```bash
# Start all services
docker-compose up -d

# Rebuild and start
docker-compose up -d --build

# Check status
docker-compose ps

# View logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f postgres-agent

# Stop all services
docker-compose down
```

### Services Started

| Service | Container | Port |
|---------|-----------|------|
| Frontend | frontend | 3001 |
| Orchestrator | orchestrator | 8000 |
| Grafana Agent | grafana-agent | 8001 |
| Prometheus Agent | prometheus-agent | 8002 |
| Kubernetes Agent | kubernetes-agent | 8003 |
| Loki Agent | loki-agent | 8004 |
| Postgres Agent | postgres-agent | 8005 |
| Grafana MCP | grafana-mcp | 3101 |
| Prometheus MCP | prometheus-mcp | 3110 |
| Kubernetes MCP | kubernetes-mcp | 3102 |
| Loki MCP | loki-mcp | 3103 |
| Postgres MCP | postgres-mcp | 3104 |
| Loki | loki | 3100 |
| Promtail | promtail | - |

---

## Operations Guide

### Health Checks

```bash
# Check all agents at once
curl http://localhost:8000/agents

# Individual agents
curl http://localhost:8001/health  # Grafana Agent
curl http://localhost:8002/health  # Prometheus Agent
curl http://localhost:8003/health  # Kubernetes Agent
curl http://localhost:8004/health  # Loki Agent
curl http://localhost:8005/health  # Postgres Agent
```

### View Available Tools

```bash
curl http://localhost:8001/tools  # Grafana tools
curl http://localhost:8002/tools  # Prometheus tools
curl http://localhost:8003/tools  # Kubernetes tools
curl http://localhost:8004/tools  # Loki tools
curl http://localhost:8005/tools  # Postgres tools
```

### Troubleshooting

| Issue | Solution |
|-------|----------|
| MCP not connecting | Check MCP logs: `docker-compose logs postgres-mcp` |
| Agent shows 0 tools | MCP server may not be ready; restart agent |
| API errors | Check external URLs in `.env` |
| Database connection fails | Verify connection string and URL-encode password |
| Kubernetes agent fails | Verify `KUBECONFIG_PATH` points to valid kubeconfig |
| "Invalid kube-config file" | Mount kubeconfig: check docker-compose.yml volumes |

---

## File Structure

```
observability-agent-system/
│
├── agents/                              # AI AGENTS (Python FastAPI)
│   ├── orchestrator_agent.py            #   Routes requests to appropriate agent
│   ├── grafana_agent.py                 #   Grafana dashboards, alerts, visualizations
│   ├── prometheus_agent.py              #   Prometheus metrics, PromQL queries
│   ├── kubernetes_agent.py              #   K8s pods, deployments, live logs
│   ├── loki_agent.py                    #   Historical log queries
│   └── postgres_agent.py                #   Database queries, SQL execution
│
├── mcp-servers/                         # CUSTOM MCP SERVERS
│   ├── kubernetes-mcp/                  #   Kubernetes MCP Server (23 tools)
│   │   ├── server.py                    #     Server implementation
│   │   ├── Dockerfile                   #     Container build
│   │   ├── requirements.txt             #     Dependencies
│   │   └── README.md                    #     Documentation
│   └── loki-mcp/                        #   Loki MCP Server (3 tools)
│       ├── server.py                    #     Server implementation
│       ├── Dockerfile                   #     Container build
│       ├── requirements.txt             #     Dependencies
│       └── README.md                    #     Documentation
│
├── shared/                              # SHARED CODE
│   └── mcp_client.py                    #   MCP client wrapper (SSE transport)
│
├── frontend/                            # WEB UI
│   ├── server.py                        #   FastAPI server serving HTML
│   └── index.html                       #   Chat interface with agent dropdown
│
├── config/                              # CONFIGURATION FILES
│   ├── loki-config.yaml                 #   Loki server configuration
│   └── promtail-config.yaml             #   Promtail log collector config
│
├── Dockerfile.orchestrator              # CONTAINER BUILDS
├── Dockerfile.grafana-agent             #
├── Dockerfile.prometheus-agent          #
├── Dockerfile.kubernetes-agent          #
├── Dockerfile.loki-agent                #
├── Dockerfile.postgres-agent            #
├── Dockerfile.frontend                  #
│
├── docker-compose.yml                   # CONTAINER ORCHESTRATION
│                                        #   Defines all services and networking
│
├── .env                                 # CONFIGURATION (EDIT THIS!)
│                                        #   API keys, external URLs
│
├── README.md                            # DOCUMENTATION
├── ARCHITECTURE.md                      #   This file
├── PROMPTS.md                           #   AI system prompts
├── DEPLOYMENT.md                        #   Deployment guide
└── LOKI_INTEGRATION.md                  #   Loki-specific details
```

---

## Quick Reference

### URLs (Local Development)

| Service | URL |
|---------|-----|
| Frontend | http://localhost:3001 |
| Orchestrator | http://localhost:8000 |
| Grafana Agent | http://localhost:8001 |
| Prometheus Agent | http://localhost:8002 |
| Kubernetes Agent | http://localhost:8003 |
| Loki Agent | http://localhost:8004 |
| Postgres Agent | http://localhost:8005 |

### Commands

```bash
# Start
docker-compose up -d

# Stop
docker-compose down

# Rebuild specific service
docker-compose up -d --build postgres-agent orchestrator

# Rebuild all
docker-compose up -d --build

# Logs
docker-compose logs -f postgres-agent

# Status
docker-compose ps
```

---
