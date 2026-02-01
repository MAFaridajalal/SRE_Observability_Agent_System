#!/bin/bash

#===============================================================================
# AKS Deployment Script for Observability Agent System
#===============================================================================
# This script deploys the entire observability agent system to Azure Kubernetes
# Service (AKS). It handles:
# - Azure resource group and AKS cluster creation
# - Azure Container Registry (ACR) setup
# - Building and pushing Docker images
# - Deploying Kubernetes manifests
# - Configuring secrets and configmaps
#===============================================================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print functions
print_header() {
    echo -e "\n${BLUE}============================================${NC}"
    echo -e "${BLUE}$1${NC}"
    echo -e "${BLUE}============================================${NC}\n"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

#===============================================================================
# Configuration - OPTIMIZED FOR $200 DEMO BUDGET
#===============================================================================
# Default values - can be overridden with environment variables or .env file
RESOURCE_GROUP="${RESOURCE_GROUP:-observability-agents-rg}"
LOCATION="${LOCATION:-eastus}"
AKS_CLUSTER_NAME="${AKS_CLUSTER_NAME:-observability-aks}"
ACR_NAME="${ACR_NAME:-obsacr$(date +%s | tail -c 6)}"
# Cost-optimized settings for demo (est. ~$1-2/day)
NODE_COUNT="${NODE_COUNT:-1}"
NODE_VM_SIZE="${NODE_VM_SIZE:-Standard_B2s}"
NAMESPACE="observability-agents"

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

#===============================================================================
# Pre-flight checks
#===============================================================================
check_prerequisites() {
    print_header "Checking Prerequisites"

    # Check Azure CLI
    if ! command -v az &> /dev/null; then
        print_error "Azure CLI (az) is not installed"
        echo "Please install it from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
        exit 1
    fi
    print_success "Azure CLI is installed"

    # Check if logged in to Azure
    if ! az account show &> /dev/null; then
        print_error "Not logged in to Azure"
        echo "Please run: az login"
        exit 1
    fi
    print_success "Logged in to Azure"

    # Check kubectl
    if ! command -v kubectl &> /dev/null; then
        print_warning "kubectl is not installed. Will install via Azure CLI"
    else
        print_success "kubectl is installed"
    fi

    # Check Docker
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed"
        echo "Please install Docker from: https://docs.docker.com/get-docker/"
        exit 1
    fi
    print_success "Docker is installed"

    # Check if Docker daemon is running
    if ! docker info &> /dev/null; then
        print_error "Docker daemon is not running"
        echo "Please start Docker"
        exit 1
    fi
    print_success "Docker daemon is running"
}

#===============================================================================
# Load environment variables
#===============================================================================
load_env() {
    print_header "Loading Configuration"

    # Load .env file if exists
    if [ -f "$SCRIPT_DIR/.env" ]; then
        print_info "Loading environment from .env file"
        set -a
        source "$SCRIPT_DIR/.env"
        set +a
    fi

    # Prompt for required secrets if not set
    if [ -z "$OPENAI_API_KEY" ]; then
        echo -n "Enter your OpenAI API Key: "
        read -s OPENAI_API_KEY
        echo
    fi

    if [ -z "$GRAFANA_API_KEY" ]; then
        echo -n "Enter your Grafana API Key (press Enter to skip): "
        read -s GRAFANA_API_KEY
        echo
        if [ -z "$GRAFANA_API_KEY" ]; then
            GRAFANA_API_KEY="not-configured"
        fi
    fi

    # Validate OpenAI API key
    if [ -z "$OPENAI_API_KEY" ] || [ "$OPENAI_API_KEY" = "your-openai-api-key-here" ]; then
        print_error "OpenAI API key is required"
        exit 1
    fi

    print_success "Configuration loaded"
    print_info "Resource Group: $RESOURCE_GROUP"
    print_info "Location: $LOCATION"
    print_info "AKS Cluster: $AKS_CLUSTER_NAME"
    print_info "ACR Name: $ACR_NAME"
}

#===============================================================================
# Create Azure Resources
#===============================================================================
create_azure_resources() {
    print_header "Creating Azure Resources"

    # Create resource group
    print_info "Creating resource group: $RESOURCE_GROUP"
    az group create \
        --name "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --output none
    print_success "Resource group created"

    # Create Azure Container Registry
    print_info "Creating Azure Container Registry: $ACR_NAME"
    az acr create \
        --resource-group "$RESOURCE_GROUP" \
        --name "$ACR_NAME" \
        --sku Basic \
        --output none
    print_success "ACR created"

    # Create AKS cluster
    print_info "Creating AKS cluster: $AKS_CLUSTER_NAME (this may take several minutes)"
    az aks create \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER_NAME" \
        --node-count "$NODE_COUNT" \
        --node-vm-size "$NODE_VM_SIZE" \
        --enable-managed-identity \
        --attach-acr "$ACR_NAME" \
        --generate-ssh-keys \
        --output none
    print_success "AKS cluster created"

    # Get AKS credentials
    print_info "Getting AKS credentials"
    az aks get-credentials \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER_NAME" \
        --overwrite-existing
    print_success "AKS credentials configured"

    # Install kubectl if not present
    if ! command -v kubectl &> /dev/null; then
        print_info "Installing kubectl"
        az aks install-cli
    fi
}

#===============================================================================
# Build and Push Docker Images
#===============================================================================
build_and_push_images() {
    print_header "Building and Pushing Docker Images"

    # Get ACR login server
    ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
    print_info "ACR Login Server: $ACR_LOGIN_SERVER"

    # Login to ACR
    print_info "Logging in to ACR"
    az acr login --name "$ACR_NAME"

    # Build and push images
    cd "$SCRIPT_DIR"

    print_info "Building orchestrator image..."
    docker build -t "$ACR_LOGIN_SERVER/orchestrator:latest" -f Dockerfile.orchestrator .
    docker push "$ACR_LOGIN_SERVER/orchestrator:latest"
    print_success "Orchestrator image pushed"

    print_info "Building grafana-agent image..."
    docker build -t "$ACR_LOGIN_SERVER/grafana-agent:latest" -f Dockerfile.grafana-agent .
    docker push "$ACR_LOGIN_SERVER/grafana-agent:latest"
    print_success "Grafana agent image pushed"

    print_info "Building prometheus-agent image..."
    docker build -t "$ACR_LOGIN_SERVER/prometheus-agent:latest" -f Dockerfile.prometheus-agent .
    docker push "$ACR_LOGIN_SERVER/prometheus-agent:latest"
    print_success "Prometheus agent image pushed"

    print_info "Building frontend image..."
    docker build -t "$ACR_LOGIN_SERVER/frontend:latest" -f Dockerfile.frontend .
    docker push "$ACR_LOGIN_SERVER/frontend:latest"
    print_success "Frontend image pushed"

    print_info "Building kubernetes-agent image..."
    docker build -t "$ACR_LOGIN_SERVER/kubernetes-agent:latest" -f Dockerfile.kubernetes-agent .
    docker push "$ACR_LOGIN_SERVER/kubernetes-agent:latest"
    print_success "Kubernetes agent image pushed"

    print_info "Building loki-mcp image..."
    docker build -t "$ACR_LOGIN_SERVER/loki-mcp:latest" -f mcp-servers/loki-mcp/Dockerfile mcp-servers/loki-mcp/
    docker push "$ACR_LOGIN_SERVER/loki-mcp:latest"
    print_success "Loki MCP image pushed"

    print_info "Building loki-agent image..."
    docker build -t "$ACR_LOGIN_SERVER/loki-agent:latest" -f Dockerfile.loki-agent .
    docker push "$ACR_LOGIN_SERVER/loki-agent:latest"
    print_success "Loki agent image pushed"

    # Store ACR login server for later use
    export ACR_LOGIN_SERVER
}

#===============================================================================
# Deploy Kubernetes Manifests
#===============================================================================
deploy_kubernetes() {
    print_header "Deploying to Kubernetes"

    # Get ACR login server if not already set
    if [ -z "$ACR_LOGIN_SERVER" ]; then
        ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv)
    fi

    cd "$SCRIPT_DIR/k8s"

    # Create namespace
    print_info "Creating namespace"
    kubectl apply -f namespace.yaml

    # Create secrets with actual values
    print_info "Creating secrets"
    kubectl create secret generic agent-secrets \
        --namespace="$NAMESPACE" \
        --from-literal=OPENAI_API_KEY="$OPENAI_API_KEY" \
        --from-literal=GRAFANA_API_KEY="$GRAFANA_API_KEY" \
        --dry-run=client -o yaml | kubectl apply -f -
    print_success "Secrets created"

    # Apply configmap
    print_info "Creating configmap"
    kubectl apply -f configmap.yaml
    print_success "Configmap created"

    # Update image references in deployment files and apply
    print_info "Deploying orchestrator"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" orchestrator.yaml | kubectl apply -f -
    print_success "Orchestrator deployed"

    print_info "Deploying grafana-agent"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" grafana-agent.yaml | kubectl apply -f -
    print_success "Grafana agent deployed"

    print_info "Deploying prometheus-agent"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" prometheus-agent.yaml | kubectl apply -f -
    print_success "Prometheus agent deployed"

    print_info "Deploying frontend"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" frontend.yaml | kubectl apply -f -
    print_success "Frontend deployed"

    print_info "Deploying kubernetes-agent"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" kubernetes-agent.yaml | kubectl apply -f -
    print_success "Kubernetes agent deployed"

    # Deploy Loki stack
    print_info "Deploying Loki (log aggregation backend)"
    kubectl apply -f loki.yaml
    print_success "Loki deployed"

    print_info "Deploying Promtail (log collector)"
    kubectl apply -f promtail.yaml
    print_success "Promtail deployed"

    print_info "Deploying loki-mcp (Loki MCP server)"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" loki-mcp.yaml | kubectl apply -f -
    print_success "Loki MCP deployed"

    print_info "Deploying loki-agent"
    sed "s|YOUR_ACR_NAME.azurecr.io|$ACR_LOGIN_SERVER|g" loki-agent.yaml | kubectl apply -f -
    print_success "Loki agent deployed"

    # Apply ingress (optional)
    print_info "Applying ingress configuration"
    kubectl apply -f ingress.yaml || print_warning "Ingress creation skipped (NGINX ingress controller may not be installed)"
}

