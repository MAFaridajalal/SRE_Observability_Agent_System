# Setup Guide

A step-by-step guide to get the Observability Agent System running on your local machine.

## Prerequisites

Before you begin, make sure you have the following installed:

| Tool | Version | Check Command |
|------|---------|---------------|
| Docker | 20.10+ | `docker --version` |
| Docker Compose | 2.0+ | `docker-compose --version` |
| Git | 2.0+ | `git --version` |

You'll also need:

- An **OpenAI API key** (for GPT-4o access)
- Access to your **monitoring infrastructure** (Prometheus, Grafana, etc.)
- A valid **kubeconfig** file (if using Kubernetes agent)

## Step 1: Clone the Repository

Open your terminal and run:

```bash
git clone https://github.com/YOUR_USERNAME/observability-agent-system.git
```

Navigate into the project folder:

```bash
cd observability-agent-system
```

## Step 2: Create Your Environment File

Copy the example environment file:

```bash
cp .env.example .env
```

Now open the `.env` file in your favorite editor:

```bash
# Using VS Code
code .env

# Or using vim
vim .env

# Or using nano
nano .env
```

## Step 3: Configure Your Environment Variables

Edit the `.env` file with your actual values. Here's what each variable means:

### Required: OpenAI API Key

```bash
OPENAI_API_KEY=sk-your-openai-api-key-here
```

Get this from: https://platform.openai.com/api-keys

### Required: Prometheus Server

```bash
PROMETHEUS_URL=http://your-prometheus-server:9090
```

This is the URL of your Prometheus instance.

### Required: Grafana Server

```bash
GRAFANA_URL=http://your-grafana-server:3000
GRAFANA_API_KEY=your-grafana-api-key
```

To create a Grafana API key:
1. Go to Grafana → Configuration → API Keys
2. Click "Add API key"
3. Give it a name and select "Viewer" role
4. Copy the generated key

### Required: Kubernetes Configuration

```bash
KUBECONFIG_PATH=~/.kube/config
```

This should point to your kubeconfig file. Default location is `~/.kube/config`.

### Optional: Loki Server

```bash
# Leave commented to use the local Loki container
# LOKI_URL=http://your-loki-server:3100
```

If you have an external Loki server, uncomment and set the URL. Otherwise, the system will use a local Loki container.

### Optional: PostgreSQL Database

```bash
POSTGRES_HOST=your-server.postgres.database.azure.com
POSTGRES_PORT=5432
POSTGRES_USER=your_username
POSTGRES_PASSWORD=your_password
POSTGRES_DATABASE=postgres
```

**Important:** If your password contains special characters, URL-encode them:
- `@` becomes `%40`
- `#` becomes `%23`
- `!` becomes `%21`

## Step 4: Verify Your Kubeconfig

Make sure your kubeconfig file exists and is valid:

```bash
# Check if the file exists
ls -la ~/.kube/config

# Test the connection to your cluster
kubectl cluster-info
```

If you see cluster information, you're good to go.

## Step 5: Build and Start the System

Build all the Docker images and start the containers:

```bash
docker-compose up -d --build
```

This will take a few minutes the first time as it downloads and builds images.


## Step 6: Check Container Status

Verify all containers are running:

```bash
docker-compose ps
```

You should see output like this:

```
NAME                STATUS    PORTS
frontend            Up        0.0.0.0:3001->3001/tcp
orchestrator        Up        0.0.0.0:8000->8000/tcp
grafana-agent       Up        0.0.0.0:8001->8001/tcp
prometheus-agent    Up        0.0.0.0:8002->8002/tcp
kubernetes-agent    Up        0.0.0.0:8003->8003/tcp
loki-agent          Up        0.0.0.0:8004->8004/tcp
postgres-agent      Up        0.0.0.0:8005->8005/tcp
grafana-mcp         Up        0.0.0.0:3101->3101/tcp
prometheus-mcp      Up        0.0.0.0:3110->3110/tcp
kubernetes-mcp      Up        0.0.0.0:3102->3102/tcp
loki-mcp            Up        0.0.0.0:3103->3103/tcp
postgres-mcp        Up        0.0.0.0:3104->3104/tcp
loki                Up        0.0.0.0:3100->3100/tcp
promtail            Up
```

All containers should show "Up" status.

## Step 7: Verify Agent Health

Check that all agents are healthy and connected to their MCP servers:

```bash
# Check all agents at once
curl http://localhost:8000/agents
```

Or check each agent individually:

```bash
# Prometheus Agent
curl http://localhost:8002/health

# Grafana Agent
curl http://localhost:8001/health

# Kubernetes Agent
curl http://localhost:8003/health

# Loki Agent
curl http://localhost:8004/health

# Postgres Agent
curl http://localhost:8005/health
```

A healthy response looks like:

```json
{
  "status": "healthy",
  "agent": "prometheus",
  "mcp_connected": true,
  "tools_available": 6
}
```


## Step 8: Open the Application

Open your browser and go to:

```
http://localhost:3001
```

You should see the chat interface. Try asking a question:

- "Show me all pods"
- "What metrics are available?"
- "List all dashboards"


## Common Commands

### Start the System

```bash
docker-compose up -d
```

### Stop the System

```bash
docker-compose down
```

### Restart a Specific Service

```bash
docker-compose restart prometheus-agent
```

### Rebuild After Code Changes

```bash
docker-compose up -d --build
```

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f orchestrator

# Last 100 lines
docker-compose logs --tail 100 prometheus-agent
```

### Check Container Resource Usage

```bash
docker stats
```

## Troubleshooting

### Problem: Container Won't Start

Check the logs:

```bash
docker-compose logs SERVICE_NAME
```

### Problem: Agent Shows 0 Tools

The MCP server might not be ready. Restart the agent:

```bash
docker-compose restart prometheus-agent
```

### Problem: "Connection Refused" Errors

Make sure all containers are running:

```bash
docker-compose ps
```

Restart any stopped containers:

```bash
docker-compose up -d
```

### Problem: Kubernetes Agent Can't Connect

Verify your kubeconfig is mounted correctly:

```bash
docker exec kubernetes-mcp cat /root/.kube/config | head -5
```

If empty, check the `KUBECONFIG_PATH` in your `.env` file.

### Problem: Database Connection Fails

1. Check your PostgreSQL credentials in `.env`
2. Ensure the database is accessible from your machine:
   ```bash
   nc -zv your-server.postgres.database.azure.com 5432
   ```
3. Check if your IP is whitelisted in Azure firewall

### Problem: OpenAI API Errors

1. Verify your API key is correct
2. Check your OpenAI usage limits
3. Ensure you have GPT-4o access


## Service URLs

| Service | URL |
|---------|-----|
| Frontend (Chat UI) | http://localhost:3001 |
| Orchestrator API | http://localhost:8000 |
| Grafana Agent | http://localhost:8001 |
| Prometheus Agent | http://localhost:8002 |
| Kubernetes Agent | http://localhost:8003 |
| Loki Agent | http://localhost:8004 |
| Postgres Agent | http://localhost:8005 |


## Stopping the System

When you're done, stop all containers:

```bash
docker-compose down
```

To also remove the volumes (clears Loki data):

```bash
docker-compose down -v
```


## Next Steps

- Read [ARCHITECTURE.md](ARCHITECTURE.md) to understand how the system works
- Check [PROMPTS.md](PROMPTS.md) to see the AI prompts used by each agent

## Getting Help

If you run into issues:

1. Check the [Troubleshooting](#troubleshooting) section above
2. Look at the container logs: `docker-compose logs -f`
3. Open an issue on GitHub


