import os
import json
import pika
import redis
import time
import sys

# Add shared
sys.path.append(os.path.join(os.path.dirname(__file__), '../shared'))
sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))

from agent_service.orchestrator import AgentOrchestrator
from telemetry import setup_telemetry, setup_logging
from prometheus_client import start_http_server, Counter

setup_telemetry("agent-worker")
setup_logging("agent-worker")

# Metrics
RESUME_PROCESSED = Counter('resume_processed_total', 'Total resumes processed', ['status'])
RESUME_PROCESSING_TIME = Counter('resume_processing_seconds', 'Time spent processing resume')

# Config
RABBITMQ_HOST = os.environ.get("RABBITMQ_HOST", "rabbitmq")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")

print("Starting Analysis Worker...")

# Initialize Logic
orchestrator = AgentOrchestrator()
r_cache = redis.Redis(host=REDIS_HOST, port=6379, db=0)

def process_task(ch, method, properties, body):
    try:
        data = json.loads(body)
        task_id = data["task_id"]
        resume_data = data["resume"] # dict
        job_description = data["job_description"]
        
        print(f"Propagating Task {task_id}")
        
        # Redis: Update status
        r_cache.set(f"task:{task_id}", json.dumps({"status": "processing", "stage": "agents_working"}))
        
        # Logic
        # We need to convert dict back to string or whatever orchestrator needs
        
        # Convert resume dict to text summary for the agents
        resume_text_summary = f"""
        Summary: {resume_data.get('summary', '')}
        Skills: {resume_data.get('skills', [])}
        Experience: {resume_data.get('experience', [])}
        Education: {resume_data.get('education', [])}
        """
        
        # Track Start Time
        start_time = time.time()
        
        result = orchestrator.analyze_resume_compatibility(resume_text_summary, job_description)
        
        duration = time.time() - start_time
        
        # FinOps: Estimate Cost (Mock calculation based on length)
        # Assuming GPT-4 Input ~$0.03/1k, Output ~$0.06/1k
        # This is rough estimation as we don't have exact usage from AutoGen easily exposed in top level return yet
        # unless we parse the 'chat_history'.
        input_tokens = len(resume_text_summary) / 4 + len(job_description) / 4
        output_tokens = len(str(result)) / 4
        estimated_cost = (input_tokens / 1000 * 0.03) + (output_tokens / 1000 * 0.06)
        
        # Final Result
        final_output = {
            "status": "completed",
            "analysis": str(result.get("match_summary", result.get("raw_output", ""))),
            "advice": result.get("actionable_steps", []),
            "match_confidence": float(result.get("match_score", 0.0)),
            "meta": {
                "duration_seconds": round(duration, 2),
                "estimated_cost_usd": round(estimated_cost, 4),
                "model": "gpt-4o-mini"
            }
        }
        
        # Save to Redis
        r_cache.set(f"task:{task_id}", json.dumps(final_output))
        print(f"Task {task_id} Completed. Cost: ${round(estimated_cost, 4)}")
        
        # Metrics
        RESUME_PROCESSED.labels(status='success').inc()
        RESUME_PROCESSING_TIME.inc(duration)

        # Ack
        ch.basic_ack(delivery_tag=method.delivery_tag)
        
    except Exception as e:
        print(f"Worker Error: {e}")
        # Metrics
        RESUME_PROCESSED.labels(status='failed').inc()
        
        # Optionally Nack or retry
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        # Update redis
        if 'task_id' in locals():
             r_cache.set(f"task:{task_id}", json.dumps({"status": "failed", "error": str(e)}))

def main():
    while True:
        try:
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
            channel = connection.channel()
            channel.queue_declare(queue='analysis_tasks', durable=True)
            
            # Prefetch=1 ensures fair dispatch
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue='analysis_tasks', on_message_callback=process_task)
            
            print(' [*] Waiting for messages. To exit press CTRL+C')
            channel.start_consuming()
        except Exception as e:
            print(f"Connection failed, retrying in 5s: {e}")
            time.sleep(5)

if __name__ == '__main__':
    # Start Metrics Server
    start_http_server(8001) 
    main()