#===============================================================================
# Wait for Deployment
#===============================================================================
wait_for_deployment() {
    print_header "Waiting for Deployments to be Ready"

    print_info "Waiting for orchestrator..."
    kubectl rollout status deployment/orchestrator -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for grafana-agent..."
    kubectl rollout status deployment/grafana-agent -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for prometheus-agent..."
    kubectl rollout status deployment/prometheus-agent -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for frontend..."
    kubectl rollout status deployment/frontend -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for kubernetes-agent..."
    kubectl rollout status deployment/kubernetes-agent -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for loki..."
    kubectl rollout status deployment/loki -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for promtail..."
    kubectl rollout status daemonset/promtail -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for loki-mcp..."
    kubectl rollout status deployment/loki-mcp -n "$NAMESPACE" --timeout=300s

    print_info "Waiting for loki-agent..."
    kubectl rollout status deployment/loki-agent -n "$NAMESPACE" --timeout=300s

    print_success "All deployments are ready"
}

#===============================================================================
# Get External IP
#===============================================================================
get_external_ip() {
    print_header "Getting External IP"

    print_info "Waiting for LoadBalancer IP (this may take a minute)..."

    EXTERNAL_IP=""
    ATTEMPTS=0
    MAX_ATTEMPTS=30

    while [ -z "$EXTERNAL_IP" ] && [ $ATTEMPTS -lt $MAX_ATTEMPTS ]; do
        EXTERNAL_IP=$(kubectl get svc frontend-svc -n "$NAMESPACE" -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>/dev/null)
        if [ -z "$EXTERNAL_IP" ]; then
            sleep 10
            ((ATTEMPTS++))
            echo -n "."
        fi
    done
    echo

    if [ -z "$EXTERNAL_IP" ]; then
        print_warning "Could not get external IP. You can check manually with:"
        echo "  kubectl get svc frontend-svc -n $NAMESPACE"
    else
        print_success "External IP: $EXTERNAL_IP"
    fi
}

