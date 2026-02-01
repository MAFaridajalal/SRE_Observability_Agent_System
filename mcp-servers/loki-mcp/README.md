# Loki MCP Server

Model Context Protocol (MCP) server for querying historical logs from Grafana Loki.

## Overview

This custom-built MCP server provides comprehensive access to historical application logs stored in Grafana Loki. It enables AI agents to query, search, and analyze logs across any time period with powerful LogQL queries.

## Features

- **10 Tools** for comprehensive log analysis
- **Time-range queries** (hours, days, weeks, months back)
- **LogQL support** for advanced filtering and aggregation
- **Full-text search** across all logs
- **Kubernetes-aware** log queries
- **SSE transport** for real-time communication
- **Error log detection** with pattern matching

## Available Tools (10 total)

### Core Query Tools (3 tools)
- `query_logs` - Query logs using LogQL with time ranges
- `query_range_logs` - Query logs over time range with aggregations
- `tail_logs` - Get recent logs (tail) from a log stream

### Discovery Tools (2 tools)
- `get_log_labels` - List all available log labels
- `get_label_values` - Get all values for a specific label

### Search & Analysis (3 tools)
- `search_logs` - Full-text search in logs with filters
- `get_log_stats` - Get log statistics over time range
- `query_error_logs` - Find error logs across all sources

### Kubernetes Integration (2 tools)
- `query_logs_by_pod` - Query logs for specific Kubernetes pod
- `get_log_context` - Get surrounding log context for a timestamp

## Architecture

```
┌─────────────────────────────────────┐
│   AI Agent (via MCP Client)        │
└─────────────┬───────────────────────┘
              │ SSE Transport
              ▼
┌─────────────────────────────────────┐
│   Loki MCP Server (Port 3103)      │
│   - 10 log query tools              │
│   - LogQL support                   │
│   - Time range parsing              │
└─────────────┬───────────────────────┘
              │ HTTP API
              ▼
┌─────────────────────────────────────┐
│   Grafana Loki (Port 3100)         │
│   - Log aggregation                 │
│   - 7-day retention                 │
└─────────────┬───────────────────────┘
              │ Receives logs from
              ▼
┌─────────────────────────────────────┐
│   Promtail (Log Collector)         │
│   - Docker container logs           │
│   - Kubernetes pod logs             │
└─────────────────────────────────────┘
```

## LogQL Basics

### Label Selectors
```
{app="nginx"}                          # Single label
{namespace="default",pod="api-server"} # Multiple labels
{job="kubernetes-pods"}                # All Kubernetes pods
```

### Text Filters
```
{app="nginx"} |~ "error"              # Contains "error"
{app="nginx"} |~ "(?i)error"          # Case-insensitive
{app="nginx"} |~ "error|exception"    # Multiple patterns
{app="nginx"} != "healthcheck"        # Exclude text
```

### Aggregations
```
sum(count_over_time({app="nginx"}[5m]))     # Count logs
rate({app="nginx"}[5m])                     # Log rate
sum by(level)(count_over_time({job="app"}[1h])) # Group by level
```

## Time Format

### Relative Times (Recommended)
```
"1h"   - 1 hour ago
"24h"  - 24 hours ago
"7d"   - 7 days ago
"30d"  - 30 days ago
```

### Absolute Times
```
"2026-01-29T10:00:00Z"  # RFC3339 format
```

## Tool Examples

### 1. Query Recent Logs
```json
{
  "name": "query_logs",
  "arguments": {
    "query": "{namespace=\"default\"}",
    "limit": 100,
    "start": "1h"
  }
}
```

### 2. Search for Errors
```json
{
  "name": "search_logs",
  "arguments": {
    "search_text": "database connection failed",
    "labels": {"namespace": "production"},
    "start": "24h",
    "limit": 50
  }
}
```

### 3. Query Pod Logs
```json
{
  "name": "query_logs_by_pod",
  "arguments": {
    "pod_name": "api-server-abc123",
    "namespace": "default",
    "start": "1h",
    "limit": 200
  }
}
```

### 4. Find All Errors
```json
{
  "name": "query_error_logs",
  "arguments": {
    "start": "24h",
    "labels": {"namespace": "production"},
    "limit": 100
  }
}
```

### 5. Get Log Statistics
```json
{
  "name": "get_log_stats",
  "arguments": {
    "query": "{app=\"nginx\"}",
    "start": "7d"
  }
}
```

### 6. Tail Recent Logs
```json
{
  "name": "tail_logs",
  "arguments": {
    "query": "{namespace=\"default\",pod=\"api-server\"}",
    "limit": 50
  }
}
```

## Configuration

### Environment Variables

