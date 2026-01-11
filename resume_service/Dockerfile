FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (if any needed for pymupdf/grpc)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY resume_service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy shared generated protos
# We assume the build context is the root, and we have run codegen.
COPY shared /app/shared

# Copy service code
COPY resume_service /app/resume_service

# Env
ENV PYTHONPATH=/app

CMD ["python", "resume_service/server.py"]
