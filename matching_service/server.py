import grpc
from concurrent import futures
import sys
import os
import json
import psycopg2
from sentence_transformers import SentenceTransformer
import numpy as np

sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))

# Database connection
POSTGRES_URL = os.environ.get("POSTGRES_URL", "postgresql://user:password@postgres:5432/resume_db")
# Parse the URL manually or use a library, here simple split for demo
# Assuming default docker format: postgresql://user:password@host:port/db
try:
    from urllib.parse import urlparse
    result = urlparse(POSTGRES_URL)
    DB_HOST = result.hostname
    DB_PORT = result.port
    DB_USER = result.username
    DB_PASS = result.password
    DB_NAME = result.path[1:]
except:
    # Fallback details
    DB_HOST = "postgres"
    DB_PORT = "5432"
    DB_USER = "user"
    DB_PASS = "password"
    DB_NAME = "resume_db"

def get_db_connection():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASS,
        dbname=DB_NAME
    )
    return conn

class MatchingServicer:
    def __init__(self):
        print("Loading Sentence Transformer model...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        self._init_db()
        print("Matching Service Ready.")

    def _init_db(self):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            # Enable pgvector extension
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
            # Create jobs table with vector embeddings if not exists
            cur.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id SERIAL PRIMARY KEY,
                    job_id TEXT UNIQUE,
                    title TEXT,
                    description TEXT,
                    embedding vector(384)
                );
            """)
            conn.commit()
            cur.close()
            conn.close()
        except Exception as e:
            print(f"DB Init Error: {e}")

    def MatchResumeToJob(self, request, context):
        from matching_pb2 import MatchResponse, MatchScore
        from common_pb2 import Status
        
        try:
            # 1. Embed Resume Summary
            # In a real system you'd embed the whole profile or weighted sections.
            # Using 'summary' from ResumeProfile
            resume_text = request.resume.summary or " ".join([s.name for s in request.resume.skills])
            resume_embedding = self.model.encode(resume_text).tolist()

            # 2. Embed Job Description
            job_text = request.job.description
            job_embedding = self.model.encode(job_text).tolist()

            # 3. Calculate Cosine Similarity
            # using numpy for manual calc if just one-to-one
            a = np.array(resume_embedding)
            b = np.array(job_embedding)
            cos_sim = np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
            
            # 4. Generate some reasoning (Mock/Simple for now, as Agent does deep reasoning)
            # The Matching Service mainly provides the numerical score.
            
            return MatchResponse(
                status=Status(success=True),
                score=MatchScore(
                    overall_score=float(cos_sim),
                    skills_score=float(cos_sim), # Proxy
                    reasoning=f"Semantic similarity score: {cos_sim:.2f}"
                )
            )
        except Exception as e:
            print(f"Match Error: {e}")
            return MatchResponse(status=Status(success=False, message=str(e)))

    def BatchMatch(self, request, context):
        # Find best matches from DB for this resume
        from matching_pb2 import BatchMatchResponse, JobMatchResult, MatchScore
        from common_pb2 import Status
        
        try:
            resume_text = request.resume.summary or " ".join([s.name for s in request.resume.skills])
            embedding = self.model.encode(resume_text).tolist()
            
            conn = get_db_connection()
            cur = conn.cursor()
            # PGVector Cosine Distance (<=>)
            # We want similarity, so we order by distance ASC
            # vector string format: '[1,2,3]'
            
            limit = request.limit if request.limit > 0 else 5
            
            cur.execute("""
                SELECT job_id, title, 1 - (embedding <=> %s::vector) as similarity
                FROM jobs
                ORDER BY embedding <=> %s::vector
                LIMIT %s;
            """, (str(embedding), str(embedding), limit))
            
            rows = cur.fetchall()
            results = []
            for row in rows:
                job_id, title, sim = row
                results.append(JobMatchResult(
                    job_id=job_id,
                    score=MatchScore(overall_score=float(sim), reasoning=f"Match with {title}")
                ))
            
            cur.close()
            conn.close()
            
            return BatchMatchResponse(
                status=Status(success=True),
                results=results
            )
            
        except Exception as e:
             print(f"Batch Match Error: {e}")
             return BatchMatchResponse(status=Status(success=False, message=str(e)))

def serve():
    from matching_pb2_grpc import add_MatchingServiceServicer_to_server
    
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    add_MatchingServiceServicer_to_server(MatchingServicer(), server)
    
    port = os.environ.get("PORT", "50051")
    server.add_insecure_port(f'[::]:{port}')
    print(f"Matching Service started on port {port}")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
