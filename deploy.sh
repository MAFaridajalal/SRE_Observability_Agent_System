#!/bin/bash
set -e

# Configuration - UPDATE THESE VALUES
ACR_NAME="your-acr-name"
RESOURCE_GROUP="your-resource-group"
AKS_CLUSTER="your-aks-cluster"

echo "=== Building and Deploying Observability Agent System ==="

# Login to Azure (if not already logged in)
echo "Checking Azure login..."
az account show > /dev/null 2>&1 || az login

# Login to ACR
echo "Logging into Azure Container Registry..."
az acr login --name $ACR_NAME

# Build and push images
echo "Building and pushing Docker images..."

docker build -t $ACR_NAME.azurecr.io/orchestrator:latest -f Dockerfile.orchestrator .
docker build -t $ACR_NAME.azurecr.io/grafana-agent:latest -f Dockerfile.grafana-agent .
docker build -t $ACR_NAME.azurecr.io/prometheus-agent:latest -f Dockerfile.prometheus-agent .
docker build -t $ACR_NAME.azurecr.io/frontend:latest -f Dockerfile.frontend .

docker push $ACR_NAME.azurecr.io/orchestrator:latest
docker push $ACR_NAME.azurecr.io/grafana-agent:latest
docker push $ACR_NAME.azurecr.io/prometheus-agent:latest
docker push $ACR_NAME.azurecr.io/frontend:latest

echo "Images pushed successfully!"

# Get AKS credentials
echo "Getting AKS credentials..."
az aks get-credentials --resource-group $RESOURCE_GROUP --name $AKS_CLUSTER --overwrite-existing

# Update image references in k8s manifests
echo "Updating Kubernetes manifests with ACR name..."
sed -i.bak "s/YOUR_ACR_NAME/$ACR_NAME/g" k8s/*.yaml
rm -f k8s/*.bak

# Deploy to Kubernetes
echo "Deploying to Kubernetes..."
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/secrets.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/grafana-agent.yaml
kubectl apply -f k8s/prometheus-agent.yaml
kubectl apply -f k8s/orchestrator.yaml
kubectl apply -f k8s/frontend.yaml
kubectl apply -f k8s/ingress.yaml

echo "Waiting for deployments..."
kubectl rollout status deployment/grafana-agent -n observability-agents
kubectl rollout status deployment/prometheus-agent -n observability-agents
kubectl rollout status deployment/orchestrator -n observability-agents
kubectl rollout status deployment/frontend -n observability-agents

echo ""
echo "=== Deployment Complete ==="
echo ""
echo "Getting external IP..."
kubectl get svc frontend-svc -n observability-agents

echo ""
echo "Access the frontend at the EXTERNAL-IP shown above"
