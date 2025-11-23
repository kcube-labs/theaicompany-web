#!/bin/bash
# Build production Docker image for The AI Company website

set -e

echo "Building Docker image..."
docker build -f docker/Dockerfile -t theaicompany-web:latest .

echo "✅ Docker image built successfully"
docker images | grep theaicompany-web


