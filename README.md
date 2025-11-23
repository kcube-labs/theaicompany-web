# The AI Company Website

A standalone Next.js marketing website for The AI Company, featuring dynamic use cases, click-to-call functionality, and optional RAG-powered Knowledge Base chat.

## Features

- **Dynamic Use Cases**: Searchable and filterable portfolio of AI solutions
- **Click-to-Call**: 8 strategic locations throughout the site for direct phone contact
- **RAG Integration**: Optional AI Knowledge Base chat powered by RAG/Chroma services
- **Supabase Backend**: Cloud database for use cases and data management
- **Docker Ready**: Production-ready containerization
- **Python Management**: Easy-to-use management script for development and deployment

## Prerequisites

### Required
- Node.js 22.x
- npm
- Supabase account

### Optional
- **Docker Desktop** (only if you want to test production builds locally or build images before pushing to VM)
  - For local development: **NOT required** - just use `npm run dev`
  - For VM deployment: Docker is needed **on the VM**, not necessarily on your local machine
  - See [docs/DOCKER_REQUIREMENTS.md](docs/DOCKER_REQUIREMENTS.md) for detailed guidance

## Quick Start

### 1. Install Dependencies

```bash
npm install
```

### 2. Set Up Environment Variables

Create a `.env.local` file (copy from `.env.example`):

```bash
# Required
NEXT_PUBLIC_SUPABASE_URL=your_supabase_project_url
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_key
SUPABASE_SERVICE_ROLE_KEY=your_supabase_service_role_key
NEXT_PUBLIC_PHONE_NUMBER=+919873154007

# Optional
RAG_SERVICE_URL=https://rag.kcube-consulting.com
RAG_API_KEY=your_rag_api_key
NEXT_PUBLIC_APP_URL=https://growthrevenue-prod.grok.app
```

### 3. Set Up Supabase

1. Create a new Supabase project at https://supabase.com (use account: theaicompany007@gmail.com)
2. Run the migration script `migrations/init.sql` in your Supabase SQL editor
3. Update your `.env.local` with Supabase credentials

### 4. Seed Initial Data

```bash
npm run seed
```

### 5. Start Development Server

```bash
npm run dev
```

Visit http://localhost:3000

## Using the Python Management Script

For easier management, use the Python script:

```bash
python run-theaicompany-web.py
```

This provides an interactive menu for:
- Checking dependencies
- Setting up Supabase
- Seeding data
- Starting development server
- Building Docker images
- Managing deployments

## ngrok Integration

The project includes ngrok configuration support using `ngrok.config.json`:

### Configuration

The `ngrok.config.json` file contains:
- Account credentials (auth token, API key)
- Domain configuration (dev and prod)
- Active account selection

**Domains configured:**
- **Dev**: `revenuegrowth-dev.ngrok.app`
- **Prod**: `growthrevenue-prod.grok.app`

### Start ngrok Tunnel

**Using Python script (Recommended):**
```bash
# Dev-only mode (starts Next.js + ngrok with dev domain)
python run-theaicompany-web.py --dev-only

# Prod-only mode (builds Docker + prepares for VM deployment)
python run-theaicompany-web.py --prod-only

# Interactive menu
python run-theaicompany-web.py
# Then select option 5 (Prod) or 6 (Dev)
```

**Using npm scripts:**
```bash
# Production domain
npm run ngrok:prod

# Development domain
NGROK_ENV=dev npm run ngrok:dev
```

**Using PowerShell (Windows):**
```powershell
.\scripts\start-ngrok.ps1 -Environment prod
.\scripts\start-ngrok.ps1 -Environment dev
```

**Using Bash (Linux/Mac):**
```bash
bash scripts/start-ngrok.sh prod
bash scripts/start-ngrok.sh dev
```

## Docker Deployment

> **Note:** Docker is **optional** for local development. You can run `npm run dev` directly without Docker.  
> Docker is needed **on your VM** for production deployment. See [docs/DOCKER_REQUIREMENTS.md](docs/DOCKER_REQUIREMENTS.md) for details.

