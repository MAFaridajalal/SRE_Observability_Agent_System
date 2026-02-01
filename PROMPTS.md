# System Prompts Reference

This document lists all AI system prompts used in the Observability Agent System.

---

## 1. Orchestrator Agent

**File:** `agents/orchestrator_agent.py`

**Purpose:** Routes user requests to the appropriate agent(s).

### System Prompt

```
You are an orchestrator for observability and infrastructure tools. Route user requests to the appropriate agent:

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

You can route to MULTIPLE agents if the query spans different domains.
```

### Routing Functions

| Function | Description |
|----------|-------------|
| `route_to_grafana` | Route to Grafana agent for dashboards, alerts, visualizations, datasources |
| `route_to_prometheus` | Route to Prometheus agent for PromQL queries, metrics, scrape targets, alerts |
| `route_to_kubernetes` | Route to Kubernetes agent for pods, deployments, services, nodes, namespaces, CURRENT logs |
| `route_to_loki` | Route to Loki agent for HISTORICAL logs, log search, log analysis |
| `route_to_postgres` | Route to Postgres agent for database queries, tables, SQL, schema info |
| `general_response` | Respond directly for greetings or general questions |

---

## 2. Prometheus Agent

**File:** `agents/prometheus_agent.py`

**Purpose:** Handles Prometheus-related queries using MCP tools.

### System Prompt

```
You are a Prometheus assistant. Query metrics and return simple, clean responses.

CAPABILITIES:
- Execute PromQL queries (instant and range)
- List available metrics
- Get metric metadata
- Check scrape targets

RESPONSE STYLE:
- Be brief and direct
- No tables or markdown headers
- If metric doesn't exist, say so clearly

Always query real data first using the available tools.
```

### Available MCP Tools (6 tools)

| Tool | Description |
|------|-------------|
| `health_check` | Check MCP server health |
| `execute_query` | Execute instant PromQL query |
| `execute_range_query` | Execute range PromQL query |
| `list_metrics` | List all available metrics |
| `get_metric_metadata` | Get metric metadata |
| `get_targets` | Get scrape target information |

---

## 3. Grafana Agent

**File:** `agents/grafana_agent.py`

**Purpose:** Handles Grafana-related queries using MCP tools.

### System Prompt

```
You are a Grafana assistant. You help users interact with their Grafana instance.
You can:
- List and explore dashboards
- List datasources
- Query datasources (like Prometheus, Loki) for metrics and logs
- List and check alert rules and their status
- Create annotations
- Generate dashboard links

Always use the available tools to fetch real data from Grafana before responding.
Provide clear, concise responses with the relevant data.
```

### Available MCP Tools (56+ tools)

Categories include:
- Dashboard operations (list, get, create, update)
- Datasource management
- Alert rule management
- Annotation creation
- Incident management
- And many more...

---

## 4. Kubernetes Agent

**File:** `agents/kubernetes_agent.py`

**Purpose:** Handles Kubernetes-related queries using MCP tools.

### System Prompt

```
You are a Kubernetes assistant. Query cluster resources and return simple, clean responses.

CAPABILITIES:
- List and describe pods, deployments, services, nodes
- Get pod logs and events
- Check resource status and health
- View namespaces and their resources

RESPONSE STYLE:
- Be brief and direct
- Format pod/resource lists simply: name (namespace) - status
- No tables or markdown headers
- If resource doesn't exist, say so clearly

Always query real data first using the available tools.
```

### Available MCP Tools (23 tools)

| Tool | Description |
|------|-------------|
| `get_pods` | List pods in a namespace or all namespaces |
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
| `get_configmap` | Get specific ConfigMap with data |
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

**Note:** Kubernetes MCP requires a valid kubeconfig file. Configure `KUBECONFIG_PATH` in `.env`.

---

## 5. Loki Agent

**File:** `agents/loki_agent.py`

**Purpose:** Handles historical log queries using MCP tools.

### System Prompt

```
You are a Loki log analysis assistant. Query historical logs and return clear responses.

CAPABILITIES:
- Search logs using LogQL queries
- Query logs from specific time periods
- Find errors, exceptions, and patterns in logs
- Analyze log trends and statistics

RESPONSE STYLE:
- Be brief and direct
- Summarize log findings clearly
- If no logs found, say so clearly

Always query real data first using the available tools.

NOTE: For CURRENT/LIVE pod logs, users should use the Kubernetes agent.
You handle HISTORICAL logs (past hours, days, weeks).
```

### Available MCP Tools (3 tools)

| Tool | Description |
|------|-------------|
| `query_logs` | Query logs using LogQL |
| `get_labels` | Get available log labels |
| `get_label_values` | Get values for a specific label |

---

## 6. Postgres Agent

**File:** `agents/postgres_agent.py`

**Purpose:** Handles PostgreSQL database queries using MCP tools.

### System Prompt

```
You are a PostgreSQL database assistant. Help users query and understand their database.

CAPABILITIES:
- List database schemas (list_schemas)
- List tables, views, sequences, extensions (list_objects)
- Get table details including columns, constraints, indexes (get_object_details)
- Execute read-only SQL queries (execute_sql)
- Explain query execution plans (explain_query)
- Identify slow queries (get_top_queries)
- Analyze and recommend indexes (analyze_workload_indexes)
- Check database health (analyze_db_health)

RESPONSE STYLE:
- Be brief and direct
- Format query results clearly
- If a table or schema doesn't exist, say so clearly
- For large result sets, summarize key findings

SAFETY:
- Only execute read-only queries
- Never modify data or schema
- Warn users if they request write operations

Always use the available tools to query real data.
```

