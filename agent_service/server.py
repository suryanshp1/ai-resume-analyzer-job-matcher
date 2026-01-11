import grpc
from concurrent import futures
import sys
import os
import json

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))

class AgentServicer:
    def __init__(self):
        from agent_service.orchestrator import AgentOrchestrator
        self.orchestrator = AgentOrchestrator()

    def AnalyzeResume(self, request, context):
        try:
            from agent_pb2 import AnalyzeResumeResponse
            from common_pb2 import Status
            
            print("Received analysis request")
            
            # 1. Convert Inputs
            # In a real flow, we might fetch the data from the ID, or use the passed object.
            # Assuming 'resume.summary' contains the raw text if parsing happened in ResumeService
            resume_text = request.resume.summary or str(request.resume)
            job_text = request.target_job.description or str(request.target_job)
            
            # 2. Run Agents
            result = self.orchestrator.analyze_resume_compatibility(resume_text, job_text)
            
            # 3. Construct Response
            # result is a dict, hopefully matching our output structure
            
            summary = str(result.get("match_summary", result.get("raw_output", "")))
            advice = result.get("actionable_steps", [])
            if isinstance(advice, str):
                advice = [advice]
            
            confidence = float(result.get("match_score", 0.0))
            
            return AnalyzeResumeResponse(
                status=Status(success=True, code=200),
                analysis_summary=summary,
                advice=advice,
                match_confidence=confidence
            )

        except Exception as e:
            print(f"Error in Agent Service: {e}")
            from common_pb2 import Status
            from agent_pb2 import AnalyzeResumeResponse
            context.abort(grpc.StatusCode.INTERNAL, str(e))

    def Chat(self, request, context):
        """Chat endpoint for career advisor (not implemented yet)."""
        try:
            from agent_pb2 import ChatResponse
            from common_pb2 import Status
            
            # For now, return a simple response indicating this feature is not yet implemented
            return ChatResponse(
                status=Status(success=False, code=501, message="Chat feature not yet implemented"),
                response="The chat feature is coming soon!"
            )
        except Exception as e:
            print(f"Error in Chat: {e}")
            from common_pb2 import Status
            from agent_pb2 import ChatResponse
            context.abort(grpc.StatusCode.INTERNAL, str(e))

def serve():
    from agent_pb2_grpc import add_AgentServiceServicer_to_server
    
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    add_AgentServiceServicer_to_server(AgentServicer(), server)
    
    port = os.environ.get("PORT", "50053")
    server.add_insecure_port(f'[::]:{port}')
    print(f"Agent Service started on port {port}")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    # wait for imports
    import agent_pb2_grpc
    serve()
