# Kubernetes Deployment Guide

This directory contains manifests to deploy the **Smart Resume Analyzer** on Kubernetes.

## Prerequisites
- A running Kubernetes cluster (Docker Desktop K8s, Minikube, or generic).
- `kubectl` configured.
- Docker images built locally (or pushed to a registry).

## 1. Build Images
Since the manifests use `imagePullPolicy: Never` (assuming local development), you must build distinct images for each service:

```bash
# Run from project root
docker build -t gateway:latest -f gateway/Dockerfile .
docker build -t resume-service:latest -f resume_service/Dockerfile .
docker build -t agent-service:latest -f agent_service/Dockerfile .
docker build -t job-service:latest -f job_service/Dockerfile .
docker build -t matching-service:latest -f matching_service/Dockerfile .
docker build -t frontend:latest -f frontend/Dockerfile .
```

## 2. Apply Secrets
Edit `k8s/01-config.yaml` to set your **OPENAI_API_KEY**. The default is a placeholder.

## 3. Deploy
Apply all manifests:

```bash
kubectl apply -f k8s/
```

## 4. Access
- **Frontend**: http://localhost:5173
- **Gateway API**: http://localhost:8000

## Troubleshooting
- Check pods: `kubectl get pods`
- Logs: `kubectl logs -f <pod_name>`
- If images fail to pull: ensure you built them with the exact tags used in `.yaml` files, and your K8s cluster has access to local docker images (Docker Desktop handles this automatically).
