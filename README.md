# Smart Resume Analyzer & Job Matcher (AI Agent)

> **Agentic Microservices System powered by Microsoft AutoGen & OpenAI**

![CI](https://github.com/surajpandey/ai-resume-microservice/actions/workflows/ci.yml/badge.svg)

Enable job seekers to instantly understand their market fit, discover high-probability job matches, and receive actionable skill-gap guidance through a collaborative team of AI agents.

## 🏗 System Architecture (Production Ready)

The system uses an **Event-Driven Microservices Architecture** for high scalability, ensuring strictly synchronous Gateway calls don't bottleneck heavy AI processing.

```mermaid
graph TD
    subgraph Frontend ["Frontend Layer"]
        UI[("React + TypeScript UI")]
    end

    subgraph Gateway_Layer ["API Gateway"]
        Gateway[("FastAPI Gateway\n(Port 8000)")]
        Auth[("JWT Auth")]
        Telemetry[("OpenTelemetry")]
    end

    subgraph Async_Infra ["Async Infrastructure"]
        RabbitMQ[("RabbitMQ\n(Task Queue)")]
        Redis[("Redis\n(Result Store)")]
        Jaeger[("Jaeger\n(Trace Store)")]
    end

    subgraph Agents ["Agentic Core"]
        Worker[("Agent Worker\n(Consumer)")]
    end

    subgraph Services ["Application Services"]
        Resume[("Resume Service\n(PyMuPDF)")]
        Job[("Job Service\n(Ingestion)")]
        Matching[("Matching Service\n(Vector Search)")]
    end

    subgraph Data ["Data Layer"]
        DB[(PostgreSQL + pgvector)]
    end

    %% Flows
    UI -->|1. Upload Resume| Gateway
    Gateway -->|2. Verify Token| Auth
    Gateway -->|3. Publish Task| RabbitMQ
    Gateway -->|4. Return TaskID| UI
    
    UI -->|5. Poll Status| Gateway
    Gateway -->|6. Fetch Status| Redis
    
    Worker -->|Consume| RabbitMQ
    Worker -->|Analyze| Services
    Worker -->|Save Result| Redis
    
    Services -->|gRPC| Matching
    Matching -->|SQL/Vector| DB
    
    Gateway -.->|Traces| Jaeger
    Worker -.->|Traces| Jaeger
```

## 🚀 Key Features

-   **Multi-Agent Orchestration**: Collaborative workflow between Resume Analyst, Career Coach, and Critic agents using **Microsoft AutoGen**.
-   **Async & Event-Driven**: Tasks are queued in **RabbitMQ** and processed asynchronously by worker nodes.
-   **Security**: **JWT Authentication** middleware to secure API endpoints.
-   **Observability**: Centralized logging (**JSON**) and Distributed Tracing with **OpenTelemetry** and **Jaeger**.
-   **FinOps**: Automatic Cost Estimation (USD) per analysis based on token usage.
-   **CI/CD**: GitHub Actions pipeline for linting `ruff` and testing `pytest`.
-   **Vector Search**: Semantic matching using **Sentence Transformers** and **pgvector**.

## 🛠 Tech Stack

-   **Backend**: Python 3.11, FastAPI, gRPC, Microsoft AutoGen.
-   **Infrastructure**: RabbitMQ, Redis, Jaeger, PostgreSQL.
-   **Frontend**: React, TypeScript, Vite.
-   **DevOps**: Docker Compose, Kubernetes, GitHub Actions, OpenTelemetry.

## 🏃‍♂️ Getting Started

### Prerequisites

-   Docker Desktop installed.
-   OpenAI API Key.

### Installation

1.  **Clone the repository**.
2.  **Configure Environment**:
    Create a `.env` file in the root directory:
    ```bash
    OPENAI_API_KEY=sk-your-key-here
    DISABLE_AUTH=true # Set to false to enable JWT checks
    ```

3.  **Run with Docker Compose**:
    ```bash
    docker-compose up --build
    ```

4.  **Access the Application**:
    -   **Frontend**: `http://localhost:5173`
    -   **Jaeger UI**: `http://localhost:16686`
    -   **RabbitMQ**: `http://localhost:15672` (guest/guest)
    -   **API Docs**: `http://localhost:8000/docs`

## 🧠 Application Workflow

1.  **Upload**: User uploads a resume via the UI.
2.  **Queue**: The API Gateway validates the file, places a message in `RabbitMQ`, and returns a `task_id` essentially instantly.
3.  **Process**: The `Agent Worker` picks up the message, runs the AutoGen multi-agent debate (Resume parsing -> Matching -> Advice -> Critique), and saves the final JSON to `Redis`.
4.  **Display**: The Frontend polls the status and renders the "Match Confidence" and "Strategic Advice" once completed.

## ☸️ Kubernetes Deployment

For deploying to a Kubernetes cluster:
1.  Build images locally.
2.  Apply manifests: `kubectl apply -f k8s/`
See [k8s/README.md](k8s/README.md) for details.

## 📜 License
MIT