- `LOKI_URL` - Loki server URL (default: `http://localhost:3100`)
- `PORT` - Server port (default: `3103`)

### Loki Configuration

Default retention: **7 days**
Max query range: **30 days**
Ingestion rate limit: **10 MB/s**

Edit [config/loki-config.yaml](../../config/loki-config.yaml) to adjust:
```yaml
limits_config:
  retention_period: 168h  # 7 days
  max_query_length: 721h  # 30 days
```

### Promtail Configuration

Collects logs from:
- Docker containers (via Docker socket)
- Kubernetes pods (if running in K8s)

Auto-adds labels:
- `container`, `image`, `stream` (from Docker)
- `namespace`, `pod`, `container`, `app`, `node` (from Kubernetes)

## Deployment

### Docker Compose

Already included in main [docker-compose.yml](../../docker-compose.yml):

```bash
# Start entire stack
docker-compose up -d

# Or just Loki components
docker-compose up -d loki promtail loki-mcp loki-agent
```

### Standalone

```bash
# Build
cd mcp-servers/loki-mcp
docker build -t loki-mcp:latest .

# Run
docker run -p 3103:3103 \
  -e LOKI_URL=http://loki:3100 \
  loki-mcp:latest
```

## API Endpoints

### Health Check
```bash
GET /health

Response:
{
  "status": "healthy",
  "loki": "connected"
}
```

### SSE Endpoint
```bash
GET /sse
# MCP SSE transport endpoint
```

### Messages Endpoint
```bash
POST /messages/*
# MCP message handling
```

## Common Use Cases

### 1. Crash Investigation
```
Query error logs from last 24h → find crash timestamp → get log context
```

### 2. Pattern Detection
```
Search for specific error message → analyze frequency → identify trends
```

### 3. Pod Debugging
```
Query logs by pod name → filter by time range → analyze behavior
```

### 4. Security Audit
```
Search for authentication failures → check access patterns → review timestamps
```

### 5. Performance Analysis
```
Query slow request logs → aggregate by endpoint → identify bottlenecks
```

## Integration with Kubernetes MCP

| Feature | Kubernetes MCP | Loki MCP |
|---------|---------------|----------|
| **Log Type** | Current/Previous logs | Historical logs (any time range) |
| **Time Range** | Last pod instance only | Hours/days/weeks back |
| **Search** | No search | Full-text search |
| **Aggregation** | No | Yes (LogQL) |
| **Best For** | Live debugging | Historical analysis |

**Recommendation**: Use both together:
- Kubernetes MCP for current pod status and live logs
- Loki MCP for historical log analysis and trends

## Troubleshooting

### Loki Not Ready
```bash
# Check Loki status
curl http://localhost:3100/ready

# Check Loki logs
docker logs loki

# Verify configuration
docker exec loki cat /etc/loki/loki-config.yaml
```

### No Logs Appearing
```bash
# Check Promtail is running
docker ps | grep promtail

# Check Promtail logs
docker logs promtail

# Verify log collection
curl http://localhost:3100/loki/api/v1/labels
```

### Query Returns Empty
```bash
# List available labels
curl http://localhost:3100/loki/api/v1/labels

# Check label values
curl http://localhost:3100/loki/api/v1/label/container/values

# Test direct query
curl 'http://localhost:3100/loki/api/v1/query?query={job="docker"}'
```

### MCP Server Connection Issues
```bash
# Test health endpoint
curl http://localhost:3103/health

# Check MCP server logs
docker logs loki-mcp

# Verify Loki URL
docker exec loki-mcp env | grep LOKI_URL
```

## Performance Considerations

- **Retention**: 7 days default (168h)
- **Query Range**: Max 30 days
- **Limit**: Default 100 entries per query
- **Label Cardinality**: Keep label values low for performance
- **Time Ranges**: Shorter ranges = faster queries

## Security

### Read-Only Operations
All tools are **strictly read-only**. No log deletion or modification possible.

### No Log Modification
- Cannot delete logs
- Cannot modify log entries
- Cannot change Loki configuration

### Label Exposure
All log labels are exposed, including potentially sensitive data. Ensure proper network segmentation.

## Dependencies

- `mcp>=1.0.0` - Model Context Protocol SDK
- `httpx>=0.24.0` - HTTP client for Loki API
- `starlette>=0.27.0` - Web framework
- `uvicorn>=0.22.0` - ASGI server
- `python-dateutil>=2.8.2` - Date parsing

## License

Part of the Observability Agent System.

## Further Reading

- [Grafana Loki Documentation](https://grafana.com/docs/loki/latest/)
- [LogQL Documentation](https://grafana.com/docs/loki/latest/logql/)
- [Promtail Configuration](https://grafana.com/docs/loki/latest/clients/promtail/configuration/)
