#!/bin/bash
set -e

# Directory setup
mkdir -p shared/generated

# Install grpcio-tools if not present (optional, better to assume env has it or run in docker)
# pip install grpcio-tools

# Generate code
# $1: proto file
function generate {
    python -m grpc_tools.protoc -I protos --python_out=shared/generated --grpc_python_out=shared/generated protos/$1
}

generate common.proto
generate resume.proto
generate agent.proto
generate job.proto
generate matching.proto

# Fix imports in generated files (Protoc generates absolute imports by default which can be tricky)
# Usually we rely on PYTHONPATH, which we set in Dockerfile.

echo "Proto generation complete."
