#!/usr/bin/env python3
"""
The AI Company Website Management Script
Manages local development, Docker deployment, and VM deployment
Replicates structure from run-onlynereputation-agentic-app.py
"""

import subprocess
import time
import os
import sys
import json
import argparse

# Try to import colorama for colored output (Windows-friendly)
try:
    import colorama
    colorama.init(autoreset=True)
    HAS_COLORAMA = True
except ImportError:
    HAS_COLORAMA = False
    try:
        if os.name == 'nt':
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except:
        pass

# Color codes
if HAS_COLORAMA:
    from colorama import Fore, Style
    C_RESET = Style.RESET_ALL
    C_BOLD = Style.BRIGHT
    C_DIM = Style.DIM
    C_RED = Fore.RED
    C_GREEN = Fore.GREEN
    C_YELLOW = Fore.YELLOW
    C_BLUE = Fore.BLUE
    C_CYAN = Fore.CYAN
    C_MAGENTA = Fore.MAGENTA
    C_WHITE = Fore.WHITE
else:
    C_RESET = '\033[0m'
    C_BOLD = '\033[1m'
    C_DIM = '\033[2m'
    C_RED = '\033[31m'
    C_GREEN = '\033[32m'
    C_YELLOW = '\033[33m'
    C_BLUE = '\033[34m'
    C_CYAN = '\033[36m'
    C_MAGENTA = '\033[35m'
    C_WHITE = '\033[37m'

# Ensure stdout uses UTF-8
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    else:
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

# Track spawned processes
_spawned_processes = []

def print_step(number, title):
    print(f"\n{C_CYAN}{C_BOLD}{'=' * 70}{C_RESET}")
    print(f"{C_CYAN}{C_BOLD}STEP {number}: {title}{C_RESET}")
    print(f"{C_CYAN}{C_BOLD}{'=' * 70}{C_RESET}")

def print_success(msg):
    print(f"{C_GREEN}{C_BOLD}✅{C_RESET} {C_GREEN}{msg}{C_RESET}")

def print_warn(msg):
    print(f"{C_YELLOW}{C_BOLD}⚠️{C_RESET} {C_YELLOW}{msg}{C_RESET}")

def print_error(msg):
    print(f"{C_RED}{C_BOLD}❌{C_RESET} {C_RED}{msg}{C_RESET}")

def print_info(msg):
    print(f"{C_BLUE}{C_BOLD}ℹ️{C_RESET} {C_BLUE}{msg}{C_RESET}")

def print_header(msg):
    print(f"\n{C_MAGENTA}{C_BOLD}{msg}{C_RESET}")

