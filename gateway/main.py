from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import grpc
import os
import sys

# Add shared/generated to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))
# Add shared to path for telemetry
sys.path.append(os.path.join(os.path.dirname(__file__), '../shared'))

from telemetry import setup_telemetry, instrument_fastapi, instrument_grpc_client, setup_logging

# Circuit breaker imports
from circuit_breaker import CircuitBreakerManager
from circuit_breaker_config import CircuitBreakerConfig
from fallback_handler import FallbackHandler
from circuit_breaker_metrics import get_metrics, initialize_metrics

# We need these imports to be available at runtime
# from resume_pb2 import ParseResumeRequest
# from resume_pb2_grpc import ResumeServiceStub
# from agent_pb2 import AnalyzeResumeRequest
# from agent_pb2_grpc import AgentServiceStub
# from job_pb2 import JobPosting

app = FastAPI(title="Resume Auto-Matcher API")

# Telemetry
setup_telemetry("gateway-service")
setup_logging("gateway-service")
instrument_fastapi(app)
instrument_grpc_client()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Connect to gRPC services
RESUME_SERVICE_URL = os.environ.get("RESUME_SERVICE_URL", "localhost:50052")
AGENT_SERVICE_URL = os.environ.get("AGENT_SERVICE_URL", "localhost:50053")
MATCHING_SERVICE_URL = os.environ.get("MATCHING_SERVICE_URL", "localhost:50051")
JOB_SERVICE_URL = os.environ.get("JOB_SERVICE_URL", "localhost:50054")

import json
import pika
import redis
import uuid
import datetime

# Async Infrastructure
RABBITMQ_HOST = os.environ.get("RABBITMQ_HOST", "rabbitmq")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")

def get_rabbitmq_channel():
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
    channel = connection.channel()
    channel.queue_declare(queue='analysis_tasks', durable=True)
    return connection, channel

r_cache = redis.Redis(host=REDIS_HOST, port=6379, db=0)

# Circuit Breaker Infrastructure
# Check if circuit breaker is disabled
DISABLE_CIRCUIT_BREAKER = os.environ.get("DISABLE_CIRCUIT_BREAKER", "false").lower() == "true"

# Initialize circuit breaker components
circuit_breaker_manager: CircuitBreakerManager = None
fallback_handler: FallbackHandler = None
cb_metrics = None

if not DISABLE_CIRCUIT_BREAKER:
    # Load default configuration from environment
    default_config = CircuitBreakerConfig.from_env()
    
    # Initialize circuit breaker manager
    circuit_breaker_manager = CircuitBreakerManager(config=default_config)
    
    # Initialize metrics
    cb_metrics = initialize_metrics(namespace="gateway_circuit_breaker")
    
    # Initialize fallback handler with async Redis
    # Note: We'll initialize this in the startup event to use async Redis
    print("Circuit breaker enabled - initializing components")
else:
    print("Circuit breaker disabled via DISABLE_CIRCUIT_BREAKER environment variable")

# Auth
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Depends, Security
from jose import jwt, JWTError
from typing import Optional, Any

security = HTTPBearer(auto_error=False)

AUTH_SECRET = os.environ.get("AUTH_SECRET", "super-secret-key-change-me")
DISABLE_AUTH = os.environ.get("DISABLE_AUTH", "false").lower() == "true"

def verify_token(credentials: Optional[HTTPAuthorizationCredentials] = Security(security)):
    if DISABLE_AUTH:
        return {"user_id": "anonymous"}
    
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    token = credentials.credentials
    try:
        # In production with Auth0, you'd verify against the JWKS public key.
        # Here we do symmetric HS256 for MVP simplicity.
        payload = jwt.decode(token, AUTH_SECRET, algorithms=["HS256"])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")