#===============================================================================
# Print Summary
#===============================================================================
print_summary() {
    print_header "Deployment Complete!"

    echo -e "${GREEN}Your Observability Agent System is now deployed to AKS!${NC}"
    echo
    echo "Resources Created:"
    echo "  - Resource Group: $RESOURCE_GROUP"
    echo "  - AKS Cluster: $AKS_CLUSTER_NAME (1x Standard_B2s node)"
    echo "  - Container Registry: $ACR_NAME (Basic tier)"
    echo
    echo "Kubernetes Resources:"
    echo "  - Namespace: $NAMESPACE"
    echo "  - Deployments: orchestrator, grafana-agent, prometheus-agent, kubernetes-agent,"
    echo "                 frontend, loki, loki-mcp, loki-agent (1 replica each)"
    echo "  - DaemonSet: promtail (runs on every node for log collection)"
    echo "  - Services: orchestrator-svc, grafana-agent-svc, prometheus-agent-svc,"
    echo "              kubernetes-agent-svc, loki-agent-svc, loki-svc, loki-mcp-svc, frontend-svc"
    echo "  - Storage: 10Gi PVC for Loki logs (7-day retention)"
    echo
    echo -e "${YELLOW}Cost Estimate (Demo Configuration):${NC}"
    echo "  - AKS (1x B2s node): ~\$0.80/day (~\$24/month)"
    echo "  - ACR (Basic):       ~\$0.17/day (~\$5/month)"
    echo "  - Load Balancer:     ~\$0.75/day (~\$22/month)"
    echo "  - Disk Storage (10GB): ~\$0.10/day (~\$3/month)"
    echo "  - Total:             ~\$1.82/day (~\$54/month)"
    echo "  - Your \$200 credits: ~109 days of runtime"
    echo
    echo -e "${GREEN}New Features Enabled:${NC}"
    echo "  ✓ Historical log queries (7-day retention)"
    echo "  ✓ Full-text log search across all pods"
    echo "  ✓ Time-range log analysis"
    echo "  ✓ Error log detection and patterns"
    echo

    if [ -n "$EXTERNAL_IP" ]; then
        echo -e "${GREEN}Access your application at: http://$EXTERNAL_IP${NC}"
    else
        echo "To get the external IP:"
        echo "  kubectl get svc frontend-svc -n $NAMESPACE"
    fi

    echo
    echo "Useful Commands:"
    echo "  # Check pod status"
    echo "  kubectl get pods -n $NAMESPACE"
    echo
    echo "  # View logs"
    echo "  kubectl logs -n $NAMESPACE -l app=orchestrator"
    echo
    echo "  # Stop cluster (save costs when not demoing)"
    echo "  az aks stop --resource-group $RESOURCE_GROUP --name $AKS_CLUSTER_NAME"
    echo
    echo "  # Start cluster again"
    echo "  az aks start --resource-group $RESOURCE_GROUP --name $AKS_CLUSTER_NAME"
    echo
    echo "  # Delete all resources (when done)"
    echo "  az group delete --name $RESOURCE_GROUP --yes --no-wait"
}

