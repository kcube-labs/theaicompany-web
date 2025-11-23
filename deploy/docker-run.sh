#!/bin/bash
# Run Docker container with ngrok (optional)

set -e

echo "Starting Docker container..."
docker-compose -f docker/docker-compose.yml up -d

echo "✅ Container started"
echo "App should be available at http://localhost:3000"
echo ""
echo "To view logs: docker-compose -f docker/docker-compose.yml logs -f"
echo "To stop: docker-compose -f docker/docker-compose.yml down"


