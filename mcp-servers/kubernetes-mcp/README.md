# Kubernetes MCP Server

Enhanced Model Context Protocol (MCP) server for Kubernetes cluster observability.

## Overview

This custom-built MCP server provides comprehensive read-only access to Kubernetes cluster resources. It's designed for AI agents to query and analyze Kubernetes clusters safely and efficiently.

## Features

- **23 Tools** covering all major Kubernetes resources
- **Read-only operations** for security
- **SSE transport** for real-time communication
- **In-cluster & local support** (auto-detects configuration)
- **Comprehensive error handling** with detailed messages
- **Health check endpoint** for monitoring

## Available Tools (23 total)

### Pod Operations (5 tools)
- `get_pods` - List pods in namespace(s)
- `get_pod` - Get basic pod details
- `get_pod_detailed` - Get pod with conditions and container states
- `get_pod_logs` - Get current pod logs
- `get_pod_previous_logs` - Get logs from previous pod instance (crash investigation)

### Workload Management (5 tools)
- `get_deployments` - List deployments
- `get_statefulsets` - List stateful sets
- `get_daemonsets` - List daemon sets
- `get_jobs` - List jobs
- `get_cronjobs` - List cron jobs

### Networking (2 tools)
- `get_services` - List services with endpoints
- `get_ingresses` - List ingress rules and routing

### Storage (2 tools)
- `get_persistent_volumes` - List cluster PVs
- `get_persistent_volume_claims` - List PVCs in namespace(s)

### Configuration (3 tools)
- `get_configmaps` - List ConfigMaps
- `get_configmap` - Get specific ConfigMap with data
- `get_secrets` - List secrets metadata (no sensitive data)

### Resource Management (2 tools)
- `get_resource_quotas` - View namespace quotas
- `get_limit_ranges` - View resource limits

### Scaling (1 tool)
- `get_horizontal_pod_autoscalers` - List HPAs and their status

### Cluster Info (3 tools)
- `get_nodes` - List cluster nodes
- `get_namespaces` - List all namespaces
- `get_events` - Get recent cluster events

## Architecture

```
┌─────────────────────────────────────┐
│   AI Agent (via MCP Client)        │
└─────────────┬───────────────────────┘
              │ SSE Transport
              ▼
┌─────────────────────────────────────┐
│   Kubernetes MCP Server (Port 3102) │
│   - 28 read-only tools              │
│   - Health check endpoint           │
│   - Error handling & logging        │
└─────────────┬───────────────────────┘
              │ Kubernetes API
              ▼
┌─────────────────────────────────────┐
│   Kubernetes Cluster                │
│   - In-cluster config (ServiceAcct) │
│   - Or kubeconfig (local dev)       │
└─────────────────────────────────────┘
```

## Deployment

### Docker

```bash
# Build
docker build -t kubernetes-mcp:latest .

# Run (local kubeconfig)
docker run -p 3102:3102 \
  -v ~/.kube/config:/root/.kube/config:ro \
  kubernetes-mcp:latest

# Run (in-cluster)
docker run -p 3102:3102 kubernetes-mcp:latest
```

### Kubernetes

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kubernetes-mcp
  namespace: observability
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kubernetes-mcp-reader
rules:
  - apiGroups: [""]
    resources:
      - pods
      - pods/log
      - services
      - namespaces
      - nodes
      - events
      - configmaps
      - secrets
      - persistentvolumes
      - persistentvolumeclaims
      - resourcequotas
      - limitranges
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources:
      - deployments
      - statefulsets
      - daemonsets
    verbs: ["get", "list"]
  - apiGroups: ["batch"]
    resources:
      - jobs
      - cronjobs
    verbs: ["get", "list"]
  - apiGroups: ["networking.k8s.io"]
    resources:
      - ingresses
    verbs: ["get", "list"]
  - apiGroups: ["autoscaling"]
    resources:
      - horizontalpodautoscalers
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: kubernetes-mcp-reader-binding
subjects:
  - kind: ServiceAccount
    name: kubernetes-mcp
    namespace: observability
