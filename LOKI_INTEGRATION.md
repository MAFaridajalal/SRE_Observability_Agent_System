# Loki Integration

This document covers Loki-specific configuration for historical log aggregation.

## Overview

Loki provides historical log aggregation with 7-day retention, enabling queries like:
- "Show me errors from 3 days ago"
- "Search logs for 'exception' in the last 24 hours"
- "What errors occurred last week?"

## Architecture

```
Promtail (Log Collector) → Loki (3100) ← Loki MCP (3103) ← Loki Agent (8004)
       ↑                        ↑
Container Logs          7-day retention
```

## Components

| Component | Port | Purpose |
|-----------|------|---------|
| Loki | 3100 | Log aggregation backend |
| Promtail | - | Collects container logs |
| Loki MCP | 3103 | MCP server with 3 tools |
| Loki Agent | 8004 | AI-powered log analysis |

## Configuration

### Log Retention

Default: **7 days** (168 hours)

To change, edit `config/loki-config.yaml`:
```yaml
limits_config:
  retention_period: 336h  # 14 days
```

### External Loki Server

To use an external Loki server instead of the local container:

```bash
# In .env
LOKI_URL=http://your-external-loki:3100
```

## LogQL Quick Reference

### Basic Queries
```
{container="orchestrator"}                    # All logs from container
{namespace="default",app="api"}               # Multiple labels
{container="nginx"} |~ "error"                # Contains "error"
{app="api"} |~ "(?i)error|exception"          # Case-insensitive
```

### Time-Based
```
{app="nginx"}[5m]                             # Last 5 minutes
{app="nginx"}[1h]                             # Last 1 hour
{app="nginx"}[24h]                            # Last 24 hours
```

### Aggregations
```
count_over_time({app="nginx"}[1h])            # Count in last hour
rate({app="nginx"}[5m])                       # Rate per second
```

## MCP Tools

| Tool | Description |
|------|-------------|
| `query_logs` | Query logs using LogQL |
| `get_labels` | Get available log labels |
| `get_label_values` | Get values for a label |

## Verification

```bash
# Check Loki is ready
curl http://localhost:3100/ready

# List available labels
curl http://localhost:3100/loki/api/v1/labels

# Query recent logs
curl 'http://localhost:3100/loki/api/v1/query?query={job="docker"}&limit=10'
```

## Troubleshooting

### No Logs Appearing

```bash
# Check Promtail
docker logs promtail --tail 50

# Verify Docker socket mount
docker inspect promtail | grep Mounts
```

### MCP Connection Fails

```bash
# Check Loki MCP logs
docker logs loki-mcp --tail 50

# Verify Loki URL
docker exec loki-mcp env | grep LOKI_URL
```

## Important Notes

- **Loki**: For HISTORICAL logs (past hours/days/weeks)
- **Kubernetes**: For CURRENT/LIVE pod logs

The orchestrator automatically routes to the correct agent based on the query.

---

*See [ARCHITECTURE.md](ARCHITECTURE.md) for complete system documentation.*
