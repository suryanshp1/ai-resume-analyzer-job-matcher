.PHONY: build up down logs shell-gateway shell-worker test lint clean

# --- Docker Compose ---
build:
	docker-compose build

up:
	docker-compose up -d

down:
	docker-compose down

logs:
	docker-compose logs -f

# --- Shell Access ---
shell-gateway:
	docker-compose exec gateway /bin/bash

shell-worker:
	docker-compose exec agent_worker /bin/bash

# --- Quality ---
test:
	pytest tests/

lint:
	ruff check .

# --- Kubernetes ---
k8s-build:
	docker build -t gateway:latest -f gateway/Dockerfile .
	docker build -t resume-service:latest -f resume_service/Dockerfile .
	docker build -t agent-service:latest -f agent_service/Dockerfile .
	docker build -t job-service:latest -f job_service/Dockerfile .
	docker build -t matching-service:latest -f matching_service/Dockerfile .
	docker build -t frontend:latest -f frontend/Dockerfile .

k8s-deploy:
	kubectl apply -f k8s/

# --- Utils ---
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +
