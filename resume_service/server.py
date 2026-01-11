import grpc
from concurrent import futures
import sys
import os

# Add parent directory to path to allow importing generated protos
sys.path.append(os.path.join(os.path.dirname(__file__), '../shared/generated'))

# NOTE: These imports will exist after we run the coding generation script
# from resume_pb2 import ParseResumeResponse, ResumeProfile, Experience, Education, Project
# from resume_pb2_grpc import ResumeServiceServicer, add_ResumeServiceServicer_to_server
# from common_pb2 import Status, Skill, DateRange

# Mocking imports for now to allow writing the file before generation exists
# In reality, we will generate them.

class ResumeServicer: # (ResumeServiceServicer):
    def __init__(self):
        from resume_service.parser import ResumeParser
        self.parser = ResumeParser()

    def ParseResume(self, request, context):
        # Dynamic import to avoid early failure before codegen
        try:
            from resume_pb2 import ParseResumeResponse, ResumeProfile
            from common_pb2 import Status
        except ImportError:
            # Fallback or error if not generated
            context.abort(grpc.StatusCode.INTERNAL, "Protos not generated")

        try:
            print(f"Received resume parsing request: {request.filename}")
            
            # 1. Extract Text
            data = self.parser.parse_pdf(request.file_content)
            raw_text = data.get("raw_text", "")

            # 2. Structure Data (Basic/Mock for MVP of *this* service)
            # As per plan, the AGENT does the deep structuring. 
            # But this service must return a ResumeProfile.
            # So we will populate the 'summary' field with the raw text
            # and let the Agent Service parse that raw text into fields if needed, 
            # or we do a quick pass here.
            
            # ideally we return just text if this is just an extractor, 
            # but the proto is specific: 'ResumeProfile'.
            # So let's put the raw text in 'summary' and leave others empty 
            # or do simple regex.
            
            profile = ResumeProfile(
                summary=raw_text, 
                full_name="Candidate (Extracted)" # Placeholder
            )

            return ParseResumeResponse(
                status=Status(success=True, code=200, message="Parsed successfully"),
                profile=profile
            )

        except Exception as e:
            print(f"Error parsing resume: {e}")
            from common_pb2 import Status
            from resume_pb2 import ParseResumeResponse
            return ParseResumeResponse(
                status=Status(success=False, code=500, message=str(e))
            )

def serve():
    # We will need the generated code for this to actually run.
    # self-contained for now.
    from resume_pb2_grpc import add_ResumeServiceServicer_to_server
    
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    add_ResumeServiceServicer_to_server(ResumeServicer(), server)
    
    port = os.environ.get("PORT", "50052")
    server.add_insecure_port(f'[::]:{port}')
    print(f"Resume Service started on port {port}")
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()