#===============================================================================
# Stop cluster (save costs)
#===============================================================================
stop_cluster() {
    print_header "Stopping AKS Cluster (Cost Saving)"

    print_info "Stopping cluster: $AKS_CLUSTER_NAME"
    print_info "This will stop compute charges but keep your deployment intact"

    az aks stop \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER_NAME"

    print_success "Cluster stopped! You're now only paying for storage (~\$0.20/day)"
    echo
    echo "To start again: ./deploy-aks.sh start"
}

#===============================================================================
# Start cluster
#===============================================================================
start_cluster() {
    print_header "Starting AKS Cluster"

    print_info "Starting cluster: $AKS_CLUSTER_NAME"

    az aks start \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER_NAME"

    print_success "Cluster started!"

    # Get credentials again
    az aks get-credentials \
        --resource-group "$RESOURCE_GROUP" \
        --name "$AKS_CLUSTER_NAME" \
        --overwrite-existing

    # Wait for pods to be ready
    print_info "Waiting for pods to be ready..."
    sleep 30
    kubectl get pods -n "$NAMESPACE"

    get_external_ip
}

#===============================================================================
# Cleanup function
#===============================================================================
cleanup() {
    print_header "Cleaning Up Azure Resources"

    read -p "Are you sure you want to delete all resources in $RESOURCE_GROUP? (y/N): " confirm
    if [ "$confirm" = "y" ] || [ "$confirm" = "Y" ]; then
        print_info "Deleting resource group: $RESOURCE_GROUP"
        az group delete --name "$RESOURCE_GROUP" --yes --no-wait
        print_success "Resource group deletion initiated"
        echo "All resources will be deleted. Your \$200 credits are preserved!"
    else
        print_info "Cleanup cancelled"
    fi
}

