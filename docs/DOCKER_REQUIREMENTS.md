# Docker Requirements Guide

## Quick Answer

**You have two options:**

1. **No Docker on Local Machine** (Recommended for most developers)
   - Run `npm run dev` directly for local development
   - Build Docker images **on the VM** when deploying
   - Simpler setup, less local dependencies

2. **Docker on Local Machine** (Optional, but useful)
   - Test production builds locally before deploying
   - Build images locally and push to VM
   - More control over the build process

## Detailed Scenarios

### Scenario 1: Local Development Only

**Docker Required: NO**

```bash
# Just run Next.js directly
npm run dev
# or
python run-theaicompany-web.py --dev-only
```

**What you need:**
- Node.js 22.x
- npm
- Supabase credentials

**What you don't need:**
- Docker Desktop
- Docker CLI

---

### Scenario 2: Local Development + Testing Production Build

**Docker Required: YES (on local machine)**

```bash
# Build and test production build locally
python run-theaicompany-web.py
# Select option 7: Build Docker Image
# Select option 8: Start Docker Container
```

**What you need:**
- Everything from Scenario 1
- Docker Desktop installed
- Docker CLI

**Benefits:**
- Test production build before deploying to VM
- Catch build issues early
- Ensure consistency between local and production

---

### Scenario 3: Deploy to VM (Production)

**Docker Required: YES (on VM, not necessarily on local machine)**

You have two approaches:

#### Option A: Build on VM (No local Docker needed)

```bash
# 1. Push code to VM (via git or SCP)
# 2. SSH into VM
ssh user@your-vm-ip

# 3. On VM, build and run
cd /path/to/theaicompany-web
docker build -f docker/Dockerfile -t theaicompany-web:latest .
docker run -d -p 3000:3000 --name theaicompany-web-app theaicompany-web:latest
```

**What you need:**
- Docker installed **on the VM**
- SSH access to VM
- No Docker needed on your local machine

#### Option B: Build Locally, Push to VM (Local Docker needed)

```bash
# 1. Build image locally
python run-theaicompany-web.py --prod-only

# 2. Tag and push to Google Container Registry
docker tag theaicompany-web:latest gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest
docker push gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest

# 3. On VM, pull and run
ssh user@your-vm-ip
docker pull gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest
docker run -d -p 3000:3000 --name theaicompany-web-app gcr.io/YOUR_PROJECT_ID/theaicompany-web:latest
```

**What you need:**
- Docker Desktop **on your local machine**
- Docker installed **on the VM**
- Google Cloud SDK for pushing images

---

## Recommended Workflow

### For Most Developers (No Local Docker)

1. **Local Development:**
   ```bash
   npm run dev
   # or
   python run-theaicompany-web.py --dev-only
   ```

2. **Deploy to VM:**
   - Push code to git repository
   - SSH into VM
   - Pull code and build Docker image on VM
   - Run container on VM

### For Advanced Users (With Local Docker)

1. **Local Development:**
   ```bash
   npm run dev
   ```

2. **Test Production Build Locally:**
   ```bash
   python run-theaicompany-web.py
   # Build and test Docker container locally
   ```

3. **Deploy to VM:**
   ```bash
   python run-theaicompany-web.py --prod-only
   # Build locally, push to GCR, deploy to VM
   ```

---

## Docker Installation

### If You Choose to Install Docker Locally

**Windows:**
- Download Docker Desktop from https://www.docker.com/products/docker-desktop
- Install and restart your computer
- Verify: `docker --version`

**Mac:**
- Download Docker Desktop from https://www.docker.com/products/docker-desktop
- Install and start Docker Desktop
- Verify: `docker --version`

**Linux:**
```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install docker.io docker-compose
sudo systemctl start docker
sudo systemctl enable docker

# Add your user to docker group (optional, to avoid sudo)
sudo usermod -aG docker $USER
```

---

## Summary Table

| Scenario | Local Docker Needed? | VM Docker Needed? |
|----------|---------------------|-------------------|
| Local development only | ❌ No | ❌ No |
| Test production build locally | ✅ Yes | ❌ No |
| Deploy to VM (build on VM) | ❌ No | ✅ Yes |
| Deploy to VM (build locally) | ✅ Yes | ✅ Yes |

---

## Recommendation

**For your use case, we recommend:**

1. **Start without Docker locally** - Just use `npm run dev` for development
2. **Install Docker on your VM** - This is where production runs
3. **Build images on the VM** - Simpler workflow, fewer dependencies locally

You can always add Docker locally later if you want to test production builds before deploying.

---

## Questions?

- **Q: Can I develop without Docker?**  
  A: Yes! Just use `npm run dev` for local development.

- **Q: Do I need Docker for the VM?**  
  A: Yes, if you want to run the production build on the VM.

- **Q: Can I build on VM instead of locally?**  
  A: Yes! This is actually the recommended approach for simplicity.

- **Q: What if I want to test production builds locally?**  
  A: Then you'll need Docker Desktop installed locally.


