import grpc
from concurrent import futures
import sys
import os
import uuid
import psycopg2
from sentence_transformers import SentenceTransformer

sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))

POSTGRES_URL = os.environ.get("POSTGRES_URL", "postgresql://user:password@postgres:5432/resume_db")

# Parse connection params (reusing logic or env vars)
try:
    from urllib.parse import urlparse
    result = urlparse(POSTGRES_URL)
    DB_HOST = result.hostname
    DB_PORT = result.port
    DB_USER = result.username
    DB_PASS = result.password
    DB_NAME = result.path[1:]
except:
    DB_HOST = "postgres"
    DB_PORT = "5432"
    DB_USER = "user"
    DB_PASS = "password"
    DB_NAME = "resume_db"

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        dbname=DB_NAME
    )

class JobServicer:
    def __init__(self):
        # We also need the model here to generate embeddings *before* insertion
        # Or we call MatchingService to get embedding.
        # For simplicity in this microservice pattern, let's load the model here too
        # or assume the DB logic is centralized. 
        # Ideally, Job Service shouldn't own the 'embedding' logic if Matching Service owns search.
        # But to write to the SAME table 'jobs' which has 'embedding', we need it.
        # Let's load the model.
        print("Loading Sentence Transformer model for ingestion...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2') 
        print("Job Service Ready.")

    def IngestJob(self, request, context):
        from job_pb2 import IngestJobResponse, JobPosting
        from common_pb2 import Status, Skill
        
        try:
            # 1. Parse/Clean (Mock: we assume raw_html might be passed, but for now we generate a dummy info if missing)
            # logic to scrape from request.url if needed...
            
            job_id = str(uuid.uuid4())
            title = request.title if request.title else "Scraped Job"
            description = request.description if request.description else f"Software Engineer Job (Source: {request.url})"
            
            # 2. Generate Embedding
            embedding = self.model.encode(description).tolist()
            
            # 3. Save to DB
            conn = get_db_connection()
            cur = conn.cursor()
            
            # Ensure table exists (Matching service might have created it, but race condition possible)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id SERIAL PRIMARY KEY,
                    job_id TEXT UNIQUE,
                    title TEXT,
                    description TEXT,
                    embedding vector(384)
                );
            """)
            
            cur.execute("""
                INSERT INTO jobs (job_id, title, description, embedding)
                VALUES (%s, %s, %s, %s::vector)
                RETURNING id;
            """, (job_id, title, description, str(embedding)))
            
            conn.commit()
            cur.close()
            conn.close()
            
            # 4. Return
            job = JobPosting(
                id=job_id,
                title=title,
                description=description,
                url=request.url
            )
            
            return IngestJobResponse(
                status=Status(success=True),
                job=job
            )

        except Exception as e:
            print(f"Ingest Error: {e}")
            from job_pb2 import IngestJobResponse
            from common_pb2 import Status
            return IngestJobResponse(status=Status(success=False, message=str(e)))

    def GetJobDetails(self, request, context):
        # Retrieve from DB
        from job_pb2 import GetJobResponse, JobPosting
        from common_pb2 import Status
        
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT job_id, title, description FROM jobs WHERE job_id = %s", (request.job_id,))
            row = cur.fetchone()
            cur.close()
            conn.close()
            
            if row:
                return GetJobResponse(
                    status=Status(success=True),
                    job=JobPosting(id=row[0], title=row[1], description=row[2])
                )
            else:
                return GetJobResponse(status=Status(success=False, message="Job not found"))
                
        except Exception as e:
            return GetJobResponse(status=Status(success=False, message=str(e)))

    def SearchJobs(self, request, context):
        # Search jobs by query
        from job_pb2 import SearchJobsResponse, JobPosting
        from common_pb2 import Status
        
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            
            # Build query with optional filters
            query = request.query if request.query else ""
            limit = request.limit if request.limit > 0 else 10
            offset = request.offset if request.offset >= 0 else 0
            
            # Simple text search on title and description
            if query:
                cur.execute("""
                    SELECT job_id, title, description 
                    FROM jobs 
                    WHERE title ILIKE %s OR description ILIKE %s
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s
                """, (f"%{query}%", f"%{query}%", limit, offset))
            else:
                cur.execute("""
                    SELECT job_id, title, description 
                    FROM jobs 
                    ORDER BY id DESC
                    LIMIT %s OFFSET %s
                """, (limit, offset))
            
            rows = cur.fetchall()
            
            # Get total count
            if query:
                cur.execute("""
                    SELECT COUNT(*) FROM jobs 
                    WHERE title ILIKE %s OR description ILIKE %s
                """, (f"%{query}%", f"%{query}%"))
            else:
                cur.execute("SELECT COUNT(*) FROM jobs")
            
            total_count = cur.fetchone()[0]
            
            cur.close()
            conn.close()
            
            # Build response
            jobs = []
            for row in rows:
                jobs.append(JobPosting(
                    id=row[0],
                    title=row[1],
                    description=row[2]
                ))
            
            return SearchJobsResponse(
                status=Status(success=True),
                jobs=jobs,
                total_count=total_count
            )
                
        except Exception as e:
            print(f"SearchJobs Error: {e}")
            return SearchJobsResponse(
                status=Status(success=False, message=str(e)),
                jobs=[],
                total_count=0
            )

def serve():
    from job_pb2_grpc import add_JobServiceServicer_to_server
    
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    add_JobServiceServicer_to_server(JobServicer(), server)
    
    port = os.environ.get("PORT", "50054")
    server.add_insecure_port(f'[::]:{port}')
    print(f"Job Service started on port {port}")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
