#!/bin/bash
# Bash script to start ngrok with configured domain

ENVIRONMENT=${1:-prod}
PORT=${2:-3000}

echo "🚀 Starting ngrok tunnel..."

# Check if ngrok.config.json exists
if [ ! -f "ngrok.config.json" ]; then
    echo "❌ ngrok.config.json not found"
    exit 1
fi

# Read config (requires jq)
if ! command -v jq &> /dev/null; then
    echo "⚠️  jq not found. Installing basic parsing..."
    # Fallback: use grep/sed (basic)
    AUTH_TOKEN=$(grep -o '"authtoken": "[^"]*"' ngrok.config.json | head -1 | sed 's/.*"authtoken": "\([^"]*\)".*/\1/')
    DOMAIN=$(grep -o '"prod": "[^"]*"' ngrok.config.json | sed 's/.*"prod": "\([^"]*\)".*/\1/')
    
    if [ "$ENVIRONMENT" = "dev" ]; then
        DOMAIN=$(grep -o '"dev": "[^"]*"' ngrok.config.json | sed 's/.*"dev": "\([^"]*\)".*/\1/')
    fi
else
    # Use jq for proper JSON parsing
    ACTIVE_ACCOUNT=$(jq -r '.active_account' ngrok.config.json)
    AUTH_TOKEN=$(jq -r ".accounts.$ACTIVE_ACCOUNT.authtoken" ngrok.config.json)
    DOMAIN=$(jq -r ".domains.$ENVIRONMENT" ngrok.config.json)
fi

if [ -z "$AUTH_TOKEN" ]; then
    echo "❌ Auth token not found"
    exit 1
fi

if [ -z "$DOMAIN" ]; then
    echo "❌ Domain for environment '$ENVIRONMENT' not found"
    exit 1
fi

echo "📡 Environment: $ENVIRONMENT"
echo "🌐 Domain: $DOMAIN"
echo "🔌 Port: $PORT"

# Kill any existing ngrok processes
pkill ngrok 2>/dev/null
sleep 2

# Set auth token
export NGROK_AUTHTOKEN=$AUTH_TOKEN

# Start ngrok
echo ""
echo ">>> Starting ngrok..."
ngrok http $PORT --domain=$DOMAIN --log=stdout &

NGROK_PID=$!

echo "✅ ngrok started! (PID: $NGROK_PID)"
echo "🌐 Public URL: https://$DOMAIN"
echo "📊 Dashboard: http://localhost:4040"
echo ""
echo "Press Ctrl+C to stop ngrok"

# Wait for ngrok
trap "echo ''; echo '🛑 Stopping ngrok...'; kill $NGROK_PID 2>/dev/null; exit" INT TERM

wait $NGROK_PID