def run_cmd(cmd, shell=True, background=False, timeout=60, stream_output=False):
    """Run a shell command with support for background execution and streaming."""
    print(f"\n{C_DIM}>>> Running: {cmd}{C_RESET}\n")
    if background:
        popen_kwargs = dict(shell=shell, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.name == 'nt':
            try:
                popen_kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
            except Exception:
                pass
        p = subprocess.Popen(cmd, **popen_kwargs)
        print_success(f"Started in background (PID: {p.pid})")
        _spawned_processes.append(p)
        return p
    
    if stream_output:
        print(f"{C_BLUE}[INFO] Streaming output in real-time...{C_RESET}\n")
        try:
            process = subprocess.Popen(
                cmd, 
                shell=shell, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.STDOUT,
                text=True, 
                encoding='utf-8', 
                errors='replace',
                bufsize=1,
                universal_newlines=True
            )
            
            stdout_lines = []
            def read_output():
                try:
                    for line in iter(process.stdout.readline, ''):
                        if not line:
                            break
                        line = line.rstrip()
                        stdout_lines.append(line)
                        print(f"{C_WHITE}{line}{C_RESET}")
                        sys.stdout.flush()
                except Exception as e:
                    print_error(f"Error reading output: {e}")
                finally:
                    if process.stdout:
                        process.stdout.close()
            
            import threading
            output_thread = threading.Thread(target=read_output, daemon=True)
            output_thread.start()
            
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                print_warn(f"Command timed out after {timeout} seconds")
                process.kill()
                try:
                    process.wait(timeout=5)
                except:
                    pass
                return subprocess.CompletedProcess(cmd, -1, stdout="\n".join(stdout_lines), stderr="Command timed out")
            
            output_thread.join(timeout=5)
            return subprocess.CompletedProcess(cmd, process.returncode, stdout="\n".join(stdout_lines), stderr="")
        except Exception as e:
            print_error(f"Error streaming output: {e}")
            stream_output = False
    
    if not stream_output:
        try:
            result = subprocess.run(cmd, shell=shell, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
            if result.stdout:
                print(result.stdout)
            if result.stderr:
                print_warn(result.stderr)
            return result
        except subprocess.TimeoutExpired:
            print_warn(f"Command timed out after {timeout} seconds")
            return subprocess.CompletedProcess(cmd, -1, stdout="", stderr="Command timed out")
        except UnicodeDecodeError:
            try:
                result = subprocess.run(cmd, shell=shell, capture_output=True, text=True, encoding='cp1252', errors='replace', timeout=timeout)
                if result.stdout:
                    print(result.stdout)
                if result.stderr:
                    print_warn(result.stderr)
                return result
            except subprocess.TimeoutExpired:
                print_warn(f"Command timed out after {timeout} seconds")
                return subprocess.CompletedProcess(cmd, -1, stdout="", stderr="Command timed out")

def check_port_in_use(port):
    """Check if a port is in use"""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(1)
    result = sock.connect_ex(('127.0.0.1', port))
    sock.close()
    return result == 0

def wait_for_server(url, max_attempts=30, delay=2):
    """Wait for a server to be ready by polling the URL"""
    try:
        import requests
        for i in range(max_attempts):
            try:
                resp = requests.get(url, timeout=2)
                if resp.status_code < 500:
                    return True
            except:
                pass
            if i < max_attempts - 1:
                time.sleep(delay)
        return False
    except ImportError:
        time.sleep(max_attempts * delay)
        return True

def get_ngrok_config():
    """Read ngrok.config.json and return config dict"""
    config_path = 'ngrok.config.json'
    if not os.path.exists(config_path):
        return None
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print_error(f"Error reading ngrok.config.json: {e}")
        return None

def get_ngrok_domain(environment='prod'):
    """Get ngrok domain for specified environment from config"""
    config = get_ngrok_config()
    if not config:
        return None
    
    domains = config.get('domains', {})
    return domains.get(environment)

def get_ngrok_auth_token():
    """Get ngrok auth token from config"""
    config = get_ngrok_config()
    if not config:
        return None
    
    active_account = config.get('active_account', 'theaicompany007')
    accounts = config.get('accounts', {})
    account = accounts.get(active_account, {})
    return account.get('authtoken')

def check_dependencies():
    """Verify Node.js, npm, and Docker are installed"""
    print_step(1, "Checking Dependencies")
    
    deps_ok = True
    
    # Check Node.js
    result = run_cmd('node --version', timeout=5)
    if result and result.returncode == 0:
        print_success(f"Node.js: {result.stdout.strip()}")
    else:
        print_error("Node.js not found. Please install Node.js 22.x")
        deps_ok = False
    
    # Check npm
    result = run_cmd('npm --version', timeout=5)
    if result and result.returncode == 0:
        print_success(f"npm: {result.stdout.strip()}")
    else:
        print_error("npm not found")
        deps_ok = False
    
    # Check Docker (optional for local dev, required for VM deployment)
    result = run_cmd('docker --version', timeout=5)
    if result and result.returncode == 0:
        print_success(f"Docker: {result.stdout.strip()}")
        print_info("   Docker is available - you can test production builds locally")
    else:
        print_warn("Docker not found (optional for local dev)")
        print_info("   You can still develop with 'npm run dev' without Docker")
        print_info("   Docker is needed on your VM for production deployment")
    
    # Check ngrok
    result = run_cmd('ngrok version', timeout=5)
    if result and result.returncode == 0:
        print_success(f"ngrok: {result.stdout.strip()}")
    else:
        print_warn("ngrok not found (optional, needed for tunneling)")
    
    return deps_ok

def setup_supabase():
    """Guide through Supabase setup"""
    print_step(2, "Supabase Setup")
    print_info("Please create a new Supabase project at https://supabase.com")
    print_info("Account: theaicompany007@gmail.com")
    print_info("\nAfter creating the project:")
    print_info("1. Run the migration: migrations/init.sql")
    print_info("2. Copy your project URL and keys to .env.local")
    print_info("3. Run: npm run seed (to seed initial data)")

def seed_initial_data():
    """Run seed script to populate use cases"""
    print_step(3, "Seeding Initial Data")
    result = run_cmd('npm run seed', timeout=60)
    if result and result.returncode == 0:
        print_success("Data seeded successfully")
    else:
        print_error("Failed to seed data. Check your Supabase configuration.")

def start_local_dev():
    """Start Next.js development server"""
    print_step(4, "Starting Local Development Server")
    
    if check_port_in_use(3000):
        print_warn("Port 3000 is already in use")
        response = input("Kill existing process and continue? (y/n): ")
        if response.lower() == 'y':
            if os.name == 'nt':
                run_cmd('netstat -ano | findstr :3000')
                print_info("Please manually kill the process using Task Manager")
            else:
                run_cmd('lsof -ti:3000 | xargs kill -9', timeout=5)
        else:
            return
    
    print_info("Starting Next.js dev server on http://localhost:3000")
    run_cmd('npm run dev', background=True)
    
    # Wait for server to be ready
    print_info("Waiting for server to start...")
    if wait_for_server('http://localhost:3000', max_attempts=15, delay=2):
        print_success("Server is ready at http://localhost:3000")
    else:
        print_warn("Server may still be starting. Check http://localhost:3000")

def start_ngrok_tunnel(environment='prod', port=3000):
    """Start ngrok tunnel with configured domain"""
    print_step(5, f"Starting ngrok Tunnel ({environment})")
    
    # Check if ngrok is installed
    result = run_cmd('ngrok version', timeout=5)
    if not result or result.returncode != 0:
        print_error("ngrok not found. Please install ngrok first.")
        print_info("Download from: https://ngrok.com/download")
        return False
    
    # Get domain from config
    domain = get_ngrok_domain(environment)
    if not domain:
        print_error(f"Domain for {environment} environment not found in ngrok.config.json")
        return False
    
    # Get auth token
    auth_token = get_ngrok_auth_token()
    if not auth_token:
        print_error("Auth token not found in ngrok.config.json")
        return False
    
    print_info(f"Domain: {domain}")
    print_info(f"Port: {port}")
    
    # Kill any existing ngrok processes
    print_info("Stopping any existing ngrok processes...")
    if os.name == 'nt':
        run_cmd('taskkill /IM ngrok.exe /F >nul 2>&1', timeout=5)
    else:
        run_cmd('pkill ngrok', timeout=5)
    time.sleep(2)
    
    # Set auth token
    os.environ['NGROK_AUTHTOKEN'] = auth_token
    
    # Start ngrok
    ngrok_cmd = f'ngrok http {port} --domain={domain} --log=stdout'
    print_info(f"Starting ngrok: {ngrok_cmd}")
    
    if os.name == 'nt':
        # Windows - start in background
        run_cmd(ngrok_cmd, background=True)
    else:
        # Linux/Mac - start in background
        run_cmd(f'nohup {ngrok_cmd} > ngrok.log 2>&1 &', background=True)
    
    # Wait for ngrok to start
    print_info("Waiting for ngrok tunnel to establish...")
    time.sleep(10)
    
    # Get ngrok URL from API
    ngrok_url = None
    try:
        import requests
        for i in range(10):
            try:
                resp = requests.get('http://127.0.0.1:4040/api/tunnels', timeout=2)
                if resp.status_code == 200:
                    data = resp.json()
                    tunnels = data.get('tunnels', [])
                    for tunnel in tunnels:
                        if tunnel.get('proto') == 'https':
                            ngrok_url = tunnel.get('public_url')
                            break
                    if ngrok_url:
                        break
            except:
                pass
            time.sleep(2)
    except ImportError:
        print_warn("requests module not available, cannot verify ngrok URL")
    
    if ngrok_url:
        print_success(f"ngrok tunnel established: {ngrok_url}")
        # Save to file
        try:
            with open('ngrok-url.txt', 'w', encoding='utf-8') as f:
                f.write(ngrok_url)
            print_success("Saved ngrok URL to ngrok-url.txt")
        except Exception as e:
            print_warn(f"Could not save ngrok URL to file: {e}")
        return True
    else:
        print_warn("ngrok tunnel may not be ready. Check http://localhost:4040")
        return False

def build_docker():
    """Build Docker image"""
    print_step(6, "Building Docker Image")
    
    # Check if Docker is available
    result = run_cmd('docker --version', timeout=5)
    if not result or result.returncode != 0:
        print_error("Docker is not installed or not running")
        print_info("Docker is optional for local development")
        print_info("You can:")
        print_info("  1. Install Docker Desktop (to test production builds locally)")
        print_info("  2. Build on VM instead (SSH into VM and build there)")
        print_info("See docs/DOCKER_REQUIREMENTS.md for details")
        return False
    
    print_info("Building production Docker image...")
    result = run_cmd('docker build -f docker/Dockerfile -t theaicompany-web:latest .', timeout=600, stream_output=True)
    if result and result.returncode == 0:
        print_success("Docker image built successfully")
        print_info("You can now:")
        print_info("  1. Test locally: docker-compose -f docker/docker-compose.yml up -d")
        print_info("  2. Push to VM: Tag and push to Google Container Registry")
        return True
    else:
        print_error("Docker build failed")
        return False

def start_docker():
    """Run Docker container"""
    print_step(7, "Starting Docker Container")
    result = run_cmd('docker-compose -f docker/docker-compose.yml up -d', timeout=60)
    if result and result.returncode == 0:
        print_success("Docker container started")
        print_info("App should be available at http://localhost:3000")
        return True
    else:
        print_error("Failed to start Docker container")
        return False

def check_status():
    """Check service health"""
    print_header("Service Status Check")
    
    # Check if dev server is running
    if check_port_in_use(3000):
        try:
            import requests
            resp = requests.get('http://localhost:3000/api/health', timeout=2)
            if resp.status_code == 200:
                print_success("Next.js dev server is running")
            else:
                print_warn(f"Server responded with status {resp.status_code}")
        except:
            print_warn("Cannot verify server status")
    else:
        print_info("No server running on port 3000")
    
    # Check ngrok
    ngrok_url = None
    if os.path.exists('ngrok-url.txt'):
        try:
            with open('ngrok-url.txt', 'r') as f:
                ngrok_url = f.read().strip()
        except:
            pass
    
    if ngrok_url:
        try:
            import requests
            resp = requests.get(ngrok_url, timeout=5)
            if resp.status_code < 500:
                print_success(f"ngrok tunnel: ACTIVE ({ngrok_url})")
            else:
                print_warn(f"ngrok tunnel: Active but app responding with status {resp.status_code}")
        except:
            print_warn(f"ngrok tunnel: URL found but not accessible")
    else:
        print_info("ngrok tunnel: Not configured or not active")

def start_dev_only_mode():
    """Dev-only mode: Start ngrok for port 3000, start Next.js"""
    print_header("=" * 70)
    print_header("The AI Company Website - Dev-Only Mode")
    print_header("=" * 70)
    
    print_info("Mode: Development (ngrok tunnel + local Next.js)")
    print_info("Domain: revenuegrowth-dev.ngrok.app")
    
    # Step 1: Check dependencies
    if not check_dependencies():
        print_error("Dependencies check failed")
        return False
    
    # Step 2: Start Next.js (if not running)
    if not check_port_in_use(3000):
        print_step(2, "Starting Next.js Development Server")
        start_local_dev()
        time.sleep(5)
    else:
        print_success("Next.js already running on port 3000")
    
    # Step 3: Start ngrok tunnel (dev domain)
    print_step(3, "Starting ngrok Tunnel (Dev)")
    success = start_ngrok_tunnel('dev', port=3000)
    
    if success:
        print_success("Dev-only mode started successfully!")
        print_info("🌐 Local: http://localhost:3000")
        if os.path.exists('ngrok-url.txt'):
            with open('ngrok-url.txt', 'r') as f:
                ngrok_url = f.read().strip()
                print_info(f"🌐 Public: {ngrok_url}")
        print_info("📊 ngrok Dashboard: http://localhost:4040")
        return True
    else:
        print_error("Failed to start dev-only mode")
        return False

def start_prod_only_mode():
    """Production-only mode: Build Docker, deploy to VM (placeholder)"""
    print_header("=" * 70)
    print_header("The AI Company Website - Production-Only Mode")
    print_header("=" * 70)
    
    print_info("Mode: Production (Docker build + VM deployment)")
    print_info("Domain: growthrevenue-prod.grok.app")
    
    # Step 1: Check dependencies
    if not check_dependencies():
        print_error("Dependencies check failed")
        return False
    
    # Step 2: Build Docker image
    print_step(2, "Building Docker Image")
    if not build_docker():
        print_error("Docker build failed")
        return False
    
    # Step 3: Deploy to VM (placeholder)
    print_step(3, "Deploying to Google Cloud VM")
    print_warn("VM deployment is a placeholder. Manual steps required:")
    print_info("1. Push Docker image to Google Container Registry")
    print_info("2. SSH into VM and pull the image")
    print_info("3. Run container on VM")
    print_info("4. Configure ngrok tunnel on VM if needed")
    
    print_success("Production mode setup completed!")
    print_info("Next: Deploy Docker image to your Google Cloud VM")
    return True

def main_menu():
    """Main interactive menu"""
    while True:
        print_header("\n" + "=" * 70)
        print_header("The AI Company Website - Management Menu")
        print_header("=" * 70)
        print("\n1. Check Dependencies")
        print("2. Setup Supabase (Instructions)")
        print("3. Seed Initial Data")
        print("4. Start Local Development")
        print("5. Start ngrok Tunnel (Prod)")
        print("6. Start ngrok Tunnel (Dev)")
        print("7. Build Docker Image")
        print("8. Start Docker Container")
        print("9. Check Status")
        print("10. Exit")
        
        choice = input("\nSelect an option: ").strip()
        
        if choice == '1':
            check_dependencies()
        elif choice == '2':
            setup_supabase()
        elif choice == '3':
            seed_initial_data()
        elif choice == '4':
            start_local_dev()
        elif choice == '5':
            start_ngrok_tunnel('prod')
        elif choice == '6':
            start_ngrok_tunnel('dev')
        elif choice == '7':
            build_docker()
        elif choice == '8':
            start_docker()
        elif choice == '9':
            check_status()
        elif choice == '10':
            print_success("Goodbye!")
            break
        else:
            print_error("Invalid option")
        
        input("\nPress Enter to continue...")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description="The AI Company Website Management Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  %(prog)s                    # Interactive menu
  %(prog)s --dev-only         # Dev mode: ngrok -> port 3000
  %(prog)s --prod-only        # Prod mode: Docker build + VM deploy
        """
    )
    
    parser.add_argument('--dev-only', action='store_true',
                       help='Dev-only mode: Start ngrok for port 3000, start Next.js')
    parser.add_argument('--prod-only', action='store_true',
                       help='Production-only mode: Build Docker, deploy to VM')
    
    args = parser.parse_args()
    
    try:
        if args.dev_only:
            start_dev_only_mode()
        elif args.prod_only:
            start_prod_only_mode()
        else:
            main_menu()
    except KeyboardInterrupt:
        print("\n\n" + C_YELLOW + "Interrupted by user" + C_RESET)
        sys.exit(0)