#===============================================================================
# Update deployment
#===============================================================================
update_deployment() {
    print_header "Updating Deployment"

    # Get ACR login server
    ACR_LOGIN_SERVER=$(az acr show --name "$ACR_NAME" --query loginServer -o tsv 2>/dev/null)

    if [ -z "$ACR_LOGIN_SERVER" ]; then
        print_error "Could not find ACR. Make sure the resources exist."
        exit 1
    fi

    # Login to ACR
    az acr login --name "$ACR_NAME"

    # Rebuild and push images
    build_and_push_images

    # Restart deployments
    print_info "Restarting deployments..."
    kubectl rollout restart deployment/orchestrator -n "$NAMESPACE"
    kubectl rollout restart deployment/grafana-agent -n "$NAMESPACE"
    kubectl rollout restart deployment/prometheus-agent -n "$NAMESPACE"
    kubectl rollout restart deployment/kubernetes-agent -n "$NAMESPACE"
    kubectl rollout restart deployment/loki -n "$NAMESPACE"
    kubectl rollout restart deployment/loki-mcp -n "$NAMESPACE"
    kubectl rollout restart deployment/loki-agent -n "$NAMESPACE"
    kubectl rollout restart deployment/frontend -n "$NAMESPACE"
    kubectl rollout restart daemonset/promtail -n "$NAMESPACE"

    wait_for_deployment
    get_external_ip

    print_success "Deployment updated successfully"
}

#===============================================================================
# Status check
#===============================================================================
check_status() {
    print_header "Deployment Status"

    echo "Pods:"
    kubectl get pods -n "$NAMESPACE" -o wide
    echo

    echo "Services:"
    kubectl get svc -n "$NAMESPACE"
    echo

    echo "Deployments:"
    kubectl get deployments -n "$NAMESPACE"
    echo

    echo "Events (last 10):"
    kubectl get events -n "$NAMESPACE" --sort-by='.lastTimestamp' | tail -10
}

#===============================================================================
# Main
#===============================================================================
main() {
    case "${1:-deploy}" in
        deploy)
            check_prerequisites
            load_env
            create_azure_resources
            build_and_push_images
            deploy_kubernetes
            wait_for_deployment
            get_external_ip
            print_summary
            ;;
        update)
            check_prerequisites
            load_env
            update_deployment
            ;;
        status)
            check_status
            ;;
        stop)
            stop_cluster
            ;;
        start)
            start_cluster
            ;;
        cleanup)
            cleanup
            ;;
        help|--help|-h)
            echo "Observability Agent System - AKS Deployment Script"
            echo "Optimized for \$200 demo budget (~117 days runtime)"
            echo
            echo "Usage: $0 [command]"
            echo
            echo "Commands:"
            echo "  deploy   - Full deployment (default): Create Azure resources and deploy"
            echo "  update   - Rebuild images and update deployment"
            echo "  status   - Check deployment status"
            echo "  stop     - Stop cluster (SAVES COSTS - use when not demoing)"
            echo "  start    - Start stopped cluster"
            echo "  cleanup  - Delete all Azure resources permanently"
            echo "  help     - Show this help message"
            echo
            echo "Cost Management:"
            echo "  Running:  ~\$1.70/day (\$51/month)"
            echo "  Stopped:  ~\$0.20/day (storage only)"
            echo "  Deleted:  \$0/day"
            echo
            echo "Environment Variables:"
            echo "  OPENAI_API_KEY     - OpenAI API key (required)"
            echo "  GRAFANA_API_KEY    - Grafana API key (optional)"
            echo "  RESOURCE_GROUP     - Azure resource group (default: observability-agents-rg)"
            echo "  LOCATION           - Azure region (default: eastus)"
            echo
            echo "Example:"
            echo "  export OPENAI_API_KEY=sk-xxx"
            echo "  ./deploy-aks.sh deploy    # Deploy"
            echo "  ./deploy-aks.sh stop      # Stop to save costs"
            echo "  ./deploy-aks.sh start     # Start for demo"
            echo "  ./deploy-aks.sh cleanup   # Delete when done"
            ;;
        *)
            print_error "Unknown command: $1"
            echo "Run '$0 help' for usage information"
            exit 1
            ;;
    esac
}

main "$@"