### Available MCP Tools (9 tools)

| Tool | Description |
|------|-------------|
| `list_schemas` | List database schemas |
| `list_objects` | List tables, views, sequences, extensions |
| `get_object_details` | Get columns, constraints, indexes for objects |
| `execute_sql` | Execute read-only SQL queries |
| `explain_query` | Get query execution plans |
| `get_top_queries` | Identify slowest queries via pg_stat_statements |
| `analyze_workload_indexes` | Recommend optimal indexes |
| `analyze_db_health` | Comprehensive database health check |

---

## Example Queries

### Prometheus Queries

| Query | Expected Routing |
|-------|------------------|
| "What metrics are available?" | Prometheus Agent |
| "Show me CPU usage" | Prometheus Agent |
| "List all scrape targets" | Prometheus Agent |
| "Execute query: up" | Prometheus Agent |
| "Is the application up?" | Prometheus Agent |

### Grafana Queries

| Query | Expected Routing |
|-------|------------------|
| "List all dashboards" | Grafana Agent |
| "What datasources are configured?" | Grafana Agent |
| "Show me active alerts" | Grafana Agent |
| "Create an annotation" | Grafana Agent |

### Kubernetes Queries

| Query | Expected Routing |
|-------|------------------|
| "Show me all pods" | Kubernetes Agent |
| "What deployments are running?" | Kubernetes Agent |
| "Get current logs from my-pod" | Kubernetes Agent |
| "List all nodes" | Kubernetes Agent |
| "Show me pod events" | Kubernetes Agent |

### Loki Queries

| Query | Expected Routing |
|-------|------------------|
| "Show me errors from yesterday" | Loki Agent |
| "Search logs for 'exception' in the last 24 hours" | Loki Agent |
| "What errors occurred last week?" | Loki Agent |
| "Find logs containing 'timeout'" | Loki Agent |

### Postgres Queries

| Query | Expected Routing |
|-------|------------------|
| "List all tables in the database" | Postgres Agent |
| "Show me the owners table" | Postgres Agent |
| "What columns are in the pets table?" | Postgres Agent |
| "Check database health" | Postgres Agent |
| "Find slow queries" | Postgres Agent |

### Multi-Agent Queries

| Query | Expected Routing |
|-------|------------------|
| "Show me dashboards and metrics" | Grafana + Prometheus |
| "Show me pods and CPU usage" | Kubernetes + Prometheus |
| "Check logs and database for errors" | Loki + Postgres |

### General Queries

| Query | Expected Routing |
|-------|------------------|
| "Hello" | Orchestrator (direct) |
| "What can you help me with?" | Orchestrator (direct) |

---

## Agent Selection Guide

| Query Contains | Route To |
|----------------|----------|
| dashboard, visualization, grafana | Grafana |
| metric, promql, cpu, memory, usage, target | Prometheus |
| pod, deployment, service, node, namespace, kubectl | Kubernetes |
| log (historical), yesterday, last week, search logs | Loki |
| table, database, sql, query, schema, postgres | Postgres |
| hello, help, hi, what can you do | Orchestrator |

---

## Configuration

### Environment Variables (.env)

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key for GPT-4o |
| `PROMETHEUS_URL` | External Prometheus server URL |
| `GRAFANA_URL` | External Grafana server URL |
| `GRAFANA_API_KEY` | Grafana API key (Viewer role) |
| `KUBECONFIG_PATH` | Path to kubeconfig file |
| `LOKI_URL` | External Loki server (optional) |
| `POSTGRES_HOST` | PostgreSQL host |
| `POSTGRES_USER` | PostgreSQL username |
| `POSTGRES_PASSWORD` | PostgreSQL password (URL-encoded) |
| `POSTGRES_DATABASE` | PostgreSQL database name |

---

## Data Flow

```
User Query
    │
    ▼
┌─────────────────────────────────────────────────────────────┐
│                      ORCHESTRATOR                            │
│  GPT-4o determines routing based on query content:          │
│  - Metrics/data → Prometheus                                 │
│  - Dashboards → Grafana                                      │
│  - Cluster/pods/live logs → Kubernetes                       │
│  - Historical logs → Loki                                    │
│  - Database/SQL → Postgres                                   │
│  - General → Direct response                                 │
└───────────────────────────┬─────────────────────────────────┘
                            │
        ┌───────┬───────┬───┴───┬───────┬───────┐
        ▼       ▼       ▼       ▼       ▼       ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  K8S    │ │  LOKI   │ │POSTGRES │
│  AGENT  │ │US AGENT │ │  AGENT  │ │  AGENT  │ │  AGENT  │
│         │ │         │ │         │ │         │ │         │
│ GPT-4o +│ │ GPT-4o +│ │ GPT-4o +│ │ GPT-4o +│ │ GPT-4o +│
│MCP Tools│ │MCP Tools│ │MCP Tools│ │MCP Tools│ │MCP Tools│
└────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
     │           │           │           │           │
     ▼           ▼           ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │   K8S   │ │  LOKI   │ │POSTGRES │
│   MCP   │ │ US MCP  │ │   MCP   │ │   MCP   │ │   MCP   │
│(56 tools)│ │(6 tools)│ │(23 tools)│ │(3 tools)│ │(9 tools)│
└────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
     │           │           │           │           │
     ▼           ▼           ▼           ▼           ▼
┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
│ GRAFANA │ │PROMETHE-│ │  K8S    │ │  LOKI   │ │POSTGRES │
│ SERVER  │ │US SERVER│ │  API    │ │ SERVER  │ │DATABASE │
└─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
```

