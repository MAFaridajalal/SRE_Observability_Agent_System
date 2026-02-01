# Deployment Guide

Deploy the Observability Agent System locally with Docker Compose or to Azure Kubernetes Service.

## Table of Contents

1. [Local Development (Docker Compose)](#local-development-docker-compose)
2. [Azure AKS Deployment](#azure-aks-deployment)
3. [Configuration Reference](#configuration-reference)
4. [Troubleshooting](#troubleshooting)

---

## Local Development (Docker Compose)

### Prerequisites

| Tool | Installation |
|------|--------------|
| Docker | [Install Docker](https://docs.docker.com/get-docker/) |
| Docker Compose | Included with Docker Desktop |

### Step 1: Configure Environment

```bash
# Copy template
cp .env.example .env

# Edit with your values
nano .env  # or use your preferred editor
```

**Required settings in `.env`:**

```bash
# API Keys
OPENAI_API_KEY=sk-your-openai-api-key

# External Services (update when redeploying)
PROMETHEUS_URL=http://your-prometheus:9090
GRAFANA_URL=http://your-grafana:3000
GRAFANA_API_KEY=your-grafana-api-key

# Kubernetes (path to your kubeconfig)
KUBECONFIG_PATH=~/.kube/config

# PostgreSQL (Azure)
POSTGRES_HOST=your-server.postgres.database.azure.com
POSTGRES_PORT=5432
POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password_url_encoded  # URL-encode special chars!
POSTGRES_DATABASE=postgres
```

**Important:** URL-encode special characters in passwords:
- `@` → `%40`
- `#` → `%23`
- `$` → `%24`
- `%` → `%25`

### Step 2: Start Services

```bash
# Start all services
docker-compose up -d

# Or rebuild and start
docker-compose up -d --build
```

### Step 3: Verify Deployment

```bash
# Check all containers are running
docker-compose ps

# Check agent health
curl http://localhost:8000/agents

# Open frontend
open http://localhost:3001
```

### Services Started

| Service | Port | Description |
|---------|------|-------------|
| Frontend | 3001 | Chat UI |
| Orchestrator | 8000 | Request routing |
| Grafana Agent | 8001 | Grafana queries |
| Prometheus Agent | 8002 | Prometheus queries |
| Kubernetes Agent | 8003 | Kubernetes queries |
| Loki Agent | 8004 | Log queries |
| Postgres Agent | 8005 | Database queries |
| Grafana MCP | 3101 | Grafana MCP server |
| Prometheus MCP | 3110 | Prometheus MCP server |
| Kubernetes MCP | 3102 | Kubernetes MCP server |
| Loki MCP | 3103 | Loki MCP server |
| Postgres MCP | 3104 | Postgres MCP server |
| Loki | 3100 | Log aggregation |
| Promtail | - | Log collector |

### Common Commands

```bash
# Stop all services
docker-compose down

# View logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f postgres-agent

# Rebuild specific service
docker-compose up -d --build postgres-agent orchestrator

# Restart a service
docker-compose restart kubernetes-agent
```

---

## Azure AKS Deployment

### Prerequisites

| Tool | Installation |
|------|--------------|
| Azure CLI | `brew install azure-cli` or [Install Guide](https://docs.microsoft.com/en-us/cli/azure/install-azure-cli) |
| Docker | [Install Docker](https://docs.docker.com/get-docker/) |
| kubectl | `az aks install-cli` |

### Step 1: Login to Azure

```bash
az login
az account set --subscription "your-subscription-id"
```

### Step 2: Create Resources

```bash
# Variables - customize these
RESOURCE_GROUP="observability-rg"
LOCATION="eastus"
ACR_NAME="observabilityacr"
AKS_NAME="observability-aks"

# Create resource group
az group create --name $RESOURCE_GROUP --location $LOCATION

# Create container registry
az acr create --resource-group $RESOURCE_GROUP --name $ACR_NAME --sku Basic

# Create AKS cluster with ACR integration
az aks create \
    --resource-group $RESOURCE_GROUP \
    --name $AKS_NAME \
    --node-count 2 \
    --node-vm-size Standard_DS2_v2 \
    --enable-managed-identity \
    --attach-acr $ACR_NAME \
    --generate-ssh-keys

# Get credentials
az aks get-credentials --resource-group $RESOURCE_GROUP --name $AKS_NAME
```

### Step 3: Build and Push Images

```bash
# Login to ACR
az acr login --name $ACR_NAME
ACR_SERVER="${ACR_NAME}.azurecr.io"

# Build and push all images (7 images)
docker build -t $ACR_SERVER/orchestrator:latest -f Dockerfile.orchestrator .
docker build -t $ACR_SERVER/grafana-agent:latest -f Dockerfile.grafana-agent .
docker build -t $ACR_SERVER/prometheus-agent:latest -f Dockerfile.prometheus-agent .
docker build -t $ACR_SERVER/kubernetes-agent:latest -f Dockerfile.kubernetes-agent .
docker build -t $ACR_SERVER/loki-agent:latest -f Dockerfile.loki-agent .
docker build -t $ACR_SERVER/postgres-agent:latest -f Dockerfile.postgres-agent .
docker build -t $ACR_SERVER/frontend:latest -f Dockerfile.frontend .

# Push all images
docker push $ACR_SERVER/orchestrator:latest
docker push $ACR_SERVER/grafana-agent:latest
docker push $ACR_SERVER/prometheus-agent:latest
docker push $ACR_SERVER/kubernetes-agent:latest
docker push $ACR_SERVER/loki-agent:latest
docker push $ACR_SERVER/postgres-agent:latest
docker push $ACR_SERVER/frontend:latest
```

### Step 4: Create Kubernetes Secrets

```bash
# Create namespace
kubectl create namespace observability-agents

# Create secrets
kubectl create secret generic agent-secrets \
    --namespace=observability-agents \
    --from-literal=OPENAI_API_KEY="sk-your-key" \
    --from-literal=GRAFANA_API_KEY="your-grafana-key" \
    --from-literal=POSTGRES_PASSWORD="your-password-url-encoded"
```

### Step 5: Deploy to Kubernetes

```bash
# Apply all manifests
kubectl apply -f k8s/
```

### Step 6: Get External IP

```bash
# Wait for LoadBalancer IP
kubectl get svc frontend-svc -n observability-agents -w

# Access at: http://<EXTERNAL-IP>
```

### Verify Deployment

```bash
# Check pods
kubectl get pods -n observability-agents

# Check logs
kubectl logs -n observability-agents deployment/orchestrator

# Health check
EXTERNAL_IP=$(kubectl get svc frontend-svc -n observability-agents -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
curl http://$EXTERNAL_IP/health
```

### Cleanup

```bash
# Delete everything
az group delete --name $RESOURCE_GROUP --yes --no-wait
```

---

## Configuration Reference

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | OpenAI API key |
| `PROMETHEUS_URL` | Yes | Prometheus server URL |
| `GRAFANA_URL` | Yes | Grafana server URL |
| `GRAFANA_API_KEY` | Yes | Grafana API key |
| `KUBECONFIG_PATH` | Yes | Path to kubeconfig file |
| `POSTGRES_HOST` | Yes | PostgreSQL host |
| `POSTGRES_PORT` | No | PostgreSQL port (default: 5432) |
| `POSTGRES_USER` | Yes | PostgreSQL username |
| `POSTGRES_PASSWORD` | Yes | PostgreSQL password (URL-encoded) |
| `POSTGRES_DATABASE` | Yes | PostgreSQL database name |
| `LOKI_URL` | No | External Loki URL (uses local if not set) |

### Updating External Endpoints

When Azure/external services are redeployed:

1. Update `.env` with new URLs
2. Restart services:
   ```bash
   docker-compose down && docker-compose up -d
   ```

---

## Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| Pods stuck in Pending | Check node resources: `kubectl describe nodes` |
| ImagePullBackOff | Verify ACR is attached: `az aks update --attach-acr $ACR_NAME` |
| MCP connection errors | Check sidecar logs: `docker-compose logs postgres-mcp` |
| No tools available | MCP server may still be starting - wait 30 seconds |
| Database connection fails | URL-encode special characters in password |
| Kubernetes agent fails | Verify `KUBECONFIG_PATH` points to valid kubeconfig |
| "Invalid kube-config file" | Check kubeconfig mount in docker-compose.yml |

### Checking Logs

```bash
# Docker Compose
docker-compose logs -f <service-name>

# Kubernetes
kubectl logs -n observability-agents deployment/<deployment-name>
```

### Health Checks

```bash
# All agents at once
curl http://localhost:8000/agents

# Individual services
curl http://localhost:8001/health  # Grafana Agent
curl http://localhost:8002/health  # Prometheus Agent
curl http://localhost:8003/health  # Kubernetes Agent
curl http://localhost:8004/health  # Loki Agent
curl http://localhost:8005/health  # Postgres Agent
```

---

## Cost Optimization (Azure)

| Config | Monthly Cost |
|--------|-------------|
| Dev (1 node, B2s) | ~$30-50 |
| Standard (2 nodes, DS2_v2) | ~$150-200 |

To reduce costs:
```bash
# Use smaller nodes
--node-vm-size Standard_B2s

# Use single node
--node-count 1

# Enable autoscaling
az aks update --enable-cluster-autoscaler --min-count 1 --max-count 3
```