### Option 1: Build on VM (Recommended - No Local Docker Needed)

```bash
# 1. Push code to VM (via git or SCP)
# 2. SSH into VM
ssh user@your-vm-ip

# 3. On VM, build and run
cd /path/to/theaicompany-web
docker build -f docker/Dockerfile -t theaicompany-web:latest .
docker run -d -p 3000:3000 --name theaicompany-web-app theaicompany-web:latest
```

### Option 2: Build Locally, Deploy to VM (Requires Local Docker)

```bash
# Build image locally
python run-theaicompany-web.py --prod-only
# or manually:
docker build -f docker/Dockerfile -t theaicompany-web:latest .

# Tag and push to Google Container Registry
docker tag theaicompany-web:latest gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest
docker push gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest

# On VM, pull and run
ssh user@your-vm-ip
docker pull gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest
docker run -d -p 3000:3000 --name theaicompany-web-app gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest
```

### Test Production Build Locally (Requires Local Docker)

```bash
# Build and run locally
python run-theaicompany-web.py
# Select option 7: Build Docker Image
# Select option 8: Start Docker Container

# Or manually:
docker-compose -f docker/docker-compose.yml up -d
```

### Run with ngrok Tunnel

```bash
docker-compose -f docker/docker-compose.yml --profile tunnel up -d
```

This will start both the app and ngrok containers.

## Click-to-Call Locations

The website includes click-to-call functionality in 8 strategic locations:

1. **Hero Section**: Primary CTA button
2. **Service Cards**: Each of the 3 pillar cards
3. **Platform Section**: "Request a Platform Architecture Review" button
4. **Reputation Section**: "Reputation Emergency? Start Here" button
5. **Use Case Cards**: Each case study card
6. **Contact Section**: Main contact CTA (replaces form)
7. **Footer**: Phone number link
8. **Floating Button**: Persistent button (desktop + mobile)

Configure the phone number via `NEXT_PUBLIC_PHONE_NUMBER` environment variable.

## RAG Integration (Optional)

To enable the AI Knowledge Base chat:

1. Set `RAG_SERVICE_URL` in your environment
2. Set `RAG_API_KEY` if required
3. The chat modal will automatically use the RAG service
4. Falls back gracefully if RAG is unavailable

## Project Structure

```
theaicompany-web/
├── app/                    # Next.js App Router
│   ├── api/               # API routes
│   ├── components/         # React components
│   ├── layout.tsx          # Root layout
│   └── page.tsx            # Home page
├── lib/                    # Utilities
├── migrations/             # Database migrations
├── scripts/                # Seed scripts
├── docker/                 # Docker configuration
├── deploy/                 # Deployment scripts
└── run-theaicompany-web.py # Management script
```

## Environment Variables

### Required

- `NEXT_PUBLIC_SUPABASE_URL`: Supabase project URL
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`: Supabase anonymous key
- `SUPABASE_SERVICE_ROLE_KEY`: Supabase service role key (server-side)
- `NEXT_PUBLIC_PHONE_NUMBER`: Phone number for click-to-call

### Optional

- `RAG_SERVICE_URL`: RAG service endpoint
- `RAG_API_KEY`: RAG service API key
- `NEXT_PUBLIC_APP_URL`: Public URL of the website
- `NGROK_AUTH_TOKEN`: ngrok authentication token
- `NGROK_DOMAIN`: ngrok domain

## Development

```bash
# Install dependencies
npm install

# Run development server
npm run dev

# Build for production
npm run build

# Start production server
npm start

# Seed database
npm run seed
```

## Deployment

### Local Docker

```bash
docker-compose -f docker/docker-compose.yml up -d
```

### Google Cloud VM

1. Set up VM with Node.js 22.x
2. Clone repository
3. Set environment variables
4. Build and run Docker container
5. Configure ngrok for public access

See `deploy/vm-setup.sh` and `deploy/vm-deploy.sh` for automation scripts.

## License

Copyright © 2025 The AI Company. All rights reserved.