@app.on_event("startup")
async def startup_event():
    """Initialize async components on startup."""
    global fallback_handler
    
    if not DISABLE_CIRCUIT_BREAKER:
        # Initialize async Redis connection for fallback handler
        import redis.asyncio as aioredis
        redis_client = await aioredis.from_url(
            f"redis://{REDIS_HOST}:6379",
            encoding="utf-8",
            decode_responses=False
        )
        fallback_handler = FallbackHandler(cache=redis_client)
        print("Fallback handler initialized with async Redis connection")

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up resources on shutdown."""
    if fallback_handler and fallback_handler.cache:
        await fallback_handler.cache.close()
        print("Fallback handler Redis connection closed")

@app.get("/health")
def health():
    return {"status": "ok"}

# Helper functions for resilient gRPC calls

async def call_resume_service_resilient(method_name: str, request: Any) -> Any:
    """Make a resilient call to the Resume Service.
    
    Args:
        method_name: Name of the gRPC method to call
        request: gRPC request message
    
    Returns:
        gRPC response message
    
    Raises:
        HTTPException: If the call fails or circuit is open
    """
    if not DISABLE_CIRCUIT_BREAKER and circuit_breaker_manager:
        import resume_pb2_grpc
        from grpc_client import ResilientGrpcClient
        from aiobreaker import CircuitBreakerError
        import time
        
        resume_client = ResilientGrpcClient(
            service_name="resume",
            service_url=RESUME_SERVICE_URL,
            stub_class=resume_pb2_grpc.ResumeServiceStub,
            breaker_manager=circuit_breaker_manager
        )
        
        try:
            start_time = time.time()
            response = await resume_client.call_with_retry(method_name, request)
            duration = time.time() - start_time
            
            if cb_metrics:
                cb_metrics.record_call("resume", True, duration)
            
            if fallback_handler:
                await fallback_handler.cache_successful_response(
                    service_name="resume",
                    operation=method_name,
                    request_data={"method": method_name},
                    response=response,
                    ttl=300
                )
            
            return response
            
        except CircuitBreakerError:
            if cb_metrics:
                cb_metrics.record_rejected_call("resume")
            
            if fallback_handler:
                fallback_response = await fallback_handler.get_fallback_response(
                    service_name="resume",
                    operation=method_name,
                    request_data={"method": method_name}
                )
                raise HTTPException(
                    status_code=503,
                    detail=f"Resume service temporarily unavailable: {fallback_response.get('message', 'Service unavailable')}"
                )
            else:
                raise HTTPException(status_code=503, detail="Resume service temporarily unavailable")
        
        except Exception as e:
            if cb_metrics:
                cb_metrics.record_call("resume", False, 0, error_type=type(e).__name__)
            raise
        
        finally:
            await resume_client.close()
    
    else:
        # Fallback to direct call without circuit breaker
        import resume_pb2_grpc
        with grpc.insecure_channel(RESUME_SERVICE_URL) as channel:
            stub = resume_pb2_grpc.ResumeServiceStub(channel)
            method = getattr(stub, method_name)
            return method(request)


async def call_agent_service_resilient(method_name: str, request: Any) -> Any:
    """Make a resilient call to the Agent Service.
    
    Args:
        method_name: Name of the gRPC method to call
        request: gRPC request message
    
    Returns:
        gRPC response message
    
    Raises:
        HTTPException: If the call fails or circuit is open
    """
    if not DISABLE_CIRCUIT_BREAKER and circuit_breaker_manager:
        # Import agent service stubs
        sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))
        import agent_pb2_grpc
        from grpc_client import ResilientGrpcClient
        from aiobreaker import CircuitBreakerError
        import time
        
        agent_client = ResilientGrpcClient(
            service_name="agent",
            service_url=AGENT_SERVICE_URL,
            stub_class=agent_pb2_grpc.AgentServiceStub,
            breaker_manager=circuit_breaker_manager
        )
        
        try:
            start_time = time.time()
            response = await agent_client.call_with_retry(method_name, request)
            duration = time.time() - start_time
            
            if cb_metrics:
                cb_metrics.record_call("agent", True, duration)
            
            if fallback_handler:
                await fallback_handler.cache_successful_response(
                    service_name="agent",
                    operation=method_name,
                    request_data={"method": method_name},
                    response=response,
                    ttl=300
                )
            
            return response
            
        except CircuitBreakerError:
            if cb_metrics:
                cb_metrics.record_rejected_call("agent")
            
            if fallback_handler:
                fallback_response = await fallback_handler.get_fallback_response(
                    service_name="agent",
                    operation=method_name,
                    request_data={"method": method_name}
                )
                raise HTTPException(
                    status_code=503,
                    detail=f"Agent service temporarily unavailable: {fallback_response.get('message', 'Service unavailable')}"
                )
            else:
                raise HTTPException(status_code=503, detail="Agent service temporarily unavailable")
        
        except Exception as e:
            if cb_metrics:
                cb_metrics.record_call("agent", False, 0, error_type=type(e).__name__)
            raise
        
        finally:
            await agent_client.close()
    
    else:
        # Fallback to direct call without circuit breaker
        import agent_pb2_grpc
        with grpc.insecure_channel(AGENT_SERVICE_URL) as channel:
            stub = agent_pb2_grpc.AgentServiceStub(channel)
            method = getattr(stub, method_name)
            return method(request)


async def call_matching_service_resilient(method_name: str, request: Any) -> Any:
    """Make a resilient call to the Matching Service.
    
    Args:
        method_name: Name of the gRPC method to call
        request: gRPC request message
    
    Returns:
        gRPC response message
    
    Raises:
        HTTPException: If the call fails or circuit is open
    """
    if not DISABLE_CIRCUIT_BREAKER and circuit_breaker_manager:
        import matching_pb2_grpc
        from grpc_client import ResilientGrpcClient
        from aiobreaker import CircuitBreakerError
        import time
        
        matching_client = ResilientGrpcClient(
            service_name="matching",
            service_url=MATCHING_SERVICE_URL,
            stub_class=matching_pb2_grpc.MatchingServiceStub,
            breaker_manager=circuit_breaker_manager
        )
        
        try:
            start_time = time.time()
            response = await matching_client.call_with_retry(method_name, request)
            duration = time.time() - start_time
            
            if cb_metrics:
                cb_metrics.record_call("matching", True, duration)
            
            if fallback_handler:
                await fallback_handler.cache_successful_response(
                    service_name="matching",
                    operation=method_name,
                    request_data={"method": method_name},
                    response=response,
                    ttl=300
                )
            
            return response
            
        except CircuitBreakerError:
            if cb_metrics:
                cb_metrics.record_rejected_call("matching")
            
            if fallback_handler:
                fallback_response = await fallback_handler.get_fallback_response(
                    service_name="matching",
                    operation=method_name,
                    request_data={"method": method_name}
                )
                raise HTTPException(
                    status_code=503,
                    detail=f"Matching service temporarily unavailable: {fallback_response.get('message', 'Service unavailable')}"
                )
            else:
                raise HTTPException(status_code=503, detail="Matching service temporarily unavailable")
        
        except Exception as e:
            if cb_metrics:
                cb_metrics.record_call("matching", False, 0, error_type=type(e).__name__)
            raise
        
        finally:
            await matching_client.close()
    
    else:
        # Fallback to direct call without circuit breaker
        import matching_pb2_grpc
        with grpc.insecure_channel(MATCHING_SERVICE_URL) as channel:
            stub = matching_pb2_grpc.MatchingServiceStub(channel)
            method = getattr(stub, method_name)
            return method(request)


async def call_job_service_resilient(method_name: str, request: Any) -> Any:
    """Make a resilient call to the Job Service.
    
    Args:
        method_name: Name of the gRPC method to call
        request: gRPC request message
    
    Returns:
        gRPC response message
    
    Raises:
        HTTPException: If the call fails or circuit is open
    """
    if not DISABLE_CIRCUIT_BREAKER and circuit_breaker_manager:
        import job_pb2_grpc
        from grpc_client import ResilientGrpcClient
        from aiobreaker import CircuitBreakerError
        import time
        
        job_client = ResilientGrpcClient(
            service_name="job",
            service_url=JOB_SERVICE_URL,
            stub_class=job_pb2_grpc.JobServiceStub,
            breaker_manager=circuit_breaker_manager
        )
        
        try:
            start_time = time.time()
            response = await job_client.call_with_retry(method_name, request)
            duration = time.time() - start_time
            
            if cb_metrics:
                cb_metrics.record_call("job", True, duration)
            
            if fallback_handler:
                await fallback_handler.cache_successful_response(
                    service_name="job",
                    operation=method_name,
                    request_data={"method": method_name},
                    response=response,
                    ttl=300
                )
            
            return response
            
        except CircuitBreakerError:
            if cb_metrics:
                cb_metrics.record_rejected_call("job")
            
            if fallback_handler:
                fallback_response = await fallback_handler.get_fallback_response(
                    service_name="job",
                    operation=method_name,
                    request_data={"method": method_name}
                )
                raise HTTPException(
                    status_code=503,
                    detail=f"Job service temporarily unavailable: {fallback_response.get('message', 'Service unavailable')}"
                )
            else:
                raise HTTPException(status_code=503, detail="Job service temporarily unavailable")
        
        except Exception as e:
            if cb_metrics:
                cb_metrics.record_call("job", False, 0, error_type=type(e).__name__)
            raise
        
        finally:
            await job_client.close()
    
    else:
        # Fallback to direct call without circuit breaker
        import job_pb2_grpc
        with grpc.insecure_channel(JOB_SERVICE_URL) as channel:
            stub = job_pb2_grpc.JobServiceStub(channel)
            method = getattr(stub, method_name)
            return method(request)

@app.post("/api/analyze")
async def analyze_resume(
    file: UploadFile = File(...),
    job_description: str = "Software Engineer",
    user: dict = Depends(verify_token)
):
    try:
        print(f"User {user.get('user_id', 'unknown')} requesting analysis")
        
        # 1. Parse Resume using resilient client
        import resume_pb2
        
        file_content = await file.read()
        
        # Prepare request
        request = resume_pb2.ParseResumeRequest(
            file_content=file_content,
            filename=file.filename,
            content_type=file.content_type
        )
        
        # Make resilient call
        resume_response = await call_resume_service_resilient("ParseResume", request)
        
        if not resume_response.status.success:
            raise HTTPException(status_code=500, detail=f"Resume parsing failed: {resume_response.status.message}")
            
        resume_profile = resume_response.profile
        
        # 2. Serialize for Queue
        # We need to turn the ResumeProfile (proto) into dict/json to send over RabbitMQ
        # Proto -> Dict can be tricky without a lib, but let's do simple approximation or use MessageToDict
        from google.protobuf.json_format import MessageToDict
        resume_dict = MessageToDict(resume_profile)
        
        task_id = str(uuid.uuid4())
        
        payload = {
            "task_id": task_id,
            "resume": resume_dict,
            "job_description": job_description,
            "submitted_at": str(datetime.datetime.now())
        }
        
        # 3. Publish to RabbitMQ
        connection, channel = get_rabbitmq_channel()
        channel.basic_publish(
            exchange='',
            routing_key='analysis_tasks',
            body=json.dumps(payload),
            properties=pika.BasicProperties(
                delivery_mode=2,  # make message persistent
            ))
        connection.close()
        
        # 4. Set Initial Status in Redis
        r_cache.set(f"task:{task_id}", json.dumps({"status": "processing"}))
        
        return {"task_id": task_id, "status": "processing"}

    except Exception as e:
        print(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/status/{task_id}")
def get_status(task_id: str):
    data = r_cache.get(f"task:{task_id}")
    if not data:
        raise HTTPException(status_code=404, detail="Task not found")
    
    return json.loads(data)

# --- Job Matcher API ---

from pydantic import BaseModel

class JobCreate(BaseModel):
    title: str
    description: str
    url: str | None = None

@app.post("/api/jobs")
async def create_job(job: JobCreate, user: dict = Depends(verify_token)):
    try:
        import job_pb2
        
        request = job_pb2.IngestJobRequest(
            title=job.title,
            description=job.description,
            url=job.url or ""
        )
        
        response = await call_job_service_resilient("IngestJob", request)
        
        if not response.status.success:
            raise HTTPException(status_code=500, detail=response.status.message)
            
        return {
            "id": response.job.id,
            "title": response.job.title,
            "status": "created"
        }
    except Exception as e:
        print(f"Create Job Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/match")
async def match_resume_to_jobs(
    file: UploadFile = File(...),
    limit: int = 5,
    user: dict = Depends(verify_token)
):
    try:
        # 1. Parse Resume
        import resume_pb2
        from google.protobuf.json_format import MessageToDict
        
        file_content = await file.read()
        
        parse_request = resume_pb2.ParseResumeRequest(
            file_content=file_content,
            filename=file.filename,
            content_type=file.content_type
        )
        
        resume_response = await call_resume_service_resilient("ParseResume", parse_request)
        
        if not resume_response.status.success:
            raise HTTPException(status_code=500, detail=f"Resume parsing failed: {resume_response.status.message}")
            
        resume_profile = resume_response.profile
        
        # 2. Call Matching Service (Batch Match)
        import matching_pb2
        
        match_request = matching_pb2.BatchMatchRequest(
            resume=resume_profile,
            limit=limit
        )
        
        match_response = await call_matching_service_resilient("BatchMatch", match_request)
        
        if not match_response.status.success:
            raise HTTPException(status_code=500, detail=f"Matching failed: {match_response.status.message}")
            
        # 3. Format Response
        results = []
        for res in match_response.results:
            results.append({
                "job_id": res.job_id,
                "score": res.score.overall_score,
                "reasoning": res.score.reasoning
            })
            
        return {"matches": results}

    except Exception as e:
        print(f"Match API Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