roleRef:
  kind: ClusterRole
  name: kubernetes-mcp-reader
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: kubernetes-mcp
  namespace: observability
spec:
  replicas: 1
  selector:
    matchLabels:
      app: kubernetes-mcp
  template:
    metadata:
      labels:
        app: kubernetes-mcp
    spec:
      serviceAccountName: kubernetes-mcp
      containers:
        - name: server
          image: kubernetes-mcp:latest
          ports:
            - containerPort: 3102
          env:
            - name: PORT
              value: "3102"
          livenessProbe:
            httpGet:
              path: /health
              port: 3102
            initialDelaySeconds: 10
            periodSeconds: 30
---
apiVersion: v1
kind: Service
metadata:
  name: kubernetes-mcp
  namespace: observability
spec:
  selector:
    app: kubernetes-mcp
  ports:
    - port: 3102
      targetPort: 3102
```

## Configuration

### Environment Variables

- `PORT` - Server port (default: 3102)

### Kubernetes Configuration

The server automatically detects and uses:
1. **In-cluster config** - ServiceAccount token (when running in Kubernetes)
2. **Kubeconfig** - `~/.kube/config` (for local development)

## API Endpoints

### Health Check
```bash
GET /health

Response:
{
  "status": "healthy",
  "kubernetes": "connected"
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

## Tool Examples

### Get Pods in a Namespace
```json
{
  "name": "get_pods",
  "arguments": {
    "namespace": "default"
  }
}
```

### Get Detailed Pod Information
```json
{
  "name": "get_pod_detailed",
  "arguments": {
    "name": "nginx-deployment-abc123",
    "namespace": "default"
  }
}
```

### Get Previous Logs (Crash Investigation)
```json
{
  "name": "get_pod_previous_logs",
  "arguments": {
    "name": "api-server-xyz789",
    "namespace": "production",
    "container": "api",
    "tail_lines": 200
  }
}
```

### Get All Resources Across Namespaces
```json
{
  "name": "get_deployments",
  "arguments": {
    "namespace": "all"
  }
}
```

## Security

### Read-Only Operations
All tools are **strictly read-only**. No create, update, or delete operations are exposed.

### RBAC Permissions Required
The ServiceAccount needs these permissions:
- `get`, `list` on all resource types
- `get` on `pods/log` subresource
- No `watch`, `create`, `update`, `delete`, or `patch` permissions

### Secret Handling
The `get_secrets` tool only exposes:
- Secret name and namespace
- Secret type
- List of keys (not values)
- Creation timestamp

No sensitive secret data is ever returned.

## Development

### Local Testing
```bash
# Install dependencies
pip install -r requirements.txt

# Run server (requires kubeconfig)
python server.py

# Test health endpoint
curl http://localhost:3102/health
```

### Adding New Tools

1. Add formatter function in [server.py](server.py:50-320)
2. Add Tool definition in `list_tools()` function
3. Add implementation in `execute_tool()` function
4. Update this README

## Troubleshooting

### Connection Issues
```bash
# Check Kubernetes config
kubectl cluster-info

# Check RBAC permissions
kubectl auth can-i list pods --as=system:serviceaccount:observability:kubernetes-mcp
```

### Health Check Failures
```bash
# Check server logs
kubectl logs -f deployment/kubernetes-mcp -n observability

# Test directly
kubectl port-forward svc/kubernetes-mcp 3102:3102 -n observability
curl http://localhost:3102/health
```

## Performance Considerations

- All list operations support namespace filtering
- Use specific namespaces instead of `all` for better performance
- Event queries have a default limit of 20 items
- Log queries default to last 100 lines

## Dependencies

- `mcp>=1.0.0` - Model Context Protocol SDK
- `kubernetes>=28.1.0` - Kubernetes Python client
- `starlette>=0.27.0` - Web framework
- `uvicorn>=0.22.0` - ASGI server
- `httpx>=0.24.0` - HTTP client

## License

Part of the Observability Agent System.

## Contributing

When adding new tools:
1. Keep operations read-only
2. Add comprehensive error handling
3. Include detailed descriptions in inputSchema
4. Follow existing formatter patterns
5. Update tool count in docstring and README
