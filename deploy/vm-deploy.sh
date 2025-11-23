#!/bin/bash
# Deploy The AI Company website to Google Cloud VM

set -e

echo "Deploying The AI Company website..."

# Check if .env.local exists
if [ ! -f .env.local ]; then
    echo "❌ .env.local not found. Please create it with required environment variables."
    exit 1
fi

# Build Docker image
echo "Building Docker image..."
docker build -f docker/Dockerfile -t theaicompany-web:latest .

# Stop existing container if running
docker-compose -f docker/docker-compose.yml down || true

# Start new container
echo "Starting container..."
docker-compose -f docker/docker-compose.yml up -d

# Wait for container to be ready
echo "Waiting for application to start..."
sleep 5

# Check health
if curl -f http://localhost:3000/api/health > /dev/null 2>&1; then
    echo "✅ Application is running"
else
    echo "⚠️  Application may still be starting. Check logs with: docker-compose -f docker/docker-compose.yml logs"
fi

echo ""
echo "✅ Deployment completed"
echo "Application should be available at http://localhost:3000"
echo ""
echo "To set up ngrok tunnel:"
echo "  ngrok config add-authtoken YOUR_TOKEN"
echo "  ngrok http 3000 --domain=growthrevenue-prod.grok.app"


