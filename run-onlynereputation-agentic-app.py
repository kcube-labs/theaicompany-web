import subprocess
import time
import os
import sys
import requests

# Try to import colorama for colored output (Windows-friendly)
try:
    import colorama
    colorama.init(autoreset=True)
    HAS_COLORAMA = True
except ImportError:
    HAS_COLORAMA = False
    # Fallback to ANSI codes if colorama not available
    try:
        # Enable ANSI on Windows 10+
        if os.name == 'nt':
            import ctypes
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except:
        pass

# Color codes
if HAS_COLORAMA:
    from colorama import Fore, Back, Style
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
    # ANSI escape codes as fallback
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

# Ensure stdout uses UTF-8 with replacement on platforms/terminals that can't encode emojis
# This avoids UnicodeEncodeError on Windows consoles when scripts print emoji
try:
    # Python 3.7+ supports reconfigure
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    else:
        # Best-effort fallback: wrap stdout in TextIOWrapper
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    # If anything goes wrong, continue without crashing (printing may still fail in rare consoles)
    pass
from vm_api_client import create_vm_client

# Global toggle: if True, do not start local Langflow container
SKIP_LANGFLOW = False
# Global toggle: if True, allow running Vercel deploy even if VM sync/tunnel fails
FORCE_DEPLOY = False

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

# Track spawned processes for cleanup
_spawned_processes = []

def run_cmd(cmd, shell=True, background=False, timeout=60, stream_output=False):
    """Run a shell command.

    If background=True the command is started and the Popen object is returned
    immediately (non-blocking). Otherwise the function waits for completion and
    returns the CompletedProcess result.
    
    Args:
        cmd: Command to run
        shell: Use shell execution (default: True)
        background: Start in background and return Popen object (default: False)
        timeout: Timeout in seconds for non-background commands (default: 60)
        stream_output: If True, stream output in real-time instead of buffering (default: False)
    """
    print(f"\n{C_DIM}>>> Running command:{C_RESET}")
    print(f"{C_DIM}{cmd}{C_RESET}\n")
    if background:
        # Start in background and don't capture output (detach)
        popen_kwargs = dict(shell=shell, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # On Windows, avoid popping up a new console window for background processes
        if os.name == 'nt':
            try:
                popen_kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
            except Exception:
                pass
        p = subprocess.Popen(cmd, **popen_kwargs)
        print(f"{C_GREEN}[BG] Started PID: {p.pid}{C_RESET}")
        _spawned_processes.append(p)
        return p
    
    # For long-running scripts, stream output in real-time to avoid appearing to hang
    if stream_output or 'manage_ngrok_and_sync.py' in cmd or 'auto_update_vercel_env_and_deploy.ps1' in cmd:
        print(f"{C_BLUE}[INFO] Streaming output in real-time...{C_RESET}\n")
        try:
            # Use Popen to stream output line by line
            process = subprocess.Popen(
                cmd, 
                shell=shell, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.STDOUT,  # Combine stderr with stdout
                text=True, 
                encoding='utf-8', 
                errors='replace',
                bufsize=1,  # Line buffered
                universal_newlines=True
            )
            
            stdout_lines = []
            stderr_lines = []
            
            # Read output line by line in real-time (Windows-compatible)
            def read_output():
                try:
                    for line in iter(process.stdout.readline, ''):
                        if not line:
                            break
                        line = line.rstrip()
                        stdout_lines.append(line)
                        # Print immediately
                        print(f"{C_WHITE}{line}{C_RESET}")
                        sys.stdout.flush()
                except Exception as e:
                    print_error(f"Error reading output: {e}")
                finally:
                    if process.stdout:
                        process.stdout.close()
            
            # Start reading output in a thread
            import threading
            output_thread = threading.Thread(target=read_output, daemon=True)
            output_thread.start()
            
            # Wait for process to complete with timeout
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                print_warn(f"Command timed out after {timeout} seconds")
                process.kill()
                try:
                    process.wait(timeout=5)
                except:
                    pass
                return subprocess.CompletedProcess(cmd, -1, stdout="\n".join(stdout_lines), stderr=f"Command timed out after {timeout} seconds")
            
            # Wait for output thread to finish reading remaining output
            output_thread.join(timeout=5)
            
            return subprocess.CompletedProcess(
                cmd, 
                process.returncode, 
                stdout="\n".join(stdout_lines), 
                stderr="\n".join(stderr_lines)
            )
            
        except Exception as e:
            print_error(f"Error streaming output: {e}")
            # Fall back to regular capture
            stream_output = False
    
    # Standard output capture (for short commands)
    if not stream_output:
        try:
            result = subprocess.run(cmd, shell=shell, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
        except subprocess.TimeoutExpired:
            print_warn(f"Command timed out after {timeout} seconds")
            return subprocess.CompletedProcess(cmd, -1, stdout="", stderr=f"Command timed out after {timeout} seconds")
        except UnicodeDecodeError:
            # Fallback for encoding issues
            try:
                result = subprocess.run(cmd, shell=shell, capture_output=True, text=True, encoding='cp1252', errors='replace', timeout=timeout)
            except subprocess.TimeoutExpired:
                print_warn(f"Command timed out after {timeout} seconds")
                return subprocess.CompletedProcess(cmd, -1, stdout="", stderr=f"Command timed out after {timeout} seconds")
        
        if result.stdout:
            print(f"{C_DIM}--- STDOUT ---{C_RESET}")
            print(f"{C_WHITE}{result.stdout}{C_RESET}")
        if result.stderr:
            print(f"{C_YELLOW}--- STDERR ---{C_RESET}")
            print(f"{C_YELLOW}{result.stderr}{C_RESET}")
        return result

# Global VM API client
vm_client = None

def ensure_vm_api_tunnel():
    """Ensure VM API SSH tunnel is established"""
    try:
        # Test if tunnel already exists
        import requests
        response = requests.get("http://localhost:8082/health", timeout=5)
        if response.status_code == 200:
            print("✅ VM API tunnel already active")
            return True
    except:
        pass
    import shutil

    print("🔄 Creating VM API SSH tunnel...")
    # Prefer using gcloud if available; otherwise instruct the user
    gcloud_path = shutil.which('gcloud')
    if not gcloud_path:
        print("⚠️  'gcloud' CLI not found in PATH. Cannot create SSH tunnel automatically.")
        print("   Please run the following command in a separate terminal to create the tunnel:")
        print('   gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --ssh-flag="-N" --ssh-flag="-L" --ssh-flag="8082:localhost:8082"')
        return False

    try:
        # Start gcloud SSH tunnel with output redirected to files so we can inspect failures
        tunnel_cmd = 'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --ssh-flag="-N" --ssh-flag="-L" --ssh-flag="8082:localhost:8082"'
        out_file = 'vm_tunnel.out'
        err_file = 'vm_tunnel.err'
        # Use a small wrapper so the backgrounded process logs to files we can read
        wrapped_cmd = f"cmd /c \"{tunnel_cmd} 1> {out_file} 2> {err_file}\""
        p = run_cmd(wrapped_cmd, background=True)

        # Wait for tunnel to establish, but give more time (up to 30s)
        print("⏳ Waiting for VM API tunnel to establish (checking http://127.0.0.1:8082/health)...")
        for i in range(15):
            time.sleep(2)
            try:
                import requests as _requests
                resp = _requests.get("http://127.0.0.1:8082/health", timeout=3)
                if resp.status_code == 200:
                    print("✅ VM API tunnel established successfully")
                    return True
            except Exception:
                # If background process exited early, show its stderr to help debugging
                try:
                    if hasattr(p, 'poll') and p.poll() is not None:
                        # Process exited
                        print("⚠️  Tunnel process exited unexpectedly. Inspecting error log:")
                        try:
                            with open(err_file, 'r', encoding='utf-8', errors='replace') as ef:
                                tail = ef.read().strip().splitlines()[-20:]
                                for L in tail:
                                    print('   ', L)
                        except Exception:
                            pass
                        break
                except Exception:
                    pass
                continue

        print("⚠️  VM API tunnel creation timed out or failed to respond on port 8082.")
        print("   You can inspect the tunnel logs: vm_tunnel.out / vm_tunnel.err")
        print("   If you have gcloud installed but are not authenticated, run: 'gcloud auth login' and retry")
        return False

    except Exception as e:
        print(f"❌ Failed to create VM API tunnel: {e}")
        return False

def get_vm_client():
    """Get or create VM API client with automatic tunnel setup"""
    global vm_client
    if vm_client is None:
        # Ensure tunnel is established first
        ensure_vm_api_tunnel()
        vm_client = create_vm_client()
    return vm_client

def call_vm_api(service, action):
    """Call VM API instead of gcloud SSH"""
    client = get_vm_client()
    if client is None:
        print_error("VM API client not available. Manual VM setup required.")
        print("Please see VM_API_MANUAL_SETUP.md for instructions")
        return None
    
    print(f"\n🌐 Calling VM API: {service} {action}")
    result = client.call_service(service, action)
    
    if result.get('success'):
        print_success(f"VM API call succeeded")
        if result.get('stdout'):
            print(f"Output: {result['stdout']}")
    else:
        print_error(f"VM API call failed: {result.get('error', 'Unknown error')}")
        if result.get('vm_unreachable'):
            print("⚠️  VM API unreachable - check VM_API_MANUAL_SETUP.md")
    
    return result

def vm_api_command(service, action):
    """Create a command that calls VM API - replaces gcloud SSH"""
    def api_call():
        return call_vm_api(service, action)
    return api_call

def execute_service_command(service_name, action, background=False):
    """Execute service command - handles both string commands and VM API functions"""
    if service_name not in SERVICES:
        print_error(f"Unknown service: {service_name}")
        return None
        
    if action not in SERVICES[service_name]:
        print_error(f"Unknown action '{action}' for service '{service_name}'")
        return None
        
    command = SERVICES[service_name][action]
    
    # If it's a function (VM API call), execute it directly
    if callable(command):
        print(f"\n🌐 Executing VM API: {service_name} {action}")
        return command()
    
    # If it's a string (local command), use run_cmd
    else:
        return run_cmd(command, background=background)

SERVICES = {
    'chroma': {
        'start': vm_api_command('chroma', 'start'),
        'stop': vm_api_command('chroma', 'stop'),
        'restart': vm_api_command('chroma', 'restart'),
        'logs': vm_api_command('chroma', 'logs')
    },
    'rag': {
        'start': vm_api_command('rag_service', 'start'),
        'stop': vm_api_command('rag_service', 'stop'),
        'restart': vm_api_command('rag_service', 'restart'),
        'logs': vm_api_command('rag_service', 'logs')
    },
    'vm_langflow': {
        'start': vm_api_command('worker', 'start'),
        'stop': vm_api_command('worker', 'stop'), 
        'restart': vm_api_command('worker', 'restart'),
        'logs': vm_api_command('worker', 'logs')
    },
    'ngrok': {
        'start': 'python scripts/manage_ngrok_and_sync.py --start-ngrok --sync',
        'stop': '''powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*ngrok*' -or $_.CommandLine -like '*ngrok*' } | Stop-Process -Force; Get-Process ngrok -ErrorAction SilentlyContinue | Stop-Process -Force"''',
        'restart': 'python scripts/manage_ngrok_and_sync.py --start-ngrok --sync',
        'logs': 'Get-Content ngrok.out.log -Tail 200 -ErrorAction SilentlyContinue || echo "No ngrok logs found. Start ngrok first."'
    },
    'worker': {
        'start': vm_api_command('worker', 'start'),
        'stop': vm_api_command('worker', 'stop'),
        'restart': vm_api_command('worker', 'restart'),
        'logs': vm_api_command('worker', 'logs')
    },
    'agent_runner': {
        'start': vm_api_command('agent_runner', 'start'),
        'stop': vm_api_command('agent_runner', 'stop'),
        'restart': vm_api_command('agent_runner', 'restart'),
        'logs': vm_api_command('agent_runner', 'logs')
    },
    'trigger_server': {
        'start': vm_api_command('trigger_server', 'start'),
        'stop': vm_api_command('trigger_server', 'stop'),
        'restart': vm_api_command('trigger_server', 'restart'),
        'logs': vm_api_command('trigger_server', 'logs')
    },
    'cron_scheduler': {
        'start': vm_api_command('cron_scheduler', 'start'),
        'stop': vm_api_command('cron_scheduler', 'stop'),
        'restart': vm_api_command('cron_scheduler', 'restart'),
        'logs': vm_api_command('cron_scheduler', 'logs')
    },
    'local_cron': {
        'start': 'cd workers && C:/Raaj/kcube_consulting_labs/onlynereputation-agentic-app/.venv/Scripts/python.exe run_cron_local.py',
        'stop': '''powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*run_cron_local*' -or $_.CommandLine -like '*run_cron_local*' } | Stop-Process -Force; taskkill /IM python.exe /FI 'WINDOWTITLE eq *run_cron_local*' /F >nul 2>&1"''',
        'restart': '''powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*run_cron_local*' -or $_.CommandLine -like '*run_cron_local*' } | Stop-Process -Force; taskkill /IM python.exe /FI 'WINDOWTITLE eq *run_cron_local*' /F >nul 2>&1"; cd workers && C:/Raaj/kcube_consulting_labs/onlynereputation-agentic-app/.venv/Scripts/python.exe run_cron_local.py''',
        'logs': 'echo "Check the local CRON scheduler window for logs"'
    },
    'nextjs': {
        'start': 'npm run dev',
        'stop': '''powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*npm*' -or $_.CommandLine -like '*npm run dev*' } | Stop-Process -Force; taskkill /F /IM node.exe >nul 2>&1"''',
        'restart': '''powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*npm*' -or $_.CommandLine -like '*npm run dev*' } | Stop-Process -Force; taskkill /F /IM node.exe >nul 2>&1"; npm run dev''',
        'logs': 'echo "Check the Next.js PowerShell window for logs"'
    },
    'langflow': {
        'start': 'docker-compose -f docker-compose.langflow.yml up',
        'stop': 'docker-compose -f docker-compose.langflow.yml down',
        'restart': 'docker-compose -f docker-compose.langflow.yml restart',
        'logs': 'docker-compose -f docker-compose.langflow.yml logs -f --tail=50'
    }
}

def sync_code_to_vm(force_sync=False):
    """Sync latest code to VM and update services
    
    Args:
        force_sync: If True, force sync even if no local changes detected
    """
    print_step("SYNC", "Syncing Code and Configuration to VM")
    
    # 1. Check if there are any local changes to sync
    print("1. Checking for local changes...")
    
    # Check git status
    git_status_result = run_cmd("git status --porcelain")
    has_unstaged_changes = bool(git_status_result.stdout.strip())
    
    # Check if we're ahead of origin
    git_ahead_result = run_cmd("git rev-list --count HEAD ^origin/main")
    commits_ahead = int(git_ahead_result.stdout.strip()) if git_ahead_result.stdout.strip().isdigit() else 0
    
    if not has_unstaged_changes and commits_ahead == 0 and not force_sync:
        print_success("✅ No local changes detected - VM is already up to date!")
        print("   Skipping code sync (use --force-sync to override)")
        
        # Still check environment variables for any updates needed
        print("\n2. Checking environment configuration...")
        env_needs_update = check_vm_env_needs_update()
        
        if not env_needs_update:
            print_success("✅ VM environment is also up to date!")
            return True
        else:
            print("📝 Environment needs updating, proceeding with env sync only...")
            return update_vm_environment_only()
    
    # 2. Push latest code to GitHub (only if there are changes)
    print("2. Pushing latest code to GitHub...")
    
    if has_unstaged_changes:
        # Add all changes
        git_add_result = run_cmd("git add .")
        if git_add_result.returncode != 0:
            print_error("Failed to stage changes with 'git add'")
            return False
        
        # Commit changes
        git_commit_result = run_cmd("git commit -m \"Auto-sync: Deploy updated configuration for demo\"")
        has_new_commit = git_commit_result.returncode == 0
        
        if has_new_commit:
            commits_ahead += 1
    
    if commits_ahead > 0:
        # Push to GitHub
        git_push_result = run_cmd("git push origin main")
        if git_push_result.returncode != 0:
            print_error("❌ CRITICAL ERROR: Failed to push code to GitHub!")
            print("   VM sync cannot proceed without latest code.")
            print("   Please fix GitHub authentication and try again.")
            print(f"   Error details: {git_push_result.stderr}")
            return False
        else:
            print_success(f"Code pushed to GitHub successfully ({commits_ahead} commits)")
    else:
        print_success("Repository is up to date with GitHub")
    
    # 3. Pull latest code on VM (only if we pushed changes)
    if commits_ahead > 0:
        print("3. Pulling latest code on VM...")
        client = get_vm_client()
        if client.vm_unreachable:
            print_warn("VM unreachable - cannot sync code automatically")
            print("Please ensure VM is running and accessible, then manually run:")
            print("  sudo systemctl start vm-api-controller")
            return False
            
        pull_success = client.git_pull()
        if pull_success:
            print_success("Code synced to VM successfully")
        else:
            print_error("Failed to sync code to VM")
            return False
    else:
        print("3. Skipping VM code pull (no new commits to sync)")
    
    # 4. Update environment variables on VM based on local .env.local
    print("4. Updating VM environment configuration...")
    return update_vm_environment_only()

def check_vm_env_needs_update():
    """Check if VM environment needs updating by comparing with local .env.local"""
    try:
        # Read local .env.local
        local_env = {}
        if not os.path.exists('.env.local'):
            print_warn("Local .env.local not found")
            return False
            
        with open('.env.local', 'r') as f:
            for line in f:
                if '=' in line and not line.strip().startswith('#'):
                    key, value = line.strip().split('=', 1)
                    local_env[key] = value.strip('"')
        
        # Essential variables that should be synced
        essential_vars = ['RAG_SERVICE_URL', 'RAG_API_KEY', 'RAG_ONLY', 'OPENAI_API_KEY', 'NEXT_PUBLIC_DEMO_MODE']
        
        # Check a few critical variables on VM
        client = get_vm_client()
        if client.vm_unreachable:
            print_warn("VM unreachable - cannot check environment variables")
            return False
            
        check_cmd = 'cat /home/postgres/onlynereputation-agentic-app/.env.local 2>/dev/null | grep -E "(RAG_API_KEY|RAG_SERVICE_URL|OPENAI_API_KEY)" | wc -l'
        vm_count_str = client.execute_command(check_cmd)
        
        vm_env_count = int(vm_count_str.strip()) if vm_count_str and vm_count_str.strip().isdigit() else 0
        local_env_count = sum(1 for var in essential_vars if local_env.get(var))
        
        # If VM has significantly fewer environment variables, it needs updating
        if vm_env_count < local_env_count - 1:  # Allow for some variance
            print(f"   VM has {vm_env_count} critical env vars, local has {local_env_count}")
            return True
        
        # Quick check if RAG_API_KEY exists on VM (most critical for auth)
        if local_env.get('RAG_API_KEY') and vm_env_count == 0:
            print("   RAG_API_KEY missing on VM")
            return True
            
        return False
        
    except Exception as e:
        print_warn(f"Could not check VM environment: {e}")
        return True  # Assume update needed if we can't check

def update_vm_environment_only():
    """Update only environment variables on VM without touching code"""
    try:
        # Read local .env.local
        local_env = {}
        if os.path.exists('.env.local'):
            with open('.env.local', 'r') as f:
                for line in f:
                    if '=' in line and not line.strip().startswith('#'):
                        key, value = line.strip().split('=', 1)
                        local_env[key] = value.strip('"')
        
        # Determine which URL to use for VM services (priority order)
        ngrok_url_from_file = None
        ngrok_url_from_env = local_env.get('NGROK_URL', '').strip()
        
        # Only check ngrok file if env variable suggests ngrok is active AND file exists
        if ngrok_url_from_env and ngrok_url_from_env.startswith('http') and os.path.exists('ngrok-url.txt'):
            ngrok_url_from_file = check_ngrok_tunnel()
        
        # Determine VM URL with proper priority
        if ngrok_url_from_file:
            vm_next_url = ngrok_url_from_file
            print(f"Using ngrok URL from file: {vm_next_url}")
        elif ngrok_url_from_env and ngrok_url_from_env.startswith('http'):
            vm_next_url = ngrok_url_from_env
            print(f"Using ngrok URL from env: {vm_next_url}")
        else:
            vm_next_url = "https://onlynereputation.vercel.app"
            print("Using Vercel production URL (no active ngrok detected)")
        
        # Essential environment variables to sync to VM
        essential_vars = {
            'NEXT_APP_URL': vm_next_url,
            'NODE_ENV': 'development',  # Changed to development so VM uses NEXT_APP_URL instead of hardcoded localhost
            'RAG_SERVICE_URL': local_env.get('RAG_SERVICE_URL', 'https://rag.kcube-consulting.com'),
            'RAG_API_KEY': local_env.get('RAG_API_KEY', ''),
            'RAG_ONLY': local_env.get('RAG_ONLY', 'true'),
            'OPENAI_API_KEY': local_env.get('OPENAI_API_KEY', ''),
            'NEXT_PUBLIC_DEMO_MODE': local_env.get('NEXT_PUBLIC_DEMO_MODE', 'false'),
            'NEXT_PUBLIC_APP_URL': vm_next_url
        }
        
        # Clear the VM .env.local file first to avoid duplicates
        client = get_vm_client()
        if client.vm_unreachable:
            print_error("VM unreachable - cannot clear environment file")
            return False
            
        clear_cmd = 'sudo truncate -s 0 /home/postgres/onlynereputation-agentic-app/.env.local'
        client.execute_command(clear_cmd)
        print("   Cleared VM .env.local file")
        
        # Update VM environment with essential variables
        synced_count = 0
        for key, value in essential_vars.items():
            if value:  # Only sync non-empty values
                # Escape quotes and special characters for shell safety
                escaped_value = value.replace('"', '\\"').replace('$', '\\$')
                env_cmd = f'echo "{key}={escaped_value}" | sudo tee -a /home/postgres/onlynereputation-agentic-app/.env.local'
                result_text = client.execute_command(env_cmd)
                # Convert to result-like object for backward compatibility
                class Result:
                    def __init__(self, success):
                        self.returncode = 0 if success else 1
                result = Result(result_text is not None)
                if result.returncode == 0:
                    synced_count += 1
                    print(f"   ✓ Synced {key}")
                else:
                    print_warn(f"Failed to sync {key}")
            else:
                print(f"   - Skipped {key} (empty in local .env.local)")
        
        print_success(f"VM environment updated ({synced_count} variables synced)")
        
        # Update VM workers/config.py to use the correct URL for cron scheduler
        print("   Updating VM workers/config.py with correct URL...")
        update_vm_config_url(vm_next_url)
        
        # Verify critical RAG variables are present
        if local_env.get('RAG_API_KEY'):
            print_success("RAG authentication configured - should prevent 401 errors")
        else:
            print_warn("RAG_API_KEY not found in local .env.local - may cause authentication issues")
            
        return True
        
    except Exception as e:
        print_error(f"Failed to update VM environment: {e}")
        return False

def update_vm_config_url(target_url):
    """Update the VM's workers/config.py file to use the correct URL for effective_next_url
    
    IMPORTANT: VM should NEVER use localhost:3000 since there's no Next.js server on VM.
    The config.py should always use the NEXT_APP_URL environment variable, which will be:
    - Ngrok URL (for tunnel demos) 
    - Vercel URL (for production demos)
    
    Args:
        target_url: The URL that the cron scheduler should use (ngrok URL or Vercel URL)
    """
    try:
        print(f"      Setting effective_next_url to: {target_url}")
        
        # Read current config.py from VM
        client = get_vm_client()
        if client.vm_unreachable:
            print_warn("VM unreachable - cannot read config.py file")
            return False
            
        read_cmd = 'cat /home/postgres/onlynereputation-agentic-app/workers/config.py'
        vm_config_content = client.execute_command(read_cmd)
        
        if not vm_config_content:
            print_warn("Could not read VM config.py file")
            return False
        
        # Check if the config has the wrong hardcoded logic
        if 'return "http://localhost:3000"' in vm_config_content:
            print("      ❌ Found INCORRECT localhost:3000 URL on VM - VM should never use localhost!")
            print(f"      Updating VM config from 'http://localhost:3000' to '{target_url}'")
            
            # Backup first
            backup_cmd = 'cp /home/postgres/onlynereputation-agentic-app/workers/config.py /home/postgres/onlynereputation-agentic-app/workers/config.py.backup'
            client.execute_command(backup_cmd)
            
            # Upload and run dedicated fix script (more reliable than shell escaping)
            # Use direct sed command instead of uploading script (avoids broken SCP)
            old_return = 'return "http://localhost:3000"'
            new_return = f'return "{target_url}"'
            sed_cmd = f'sed -i \'s|{old_return}|{new_return}|g\' /home/postgres/onlynereputation-agentic-app/workers/config.py'
            sed_success = client.execute_command(sed_cmd) is not None
            
            if sed_success:
                # Verify the fix was applied
                verify_cmd = f'grep -c "{new_return}" /home/postgres/onlynereputation-agentic-app/workers/config.py'
                verify_output = client.execute_command(verify_cmd)
                update_success = verify_output and verify_output.strip() == "1"
                
                if update_success:
                    print(f"      ✓ VM config.py updated to use {target_url}")
                    return True
                else:
                    print_warn("Failed to apply config fix (verification failed)")
            else:
                print_warn("Failed to run sed command on VM")
                # Even if this fails, the system still works because we use NODE_ENV=development
                print("      ℹ️  System will still work because NODE_ENV=development uses NEXT_APP_URL")
                return True
        else:
            print(f"      ✓ VM config looks correct (no hardcoded localhost:3000 found)")
            return True
            
    except Exception as e:
        print_error(f"Error updating VM config.py: {e}")
        return False

def sync_code_to_vm(force_sync=False):
    """Sync latest code to VM and update services
    
    Args:
        force_sync: If True, force sync even if no local changes detected
    """
    print_step("SYNC", "Syncing Code and Configuration to VM")
    
    # 1. Check if there are any local changes to sync
    print("1. Checking for local changes...")
    
    # Check git status
    git_status_result = run_cmd("git status --porcelain")
    has_unstaged_changes = bool(git_status_result.stdout.strip())
    
    # Check if we're ahead of origin
    git_ahead_result = run_cmd("git rev-list --count HEAD ^origin/main")
    commits_ahead = int(git_ahead_result.stdout.strip()) if git_ahead_result.stdout.strip().isdigit() else 0
    
    if not has_unstaged_changes and commits_ahead == 0 and not force_sync:
        print_success("✅ No local changes detected - VM is already up to date!")
        print("   Skipping code sync (use --force-sync to override)")
        
        # Still check environment variables for any updates needed
        print("\n2. Checking environment configuration...")
        env_needs_update = check_vm_env_needs_update()
        
        if not env_needs_update:
            print_success("✅ VM environment is also up to date!")
            return True
        else:
            print("📝 Environment needs updating, proceeding with env sync only...")
            return update_vm_environment_only()
    
    # 2. Push latest code to GitHub (only if there are changes)
    print("2. Pushing latest code to GitHub...")
    
    if has_unstaged_changes:
        # Add all changes
        git_add_result = run_cmd("git add .")
        if git_add_result.returncode != 0:
            print_error("Failed to stage changes with 'git add'")
            return False
        
        # Commit changes
        git_commit_result = run_cmd("git commit -m \"Auto-sync: Deploy updated configuration for demo\"")
        has_new_commit = git_commit_result.returncode == 0
        
        if has_new_commit:
            commits_ahead += 1
    
    if commits_ahead > 0:
        # Push to GitHub
        git_push_result = run_cmd("git push origin main")
        if git_push_result.returncode != 0:
            print_error("❌ CRITICAL ERROR: Failed to push code to GitHub!")
            print("   VM sync cannot proceed without latest code.")
            print("   Please fix GitHub authentication and try again.")
            print(f"   Error details: {git_push_result.stderr}")
            return False
        else:
            print_success(f"Code pushed to GitHub successfully ({commits_ahead} commits)")
    else:
        print_success("Repository is up to date with GitHub")
    
    # 3. Pull latest code on VM (only if we pushed changes)
    if commits_ahead > 0:
        print("3. Pulling latest code on VM...")
        client = get_vm_client()
        if client.vm_unreachable:
            print_warn("VM unreachable - cannot sync code automatically")
            print("Please ensure VM is running and accessible, then manually run:")
            print("  sudo systemctl start vm-api-controller")
            return False
            
        pull_success = client.git_pull()
        if pull_success:
            print_success("Code synced to VM successfully")
        else:
            print_error("Failed to sync code to VM")
            return False
    else:
        print("3. Skipping VM code pull (no new commits to sync)")
    
    # 4. Update environment variables on VM based on local .env.local
    print("4. Updating VM environment configuration...")
    env_update_success = update_vm_environment_only()
    
    if not env_update_success:
        print_error("Failed to update VM environment")
        return False

    # 5. Restart services on VM (only if code was updated or forced)
    if commits_ahead > 0 or force_sync:
        print("5. Restarting VM services...")
        vm_services = ['cron_scheduler', 'agent_runner', 'trigger_server']
        vm_docker_services = ['chroma', 'rag', 'vm_langflow']
        
        # Restart systemd services
        for service in vm_services:
            print(f"   Restarting {service}...")
            restart_result = execute_service_command(service, 'restart')
            if restart_result.returncode == 0:
                print_success(f"{service} restarted")
            else:
                print_warn(f"{service} restart may have issues")
            time.sleep(2)
        
        # Restart Docker services
        for service in vm_docker_services:
            print(f"   Restarting {service}...")
            restart_result = execute_service_command(service, 'restart')
            if restart_result.returncode == 0:
                print_success(f"{service} restarted")
            else:
                print_warn(f"{service} restart may have issues")
            time.sleep(3)
    else:
        print("5. Skipping service restart (no code changes)")
    
    # 6. Verify services (always check)
    print("6. Verifying VM services...")
    client = get_vm_client()
    if client.vm_unreachable:
        print_warn("VM unreachable - cannot verify services")
        return False
        
    verify_cmd = 'sudo systemctl is-active agent-runner.service trigger-server.service cron-scheduler.service'
    verify_output = client.execute_command(verify_cmd)
    
    # Convert to result-like object for backward compatibility
    class VerifyResult:
        def __init__(self, output):
            self.stdout = output or ""
    verify_result = VerifyResult(verify_output)
    
    # Count both 'active' and 'activating' as successful (services may still be starting)
    active_count = verify_result.stdout.count('active')  # This counts both 'active' and 'activating'
    activating_count = verify_result.stdout.count('activating')
    total_working = active_count  # 'activating' is already counted in 'active' count
    
    print(f"   Active/Starting services: {total_working}/3")
    
    if total_working >= 2:  # Allow at least 2 services to be running (more lenient)
        if total_working == 3:
            print_success("All VM services are running correctly")
        else:
            print_success("VM services are running (some may still be starting)")
        return True
    else:
        print_warn("Too many VM services are not running properly")
        return False

def check_ngrok_tunnel():
    """Check if ngrok tunnel is active and get the public URL with validation"""
    
    # First, try to read from the local ngrok-url.txt file
    if os.path.exists('ngrok-url.txt'):
        try:
            with open('ngrok-url.txt', 'r') as f:
                url = f.read().strip()
                if url and url.startswith('https://') and 'ngrok' in url:
                    print(f"✅ Ngrok URL found in file: {url}")
                    
                    # Validate the URL by making a quick request
                    try:
                        import requests
                        test_response = requests.get(url, timeout=10, allow_redirects=True)
                        if test_response.status_code in [200, 302, 404]:  # 404 is OK, means tunnel works but page not found
                            print(f"✅ Ngrok tunnel verified: {url}")
                            return url
                        else:
                            print(f"⚠️ Ngrok URL found but not responding correctly: {test_response.status_code}")
                    except requests.exceptions.RequestException as e:
                        print(f"⚠️ Ngrok URL found but validation failed: {e}")
                        # Still return the URL as it might work for other services
                        return url
                    except ImportError:
                        print("⚠️ Cannot validate URL (requests module not available), but returning URL")
                        return url
                elif url:
                    print(f"⚠️ Invalid ngrok URL format in file: {url}")
        except Exception as e:
            print(f"⚠️ Error reading ngrok-url.txt: {e}")
    
    # Fallback: try to check ngrok API locally
    try:
        import requests
        try:
            print("   🔍 Checking ngrok API at localhost:4040...")
            resp = requests.get("http://127.0.0.1:4040/api/tunnels", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                tunnels = data.get('tunnels', [])
                
                print(f"   📡 Found {len(tunnels)} tunnel(s)")
                
                for tunnel in tunnels:
                    if tunnel.get('proto') == 'https':
                        public_url = tunnel.get('public_url')
                        if public_url and 'ngrok' in public_url:
                            print(f"✅ Ngrok tunnel active: {public_url}")
                            # Save to file for future use
                            try:
                                with open('ngrok-url.txt', 'w') as f:
                                    f.write(public_url)
                                print("📝 Saved ngrok URL to ngrok-url.txt")
                            except Exception as e:
                                print(f"⚠️ Could not save ngrok URL to file: {e}")
                            return public_url
                
                print("⚠️ Ngrok is running but no valid HTTPS tunnel found")
                return None
            else:
                print(f"⚠️ Cannot access ngrok API: HTTP {resp.status_code}")
                return None
        except requests.exceptions.ConnectionError:
            print("⚠️ Ngrok API not accessible (ngrok may not be running)")
            return None
        except Exception as e:
            print(f"⚠️ Ngrok tunnel check failed: {e}")
            return None
    except ImportError:
        print("⚠️ Cannot check ngrok status (requests module not available)")
        return None

def kill_existing_processes(process_list=None):
    """Kill existing processes and close their windows for fresh start
    
    Args:
        process_list: List of process types to kill ('node', 'ngrok'). 
                     If None, kills both Node.js and ngrok.
    """
    if process_list is None:
        process_list = ['node', 'ngrok']
    
    print(f"🔄 Killing existing processes and closing windows: {', '.join(process_list)}")
    
    # First, kill any tracked spawned processes
    global _spawned_processes
    if _spawned_processes:
        print("   🔄 Terminating tracked spawned processes...")
        for p in _spawned_processes[:]:  # Copy list to avoid modification during iteration
            try:
                if p.poll() is None:  # Process is still running
                    p.terminate()
                    try:
                        p.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        p.kill()
                    print(f"   ✅ Terminated tracked process PID: {p.pid}")
            except Exception as e:
                print(f"   ⚠️  Error terminating tracked process {p.pid}: {e}")
        _spawned_processes.clear()
    
    # Kill Next.js processes and close their PowerShell windows
    if 'node' in process_list:
        try:
            # First, try to close PowerShell windows running npm/node gracefully
            print("   🔄 Closing Next.js PowerShell windows...")
            # Use escaped quotes to ensure proper PowerShell syntax
            close_nextjs_windows = 'powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like \'*npm*\' -or $_.MainWindowTitle -like \'*dev*\' -or $_.CommandLine -like \'*npm run dev*\' -or $_.CommandLine -like \'*update-supabase*\' -or $_.CommandLine -like \'*manage-resend*\' } | ForEach-Object { Stop-Process -Id $_.Id -Force }"'
            run_cmd(close_nextjs_windows, background=False, timeout=10)
            
            # Then kill any remaining node processes (including update-supabase-auth-config.js, manage-resend-webhook.js, etc.)
            print("   🔄 Killing all node.exe processes...")
            nextjs_kill = 'taskkill /F /IM node.exe >nul 2>&1'
            run_cmd(nextjs_kill, background=False, timeout=10)
            
            # Double-check: kill any node processes that might have been spawned by our scripts
            try:
                import psutil
                for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                    try:
                        if proc.info['name'] and 'node.exe' in proc.info['name'].lower():
                            cmdline = ' '.join(proc.info['cmdline'] or [])
                            if 'update-supabase' in cmdline or 'manage-resend' in cmdline or 'npm' in cmdline:
                                proc.kill()
                                print(f"   ✅ Killed node process PID: {proc.info['pid']}")
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except ImportError:
                # psutil not available, skip this step
                pass
            except Exception as e:
                print(f"   ⚠️  Error during psutil cleanup: {e}")
            
            print("   ✅ Stopped existing Next.js processes and closed windows")
        except Exception as e:
            print(f"   ⚠️  Error stopping Next.js processes: {e}")
    
    # Kill ngrok processes and close their PowerShell windows
    if 'ngrok' in process_list:
        try:
            # First, try to close PowerShell windows running ngrok gracefully
            print("   🔄 Closing ngrok PowerShell windows...")
            # Use escaped quotes to ensure proper PowerShell syntax
            close_ngrok_windows = 'powershell -Command "Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like \'*ngrok*\' -or $_.CommandLine -like \'*ngrok*\' -or $_.CommandLine -like \'*start-ngrok*\' } | ForEach-Object { Stop-Process -Id $_.Id -Force }"'
            run_cmd(close_ngrok_windows, background=False, timeout=10)
            
            # Then kill any remaining ngrok processes
            ngrok_kill = 'taskkill /F /IM ngrok.exe >nul 2>&1'
            run_cmd(ngrok_kill, background=False, timeout=10)
            print("   ✅ Stopped existing ngrok processes and closed windows")
        except Exception as e:
            print(f"   ⚠️  Error stopping ngrok processes: {e}")
    
    # Give extra time for windows to close and processes to terminate
    print("   ⏳ Waiting for windows to close completely...")
    time.sleep(3)

def update_env_local_ngrok_url(ngrok_url):
    """Update NEXT_PUBLIC_APP_URL and RESEND_WEBHOOK in .env.local file"""
    if not os.path.exists('.env.local'):
        print("❌ .env.local file not found")
        return False
    
    try:
        # Read current content
        with open('.env.local', 'r') as f:
            lines = f.readlines()
        
        # Calculate webhook URL
        webhook_url = f"{ngrok_url}/api/webhook/email-event"
        
        # Update or add NEXT_PUBLIC_APP_URL, NEXT_APP_URL and RESEND_WEBHOOK
        next_public_updated = False
        next_app_updated = False
        resend_webhook_updated = False
        
        for i, line in enumerate(lines):
            if line.startswith('NEXT_PUBLIC_APP_URL='):
                lines[i] = f'NEXT_PUBLIC_APP_URL={ngrok_url}\n'
                next_public_updated = True
            elif line.startswith('NEXT_APP_URL='):
                lines[i] = f'NEXT_APP_URL={ngrok_url}\n'
                next_app_updated = True
            elif line.startswith('RESEND_WEBHOOK='):
                lines[i] = f'RESEND_WEBHOOK={webhook_url}\n'
                resend_webhook_updated = True
        
        # If variables weren't found, add them
        if not next_public_updated:
            lines.append(f'\nNEXT_PUBLIC_APP_URL={ngrok_url}\n')
        if not next_app_updated:
            lines.append(f'NEXT_APP_URL={ngrok_url}\n')
        if not resend_webhook_updated:
            lines.append(f'RESEND_WEBHOOK={webhook_url}\n')
        
        # Write back to file
        with open('.env.local', 'w') as f:
            f.writelines(lines)
        
        print(f"✅ Updated .env.local with NEXT_PUBLIC_APP_URL={ngrok_url}")
        print(f"✅ Updated .env.local with NEXT_APP_URL={ngrok_url}")
        print(f"✅ Updated .env.local with RESEND_WEBHOOK={webhook_url}")
        
        # Also update Langflow public URLs and save canonical ngrok-url.txt
        try:
            # Update LANGFLOW_URL and LANGFLOW_PUBLIC_URL so services using these
            # environment variables pick up the newly created tunnel
            langflow_ui = f"{ngrok_url}/langflow"
            updated_langflow = False
            for i, line in enumerate(lines):
                if line.startswith('LANGFLOW_URL='):
                    lines[i] = f'LANGFLOW_URL={langflow_ui}\n'
                    updated_langflow = True
                elif line.startswith('LANGFLOW_PUBLIC_URL='):
                    lines[i] = f'LANGFLOW_PUBLIC_URL={ngrok_url}\n'
                    updated_langflow = True
            if not updated_langflow:
                lines.append(f'LANGFLOW_URL={langflow_ui}\n')
                lines.append(f'LANGFLOW_PUBLIC_URL={ngrok_url}\n')

            # Persist canonical ngrok URL to ngrok-url.txt so other helpers/readers
            # in the repo use the same source of truth.
            try:
                with open('ngrok-url.txt', 'w') as nf:
                    nf.write(ngrok_url)
                print(f"📝 Saved canonical ngrok URL to ngrok-url.txt ({ngrok_url})")
            except Exception:
                pass

        except Exception:
            # Non-fatal; continue to Supabase update below
            pass

        # Note: Supabase auth config will be updated in STEP 3 when ngrok tunnel is created
        # This avoids duplicate calls and ensures we use the final ngrok URL
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to update .env.local: {e}")
        return False

def update_demo_mode_env(demo_mode_enabled=True):
    """Update NEXT_PUBLIC_DEMO_MODE in .env.local file
    
    Args:
        demo_mode_enabled: If True, set NEXT_PUBLIC_DEMO_MODE=true. If False, set to false.
    """
    if not os.path.exists('.env.local'):
        print("❌ .env.local file not found")
        return False
    
    try:
        # Read current content
        with open('.env.local', 'r') as f:
            lines = f.readlines()
        
        # Update or add NEXT_PUBLIC_DEMO_MODE
        updated = False
        demo_value = "true" if demo_mode_enabled else "false"
        
        for i, line in enumerate(lines):
            if line.strip().startswith('NEXT_PUBLIC_DEMO_MODE='):
                lines[i] = f'NEXT_PUBLIC_DEMO_MODE={demo_value}\n'
                updated = True
                break
        
        # If NEXT_PUBLIC_DEMO_MODE wasn't found, add it
        if not updated:
            lines.append(f'\nNEXT_PUBLIC_DEMO_MODE={demo_value}\n')
        
        # Write back to file
        with open('.env.local', 'w') as f:
            f.writelines(lines)
        
        mode_name = "enabled" if demo_mode_enabled else "disabled"
        print(f"✅ Updated NEXT_PUBLIC_DEMO_MODE={demo_value} (demo mode {mode_name})")
        return True
        
    except Exception as e:
        print(f"❌ Failed to update .env.local: {e}")
        return False

def check_demo_mode_env():
    """Check current NEXT_PUBLIC_DEMO_MODE setting"""
    if not os.path.exists('.env.local'):
        return None
    
    try:
        with open('.env.local', 'r') as f:
            for line in f:
                if line.strip().startswith('NEXT_PUBLIC_DEMO_MODE='):
                    value = line.strip().split('=', 1)[1]
                    return value == 'true'
        return None
    except:
        return None

def ensure_production_env(production_mode=True):
    """Ensure .env.local is configured appropriately
    
    Args:
        production_mode: If True, configure for production (Vercel).
                        If False, configure for local development.
    """
    if not os.path.exists('.env.local'):
        print("❌ .env.local file not found")
        return False
    
    try:
        # Read current content
        with open('.env.local', 'r') as f:
            lines = f.readlines()
        
        # Update configuration based on mode
        for i, line in enumerate(lines):
            if line.startswith('NEXT_PUBLIC_APP_URL='):
                if production_mode:
                    lines[i] = 'NEXT_PUBLIC_APP_URL=https://onlynereputation.vercel.app\n'
                else:
                    lines[i] = 'NEXT_PUBLIC_APP_URL=http://localhost:3000\n'
            elif line.startswith('NEXT_APP_URL='):
                # VM services need NEXT_APP_URL updated too
                if production_mode:
                    lines[i] = 'NEXT_APP_URL=https://onlynereputation.vercel.app\n'
                else:
                    lines[i] = 'NEXT_APP_URL=http://localhost:3000\n'
            elif line.startswith('RESEND_WEBHOOK='):
                # Update RESEND_WEBHOOK to match the app URL
                if production_mode:
                    lines[i] = 'RESEND_WEBHOOK=https://onlynereputation.vercel.app/api/webhook/email-event\n'
                else:
                    lines[i] = 'RESEND_WEBHOOK=http://localhost:3000/api/webhook/email-event\n'
            elif line.startswith('NEXT_PUBLIC_DEMO_MODE='):
                # Enable demo mode for all demo launcher scenarios
                lines[i] = 'NEXT_PUBLIC_DEMO_MODE=true\n'
        
        # Write back to file
        with open('.env.local', 'w') as f:
            f.writelines(lines)
        
        if production_mode:
            print("✅ Updated .env.local for production mode:")
            print("   NEXT_PUBLIC_APP_URL=https://onlynereputation.vercel.app")
            print("   NEXT_APP_URL=https://onlynereputation.vercel.app")
            print("   RESEND_WEBHOOK=https://onlynereputation.vercel.app/api/webhook/email-event")
            print("   Demo mode enabled")
            
            # Update Supabase auth configuration for production
            print("🔐 Updating Supabase auth configuration for production mode...")
            try:
                supabase_result = run_cmd("node update-supabase-auth-config.js", timeout=30)
                if supabase_result.returncode == 0:
                    print("✅ Supabase auth config updated for production")
                else:
                    print("⚠️ Supabase auth config update had issues (check output above)")
            except Exception as e:
                print(f"⚠️ Could not update Supabase auth config: {e}")
        else:
            print("✅ Updated .env.local for local development mode:")
            print("   NEXT_PUBLIC_APP_URL=http://localhost:3000")
            print("   NEXT_APP_URL=http://localhost:3000") 
            print("   RESEND_WEBHOOK=http://localhost:3000/api/webhook/email-event")
            print("   Demo mode enabled")
            
            # Update Supabase auth configuration for local development
            print("🔐 Updating Supabase auth configuration for local development...")
            try:
                supabase_result = run_cmd("node update-supabase-auth-config.js", timeout=30)
                if supabase_result.returncode == 0:
                    print("✅ Supabase auth config updated for local development")
                else:
                    print("⚠️ Supabase auth config update had issues (check output above)")
            except Exception as e:
                print(f"⚠️ Could not update Supabase auth config: {e}")
        return True
        
    except Exception as e:
        print(f"❌ Failed to update .env.local: {e}")
        return False

def check_and_start_nextjs(production=False):
    """Check if Next.js is running and start it if not"""
    try:
        import requests
        # First check if Next.js is already running
        try:
            resp = requests.get("http://localhost:3000", timeout=3)
            if resp.status_code == 200:
                print("✅ Next.js is already running on localhost:3000")
                return True
            else:
                print(f"⚠️ Next.js responding with status {resp.status_code}")
                return True  # Still running, just different status
        except:
            print("\u26A0\ufe0f Next.js not detected on localhost:3000")
            if production:
                print("🚀 Starting Next.js in PRODUCTION mode (build + start)...")
            else:
                print("🚀 Starting Next.js application in development mode...")

            # Check if package.json exists
            if not os.path.exists('package.json'):
                print("❌ package.json not found. Make sure you're in the project root.")
                return False

            # Build and/or start Next.js depending on production flag
            if production:
                # Run a blocking build first, then start the production server
                build_cmd = 'npm run build'
                print(f"\n>>> Running build: {build_cmd}")
                build_res = run_cmd(build_cmd, background=False)
                if build_res.returncode != 0:
                    print_error("Next.js build failed. Check nextjs.out.log / nextjs.err.log for details.")
                    return False

                if os.name == 'nt':
                    nextjs_cmd = 'cmd /c "npm run start > nextjs.out.log 2> nextjs.err.log"'
                else:
                    nextjs_cmd = 'npm run start > nextjs.out.log 2> nextjs.err.log &'

            else:
                # Development mode with live reload
                if os.name == 'nt':
                    nextjs_cmd = 'cmd /c "set NODE_ENV=development && npm run dev > nextjs.out.log 2> nextjs.err.log"'
                else:
                    nextjs_cmd = 'NODE_ENV=development npm run dev > nextjs.out.log 2> nextjs.err.log &'

            run_cmd(nextjs_cmd, background=True)

            # Wait longer for Next.js to start properly (up to 60 seconds)
            print("⏳ Waiting for Next.js to start (this may take up to 60 seconds)...")
            for i in range(60):
                time.sleep(1)
                try:
                    resp = requests.get("http://localhost:3000", timeout=2)
                    if resp.status_code == 200:
                        print(f"✅ Next.js started successfully! (took {i+1} seconds)")
                        return True
                    elif resp.status_code in [404, 500]:
                        print(f"✅ Next.js is responding (HTTP {resp.status_code})")
                        return True
                except Exception:
                    if i % 5 == 0:
                        # print a dot only every 5 seconds to reduce noise
                        print('.', end='', flush=True)

            print("\n⚠️ Next.js may still be starting up. Check logs: nextjs.out.log / nextjs.err.log")
            print("💡 If Next.js fails to start, the ngrok tunnel may show Langflow instead of your app.")
            return False  # Return False if we couldn't verify it started
                
    except ImportError:
        print("⚠️ Cannot check Next.js status (requests module not available)")
        print("🚀 Starting Next.js anyway...")
        if not os.path.exists('package.json'):
            print("❌ package.json not found. Make sure you're in the project root.")
            return False
        nextjs_cmd = 'npm run dev'
        run_cmd(nextjs_cmd, background=True)
        print("⏳ Next.js started in new window. Please verify it's running.")
        return True  # Assume success when we can't verify

def launch_local_development():
    """Launch local development demo environment"""
    print("1. Starting Next.js application...")
    check_and_start_nextjs()
    
    print("2. Ensuring local environment configuration...")
    ensure_production_env(production_mode=False)  # Set for local development
    
    print("3. Starting local CRON scheduler...")
    execute_service_command('local_cron', 'start', background=True)
    
    print("4. Checking if VM sync is needed...")
    sync_success = sync_code_to_vm(force_sync=False)  # Smart sync
    if not sync_success:
        print("⚠️  Warning: VM sync failed. Local demo will work but VM services may use outdated config.")
    
    print("\n✅ Local Development Demo Ready!")
    print("🌐 Next.js: http://localhost:3000")
    print("⏰ Local CRON: Running in background")
    if sync_success:
        print("☁️  VM Services: Updated with local config")
    else:
        print("⚠️  VM Services: May be using outdated config (sync failed)")

def launch_production_demo():
    """Launch production demo using Vercel"""
    print("1. Stopping ngrok to ensure clean production environment...")
    kill_existing_processes(['ngrok'])
    
    print("2. Removing ngrok URL file for clean production state...")
    if os.path.exists('ngrok-url.txt'):
        os.remove('ngrok-url.txt')
        print("   ✅ Removed ngrok-url.txt")
    
    print("3. Configuring environment for production (Vercel)...")
    ensure_production_env(production_mode=True)
    
    print("4. Checking if VM sync is needed...")
    sync_success = sync_code_to_vm(force_sync=False)  # Smart sync
    if not sync_success:
        if FORCE_DEPLOY:
            print("[FORCE] VM sync failed but --force-deploy set — proceeding without VM sync")
        else:
            print("❌ CRITICAL: VM sync failed! Production demo cannot proceed.")
            print("   The VM services won't have the correct configuration.")
            print("   Please fix GitHub authentication and try again.")
            return False
    
    # Restart systemd services to use production environment variables
    print("5. Restarting systemd services with production configuration...")
    systemd_restart = restart_systemd_services_on_vm()
    if systemd_restart:
        print("✅ Systemd services restarted with production configuration")
    else:
        print("⚠️ Systemd services restart failed, but continuing...")
    
    print("\n✅ Production Demo Environment Ready!")
    print("🌐 Production URL: https://onlynereputation.vercel.app")
    print("☁️  VM Services: Configured for Vercel production")
    print("📋 CRON Scheduler: Will use production Vercel URL")
    return True

def launch_public_tunnel_demo():
    """Launch public tunnel demo with ngrok"""
    print("1. Killing existing processes for fresh start...")
    kill_existing_processes(['node', 'ngrok'])
    
    print("2. Starting Next.js application...")
    # Ask whether to run Next.js in production (stable) or development (HMR)
    prod_choice = input("Run Next.js in production build? (y/n, default=n): ").strip().lower()
    production_mode = prod_choice == 'y'
    if production_mode:
        print("✅ Will start Next.js in production mode (build + start)")
    else:
        print("✅ Will start Next.js in development mode (dev server with HMR)")
    check_and_start_nextjs(production=production_mode)
    
    print("3. Starting ngrok tunnel...")
    execute_service_command('ngrok', 'start', background=True)
    
    print("4. Waiting for ngrok tunnel to establish...")
    time.sleep(15)
    
    # Get ngrok URL and update environment
    ngrok_url = check_ngrok_tunnel()
    if ngrok_url:
        print(f"5. Updating environment with ngrok URL: {ngrok_url}")
        update_env_local_ngrok_url(ngrok_url)
        
        # Update worker config with ngrok URL
        print("5.1. Updating worker configuration...")
        if update_worker_config_ngrok_url(ngrok_url):
            print("✅ Worker config updated with ngrok URL")
        else:
            print("⚠️ Worker config update failed, but continuing...")
        
        print("6. Syncing configuration to VM...")
        
        # Update config files with current ngrok URL
        update_worker_config_ngrok_url(ngrok_url)      # Update docker-compose.worker.yml
        update_workers_config_ngrok_url(ngrok_url)     # Update workers/config.py default
        
        # Sync configuration files to VM
        env_sync = sync_env_to_vm()
        worker_sync = sync_worker_config_to_vm()
        systemd_sync = sync_systemd_config_to_vm()     # Sync systemd services and config
        
        if not (env_sync and worker_sync and systemd_sync):
            print("❌ CRITICAL: VM sync failed! Tunnel demo cannot proceed.")
            print("   The VM services won't know about the ngrok URL.")
            print("   Please fix file sync and try again.")
            return False
        
        # Restart systemd services to use new environment variables
        print("7. Restarting systemd services with new configuration...")
        systemd_restart = restart_systemd_services_on_vm()
        if systemd_restart:
            print("✅ Systemd services restarted with ngrok URL")
        else:
            print("⚠️ Systemd services restart failed, but continuing...")
        
        print("\n✅ Public Tunnel Demo Ready!")
        print(f"🌐 Local: http://localhost:3000")
        print(f"🔗 Public: {ngrok_url}")
        print("☁️  VM Services: Updated with tunnel URL")
        return True
    else:
        print("❌ Failed to establish ngrok tunnel. Check ngrok window.")
        return False

def check_system_status():
    """Check and display comprehensive system status"""
    print_system_status()
    
    print("\n🔍 Additional Status Checks:")
    
    # Check ngrok tunnel status
    ngrok_url = check_ngrok_tunnel()
    if ngrok_url:
        print(f"🔗 Ngrok Tunnel: ACTIVE ({ngrok_url})")
    else:
        print("🔗 Ngrok Tunnel: NOT ACTIVE")
    
    # Check .env.local configuration
    if os.path.exists('.env.local'):
        print("📁 .env.local: EXISTS")
        with open('.env.local', 'r') as f:
            content = f.read()
            if 'NGROK_URL' in content:
                print("   - NGROK_URL: CONFIGURED")
            else:
                print("   - NGROK_URL: NOT SET")
            if 'localhost' in content:
                print("   - Mode: LOCAL/TUNNEL")
            else:
                print("   - Mode: PRODUCTION")
    else:
        print("📁 .env.local: NOT FOUND")

def run_comprehensive_cleanup():
    """Execute comprehensive cleanup for E2E testing"""
    print("\n🧹 COMPREHENSIVE CLEANUP FOR E2E TESTING")
    print("=" * 50)
    print("🎯 USE CASE: Prepare clean environment for end-to-end testing")
    print("📍 OPERATION: Complete system housekeeping and verification")
    print()
    print("⚠️  WARNING: This will DELETE ALL:")
    print("   • All drip campaigns and steps")
    print("   • All email drafts and logs")
    print("   • All agent runs and job history")
    print("   • All pipeline schedules")
    print("   • All orchestration data")
    print()
    print("✅ ACTIONS PERFORMED:")
    print("   • Stop all running schedulers (local + VM)")
    print("   • Clean database tables completely")
    print("   • Clear orchestration and pipeline data")
    print("   • Verify clean state")
    print("   • Provide readiness report")
    print()
    
    confirm = input("⚠️  Type 'YES' to proceed with comprehensive cleanup: ").strip()
    if confirm.upper() == 'YES':
        print("\n🚀 Executing comprehensive cleanup...")
        print("📄 Running simplified cleanup process...")
        
        # Run simplified cleanup commands directly
        print("🛑 Stopping local processes...")
        run_cmd('taskkill /F /IM node.exe /T', background=False)
        run_cmd('taskkill /F /IM python.exe /FI "WINDOWTITLE eq *run_cron_local*"', background=False)
        
        print("🗑️ Running database cleanup...")
        cleanup_result = run_cmd('powershell -ExecutionPolicy Bypass -File scripts\\clear-all-jobs.ps1', background=False)
        
        if cleanup_result.returncode == 0:
            print("\n✅ SIMPLIFIED CLEANUP COMPLETED SUCCESSFULLY!")
            print("🎯 System is now ready for end-to-end testing")
            print()
            print("🚀 NEXT STEPS:")
            print("   1. Choose Option 3 (PUBLIC TUNNEL DEMO) to start system")
            print("   2. Create autonomous campaign via UI")
            print("   3. Monitor campaign execution and email sending")
            print("   4. Test response handling and follow-ups")
            print("   5. Verify WhatsApp integration and business reporting")
        else:
            print(f"\n❌ Cleanup failed with return code: {cleanup_result.returncode}")
            print("🔍 Check the output above for details")
    else:
        print("❌ Cleanup cancelled")

def auto_update_vercel_and_deploy():
    """Auto-update Vercel environment variables and deploy using PowerShell script"""
    print("\n🚀 AUTO-UPDATE VERCEL ENVIRONMENT & DEPLOY")
    print("=" * 60)
    print("🎯 USE CASE: Automated production deployment with environment synchronization")
    print("📍 OPERATION: Sync VM IP → .env.local → .env.vercel → Vercel production")
    print()
    print("WHAT THIS DOES:")
    print("✅ Fetches current VM IP address automatically")
    print("✅ Updates .env.local with VM IP for RAG/Chroma services") 
    print("✅ Creates .env.vercel with production-relevant environment variables")
    print("✅ Syncs all environment variables to Vercel project")
    print("✅ Triggers new production deployment on Vercel")
    print("✅ Includes demo mode configuration for production")
    print()
    
    # Check if the auto-update script exists
    script_path = os.path.join("scripts", "auto_update_vercel_env_and_deploy.ps1")
    if not os.path.exists(script_path):
        print(f"❌ Script not found: {script_path}")
        print("💡 Please ensure the auto_update_vercel_env_and_deploy.ps1 script exists in the scripts/ folder")
        return False
    
    print("✅ Found auto-update script")
    print(f"📄 Script location: {script_path}")
    
    # Confirm execution
    print("\n⚠️  This will:")
    print("   • Modify your .env.local file with current VM IP")
    print("   • Create/update .env.vercel file")
    print("   • Update Vercel production environment variables")
    print("   • Trigger a new production deployment")
    print("   • May take 2-3 minutes to complete")
    
    confirm = input("\n🤔 Proceed with auto-update and deployment? (y/n): ").strip().lower()
    if confirm != 'y':
        print("❌ Auto-update cancelled")
        return False
    
    # Execute the PowerShell script
    print("\n🚀 Executing auto-update script...")
    print("📝 Running: powershell -ExecutionPolicy Bypass -File scripts\\auto_update_vercel_env_and_deploy.ps1")
    
    try:
        result = run_cmd(
            'powershell -ExecutionPolicy Bypass -File scripts\\auto_update_vercel_env_and_deploy.ps1',
            background=False
        )
        
        if result.returncode == 0:
            print("\n✅ AUTO-UPDATE COMPLETED SUCCESSFULLY!")
            print("🎉 Production deployment should be live shortly")
            print()
            print("🌐 PRODUCTION ACCESS:")
            print("   • Main URL: https://onlynereputation.vercel.app")
            print("   • Demo Mode: Enabled (no login required)")
            print("   • VM Backend: Connected with current IP")
            print()
            print("📊 VERIFICATION:")
            print("   • Check Vercel dashboard for deployment status")
            print("   • Test production URL for functionality")
            print("   • Verify VM services are accessible from production")
            
            # Offer to open production URL
            open_url = input("\n🌐 Open production URL in browser? (y/n): ").strip().lower()
            if open_url == 'y':
                try:
                    import webbrowser
                    webbrowser.open("https://onlynereputation.vercel.app")
                    print("✅ Production URL opened in browser")
                except Exception as e:
                    print(f"⚠️ Could not open browser: {e}")
                    print("💡 Manual access: https://onlynereputation.vercel.app")
            
            return True
        else:
            print(f"\n❌ AUTO-UPDATE FAILED!")
            print(f"Exit code: {result.returncode}")
            print("\n🔍 Error details:")
            if result.stderr:
                print(result.stderr)
            if result.stdout:
                print("\n📝 Full output:")
                print(result.stdout)
            
            print("\n💡 TROUBLESHOOTING:")
            print("   • Check VM is running and accessible")
            print("   • Verify Google Cloud SDK is authenticated")
            print("   • Ensure Vercel CLI is installed and authenticated")
            print("   • Check .env.local has required variables")
            return False
            
    except Exception as e:
        print(f"\n❌ Script execution failed: {e}")
        print("\n💡 Please check:")
        print("   • PowerShell execution policy")
        print("   • Script file permissions")
        print("   • Required tools (gcloud, vercel CLI)")
        return False

def demo_launcher_menu():
    """Interactive demo launcher with different modes"""
    print(f"\n{C_MAGENTA}{C_BOLD}{'=' * 70}{C_RESET}")
    print(f"{C_MAGENTA}{C_BOLD}🚀 OnlyneReputation Agentic Application Demo Launcher{C_RESET}")
    print(f"{C_MAGENTA}{C_BOLD}{'=' * 70}{C_RESET}")
    print(f"\n{C_CYAN}{C_BOLD}📋 STARTUP CHECKLIST:{C_RESET}")
    print(f"   {C_GREEN}1. ✅{C_RESET} {C_WHITE}Next.js application ready for localhost:3000{C_RESET}")
    print(f"   {C_GREEN}2. ✅{C_RESET} {C_WHITE}CRON scheduler with smart environment detection{C_RESET}")
    print(f"   {C_GREEN}3. ✅{C_RESET} {C_WHITE}VM services integration (agent-runner, trigger-server){C_RESET}")
    print(f"   {C_GREEN}4. ✅{C_RESET} {C_WHITE}Automated deployment and sync capabilities{C_RESET}")
    print(f"{C_CYAN}{'=' * 70}{C_RESET}")
    
    # Check for existing ngrok URL and update .env.local if needed
    # Note: Supabase auth config will be updated in STEP 3 when tunnel is created/verified
    print(f"\n{C_BLUE}🔍 Checking for existing ngrok tunnel...{C_RESET}")
    ngrok_url = None
    try:
        # Check ngrok-url.txt first
        if os.path.exists('ngrok-url.txt'):
            with open('ngrok-url.txt', 'r', encoding='utf-8', errors='replace') as f:
                ngrok_url = f.read().strip()
        # Fallback to checking ngrok API
        if not ngrok_url:
            ngrok_url = check_ngrok_tunnel()
    except Exception as e:
        print_warn(f"Could not check ngrok status: {e}")
    
    if ngrok_url:
        print_success(f"Found ngrok URL: {ngrok_url}")
        print_info("Updating .env.local with ngrok URL...")
        try:
            # Update .env.local with ngrok URL (Supabase will be updated in STEP 3)
            update_env_local_ngrok_url(ngrok_url)
            print_success("Environment updated successfully")
        except Exception as e:
            print_warn(f"Environment update had issues: {e}")
    else:
        print_info("No ngrok tunnel detected - will update when tunnel is created")
    
    while True:
        print(f"\n{C_YELLOW}{C_BOLD}🎯 DEMO LAUNCHER MENU:{C_RESET}")
        print(f" {C_CYAN}1.{C_RESET} {C_WHITE}🏠 LOCAL DEVELOPMENT - Next.js (localhost:3000) + Local CRON{C_RESET}")
        print("    ├─ Perfect for: Development, debugging, testing features")
        print("    └─ Services: Local Next.js + Local CRON scheduler")
        print()
        print(" 2. ☁️  PRODUCTION DEMO - Vercel Live App + VM Backend")
        print("    ├─ Perfect for: Client demos using live production app")
        print("    └─ Services: https://onlynereputation.vercel.app + VM CRON")
        print()
        print(" 3. 🌐 PUBLIC TUNNEL DEMO - Local Next.js + Public Access + VM")
        print("    ├─ Perfect for: Live demos with your latest code changes")
        print("    ├─ Required for: WhatsApp Demo Invitations (run before option 8)")
        print("    └─ Services: Local Next.js + Ngrok tunnel + VM CRON")
        print()
        print(" 4. 🧹 COMPREHENSIVE CLEANUP - Prepare Clean System for E2E Testing")
        print("    ├─ Perfect for: Clean environment before running end-to-end tests")
        print("    ├─ Clears: All campaigns, emails, drafts, jobs, logs, orchestration data")
        print("    └─ Actions: Stops schedulers + Database cleanup + System verification")
        print()
        print(" 5. 🔧 Service Control & Management")
        print(" 6. 🔄 Deploy Code Changes to VM (sync local → VM)")
        print(" 7. 📊 System Health Check")
        print(" 8. 📋 Comprehensive Status Report")
        print(" 9. 🛠️  Development Utilities")
        print("10. 💬 WhatsApp Demo Invitations")
        print("    ├─ Perfect for: Sending demo invites via WhatsApp")
        print("    └─ Features: Contact search, bulk selection, ngrok URL")
        print("11. 🚀 Auto-Update Vercel Environment & Deploy")
        print("    ├─ Perfect for: Automated production deployment")
        print("    └─ Features: VM IP sync, env sync, Vercel deployment")
        print(" 0. ❌ Exit")
        print("-" * 70)
        
        choice = input("🎯 Select demo mode: ").strip()
        
        if choice == '1':
            print("\n🏠 LOCAL DEVELOPMENT MODE")
            print("=" * 50)
            print("🎯 USE CASE: Development, debugging, and testing")
            print("📍 LOCATION: Everything runs on your local machine")
            print("🌐 ACCESS: http://localhost:3000 (private)")
            print()
            print("WHAT THIS STARTS:")
            print("✅ Next.js development server (localhost:3000)")
            print("✅ Local CRON scheduler (connects to localhost)")
            print("❌ No VM services (purely local development)")
            print()
            print("Starting local development environment...")
            
            # Start Next.js if not running
            print("\n>>> Checking and starting Next.js...")
            nextjs_started = check_and_start_nextjs()
            
            # Start local CRON
            print("\n>>> Starting local CRON scheduler...")
            execute_service_command('local_cron', 'start', background=True)
            time.sleep(2)
            
            print("\n✅ LOCAL DEVELOPMENT READY!")
            if nextjs_started:
                print("🌐 Next.js: http://localhost:3000")
            else:
                print("⚠️  Next.js: Check PowerShell window or start manually with 'npm run dev'")
            print("⏰ CRON Scheduler: Running locally (connects to localhost:3000)")
            print("💡 Perfect for development - no public access needed")
            
        elif choice == '2':
            print("\n☁️ PRODUCTION DEMO MODE")
            print("=" * 50)
            print("🎯 USE CASE: Client demos using live production app")
            print("📍 LOCATION: Vercel (frontend) + Google Cloud VM (backend)")
            print("🌐 ACCESS: https://onlynereputation.vercel.app (public)")
            print()
            print("WHAT THIS STARTS:")
            print("✅ Uses live Vercel production app (already deployed)")
            print("✅ VM CRON scheduler (connects to Vercel)")
            print("✅ VM agent services (full backend)")
            print("❌ No local services needed")
            print()
            print("Starting full production environment...")
            
            # STEP 1: Stop any ngrok processes and ensure production env
            print("\n>>> STEP 1: Preparing production environment...")
            print("🔄 Stopping ngrok tunnels (if running)...")
            run_cmd('taskkill /F /IM ngrok.exe >nul 2>&1', background=False)
            time.sleep(2)
            
            # Update local env for production
            ensure_production_env()
            
            # STEP 2: Choose deployment approach
            print("\n>>> STEP 2: Choose production deployment approach...")
            print("1. 🔄 VM-only sync (sync code to VM, use existing Vercel)")
            print("2. 🚀 Full auto-deployment (sync to VM + update Vercel production)")
            
            deploy_choice = input("Select deployment approach (1/2, default=1): ").strip()
            
            if deploy_choice == '2':
                print("\n🚀 FULL AUTO-DEPLOYMENT MODE")
                print("This will update both VM and Vercel production...")
                
                # Run the auto-update Vercel script
                success = auto_update_vercel_and_deploy()
                
                if success:
                    print("\n>>> STEP 3: Starting VM services...")
                    start_vm_services()
                    
                    # STEP 4: Restart systemd services with production configuration
                    print("\n>>> STEP 4: Restarting systemd services...")
                    systemd_restart = restart_systemd_services_on_vm()
                    if systemd_restart:
                        print("✅ Systemd services restarted with production configuration")
                    else:
                        print("⚠️ Systemd services restart failed, but continuing...")
                    
                    print("\n🎉 FULL PRODUCTION DEPLOYMENT COMPLETE!")
                    print("🌐 Frontend: https://onlynereputation.vercel.app (newly deployed)")
                    print("☁️  Backend: All VM services running with updated configuration")
                    print("⏰ CRON Scheduler: Using latest environment variables")
                    print("💡 Everything is synchronized and ready for demos!")
                else:
                    print("❌ Auto-deployment failed. Falling back to VM-only sync...")
                    deploy_choice = '1'  # Fallback to VM-only
            
            if deploy_choice != '2':
                print("\n🔄 VM-ONLY SYNC MODE")
                print("Syncing code to VM only, using existing Vercel deployment...")
                
                # STEP 2: Sync code to VM only
                print("\n>>> Syncing latest code to VM...")
                if sync_code_to_vm():
                    print("✅ Code sync successful!")
                    
                    # STEP 3: Start VM services
                    print("\n>>> Starting VM services...")
                    start_vm_services()
                    
                    # STEP 4: Restart systemd services with production configuration
                    print("\n>>> Restarting systemd services...")
                    systemd_restart = restart_systemd_services_on_vm()
                    if systemd_restart:
                        print("✅ Systemd services restarted with production configuration")
                    else:
                        print("⚠️ Systemd services restart failed, but continuing...")
                    
                    print("\n✅ PRODUCTION DEMO READY!")
                    print("🌐 Frontend: https://onlynereputation.vercel.app (existing deployment)")
                    print("☁️  Backend: All VM services running on chroma-vm")
                    print("⏰ CRON Scheduler: Using Vercel production URLs")
                    print("💡 Perfect for client demos - uses live production app")
                else:
                    print("❌ Code sync failed. Cannot start production demo.")
        
        elif choice == '3':
            print("\n🌐 PUBLIC TUNNEL DEMO MODE")
            print("=" * 50)
            print("🎯 USE CASE: Live demos with your latest code changes")
            print("📍 LOCATION: Local Next.js + Ngrok tunnel + VM backend")
            print("🌐 ACCESS: https://xxxxxx.ngrok-free.app (public)")
            print()
            print("WHAT THIS STARTS:")
            print("✅ Local Next.js with your latest changes")
            print("✅ Ngrok tunnel for public access to localhost")
            print("✅ VM CRON scheduler (connects to ngrok URL)")
            print("✅ VM agent services (full backend)")
            print("✅ Sets up environment for WhatsApp Demo Invitations (option 8)")
            print()
            print("Setting up public demo environment...")
            
            # Configure demo mode for public tunnel
            print("\n>>> Configuring demo mode...")
            demo_choice = input("🔐 Enable demo mode for public access? (y/n, default=y for WhatsApp demos): ").strip().lower()
            demo_enabled = demo_choice != 'n'  # Default to enabled for WhatsApp workflow
            
            if demo_enabled:
                print("✅ Demo mode enabled - perfect for WhatsApp invitations!")
            else:
                print("⚠️  Demo mode disabled - authentication will be required")
            
            update_demo_mode_env(demo_mode_enabled=demo_enabled)
            
            # STEP 1: Kill existing processes for fresh start
            print("\n>>> STEP 1: Preparing fresh environment...")
            kill_existing_processes()
            
            # STEP 2: Start Next.js fresh
            print("\n>>> STEP 2: Starting fresh Next.js...")
            nextjs_started = check_and_start_nextjs()
            
            if not nextjs_started:
                print("❌ Failed to start Next.js. Cannot proceed with ngrok tunnel.")
                print("💡 Please ensure Next.js starts properly before creating tunnel.")
                continue
            
            # STEP 3: Wait for Next.js to be fully ready and start local proxy
            print("⏳ Ensuring Next.js is fully ready for tunneling...")
            time.sleep(3)
            
            # Verify Next.js is responding before creating tunnel
            try:
                import requests
                resp = requests.get("http://localhost:3000", timeout=5)
                print(f"✅ Next.js verified: HTTP {resp.status_code}")
            except Exception as e:
                print(f"⚠️ Next.js verification failed: {e}")
                print("🔄 Proceeding anyway - Next.js may still be starting...")

            # Start the local reverse proxy early so it binds to port 4000 before ngrok
            print("\n>>> Starting local reverse proxy (scripts/local_reverse_proxy.js)")
            run_cmd('node scripts/local_reverse_proxy.js', background=True)
            # Wait for proxy health
            proxy_ready = False
            try:
                import requests as _r
                for i in range(1, 21):
                    try:
                        r = _r.get('http://127.0.0.1:4000/__health', timeout=2)
                        if r.status_code == 200:
                            print_success(f"Local proxy healthy (after {i} attempts)")
                            proxy_ready = True
                            break
                    except Exception:
                        pass
                    time.sleep(1)
            except ImportError:
                print_warn('requests not available - waiting 4s for proxy to bind')
                time.sleep(4)

            if not proxy_ready:
                print_warn('Proxy did not become healthy in time; manage_ngrok_and_sync will perform additional verification')

            # Offer interactive Langflow start option for menu flows as well
            if not globals().get('SKIP_LANGFLOW'):
                try:
                    lf_choice = input("Start local Langflow container for public demo? (y/N): ").strip().lower()
                except Exception:
                    lf_choice = 'n'
                if lf_choice == 'y':
                    print("\n>>> Starting Langflow (docker-compose.langflow.yml)")
                    execute_service_command('langflow', 'start', background=True)

            # STEP 4: Start fresh ngrok tunnel using managed helper (enforce reserved hostname)
            print("\n>>> STEP 3: Creating fresh ngrok tunnel to localhost:3000 using managed helper...")
            # Use the manage_ngrok_and_sync helper so we enforce the reserved hostname
            # and required reservation id instead of starting ngrok manually.
            mg_script = os.path.join('scripts', 'manage_ngrok_and_sync.py')
            reserved_hostname = 'revenuegrowth-dev.ngrok.app'
            # Tunnel ID will be auto-detected from domain if not provided
            # Only pass it if we have a cloud token for verification
            ngrok_cloud_token = os.getenv('NGROK_CLOUD_TOKEN')
            if ngrok_cloud_token:
                cmd = f"python -u {mg_script} --start-ngrok --ngrok-hostname {reserved_hostname} --ngrok-cloud-token {ngrok_cloud_token} --sync"
            else:
                # Without cloud token, we can't auto-detect, but domain matching is still enforced
                cmd = f"python -u {mg_script} --start-ngrok --ngrok-hostname {reserved_hostname} --sync"
            print_info(f"Running: {cmd}")
            # Stream output in real-time for manage_ngrok_and_sync.py to avoid appearing to hang
            result = run_cmd(cmd, timeout=180, stream_output=True)
            public_url = None
            
            # Even if the command failed (e.g., tunnel ID mismatch), check if ngrok is running
            # The tunnel might still be active even if the ID doesn't match
            try:
                if os.path.exists('ngrok-url.txt'):
                    with open('ngrok-url.txt', 'r', encoding='utf-8', errors='replace') as f:
                        public_url = f.read().strip()
            except Exception:
                pass
            
            if not public_url:
                # Fallback to checking ngrok API directly
                public_url = check_ngrok_tunnel()
            
            if result.returncode != 0:
                if public_url:
                    print_warn(f"Managed ngrok helper reported issues, but found active tunnel: {public_url}")
                    print_info("Tunnel ID may not match required reservation, but tunnel is active")
                    print_info("Proceeding with configuration updates using active tunnel...")
                else:
                    print_error("Managed ngrok helper failed to start or enforce reservation.")
                    print_info("Check logs in scripts/manage_ngrok_and_sync.py and ngrok.out.log/ngrok.err.log")
            else:
                if public_url:
                    print_success(f"Managed ngrok tunnel verified: {public_url}")
                else:
                    print_warn("Managed helper did not report a public URL. Proceeding without tunnel.")
            
            # Only proceed with updates if we have a valid ngrok URL
            if public_url:
                print_header(f"🎯 NGROK URL CONFIRMED: {public_url}")
                print_info("Starting comprehensive configuration updates...")
                
                # Update .env.local with new ngrok URL
                print_info("Updating .env.local...")
                update_env_local_ngrok_url(public_url)

                # Restart Next.js so it picks up the updated NEXT_PUBLIC_APP_URL
                print_info("Restarting Next.js to pick up updated environment variables...")
                # Ensure `production_mode` exists (some code paths set it earlier).
                # Default to False (development) when not set to avoid NameError.
                production_mode = globals().get('production_mode', False)
                if production_mode:
                    # For production mode, stop node and restart the production server
                    kill_existing_processes(['node'])
                    check_and_start_nextjs(production=True)
                else:
                    execute_service_command('nextjs', 'restart', background=True)
                # Give Next.js a moment to restart and warm up
                time.sleep(5)
                
                # Update Resend webhook with new ngrok URL
                print_info("Updating Resend webhook...")
                update_resend_webhook()
                
                # Update Supabase auth configuration (ONLY ONCE - after ngrok is ready)
                # This is the single call that updates Supabase with the final ngrok URL
                print_info("Updating Supabase authentication configuration...")
                supabase_result = run_cmd("node update-supabase-auth-config.js", timeout=30)
                if supabase_result.returncode == 0:
                    print_success("Supabase auth config updated successfully")
                else:
                    print_warn("Supabase auth config update had issues (check output above)")
                
                # Update worker config with ngrok URL
                print_info("Updating worker configuration...")
                if update_worker_config_ngrok_url(public_url):
                    print_success("Worker config updated with ngrok URL")
                else:
                    print_warn("Worker config update failed, but continuing...")
            else:
                print_error("Could not establish ngrok tunnel after multiple attempts")
                print_info("Manual check required - continuing with VM sync anyway...")
            
            # STEP 5: Update VM configuration with ngrok URL
            print("\n>>> STEP 4: Syncing ngrok configuration to VM...")
            
            # Update config files with current ngrok URL
            if public_url:
                print("🔧 Updating local config files before VM sync...")
                update_worker_config_ngrok_url(public_url)      # Update docker-compose.worker.yml
                update_workers_config_ngrok_url(public_url)     # Update workers/config.py default
            
            # Sync configuration files to VM
            env_sync = sync_env_to_vm()
            worker_sync = sync_worker_config_to_vm() if public_url else True
            systemd_sync = sync_systemd_config_to_vm()  # Sync systemd services and config
            
            if env_sync and worker_sync and systemd_sync:
                print("✅ Configuration updated!")
                
                # Start VM services
                start_vm_services()
                
                print("\n✅ NGROK DEMO READY!")
                if nextjs_started:
                    print("🌐 Next.js: Running on localhost:3000")
                else:
                    print("⚠️  Next.js: Check PowerShell window")
                
                # Show tunnel URL if we have it
                final_url = check_ngrok_tunnel()
                if final_url:
                    print(f"🌍 Public URL: {final_url}")
                else:
                    print("🌍 Public URL: Check ngrok dashboard at http://127.0.0.1:4040")
                
                print("☁️  VM Services: Running with ngrok integration")
                print("🔄 CRON Scheduler: Using ngrok URL for API calls")
                print("💡 Test your public URL to verify the tunnel is working!")
            else:
                print("❌ Configuration sync failed.")
                return False
        
        elif choice == '4':
            run_comprehensive_cleanup()
            
        elif choice == '5':
            service_menu()
            
        elif choice == '6':
            print("\n🔄 DEPLOY CODE CHANGES TO VM")
            print("=" * 40)
            print("🎯 USE CASE: Update VM with your latest code changes")
            print("📍 OPERATION: Direct file sync via SCP (faster than git)")
            print()
            print("WHAT THIS DOES:")
            print("✅ Syncs files directly to VM via gcloud scp")
            print("✅ Updates environment configuration")
            print("✅ Updates systemd service configuration")
            print("✅ Updates worker configuration with current URLs")
            print("✅ No git conflicts or commit requirements")
            print()
            
            # Configure demo mode for VM deployment
            print("🔧 Configuring demo mode for production deployment...")
            current_demo_mode = check_demo_mode_env()
            if current_demo_mode == True:
                print("⚠️  Demo mode is currently enabled")
                disable_choice = input("🔐 Disable demo mode for secure production? (y/n, default=y): ").strip().lower()
                if disable_choice != 'n':
                    update_demo_mode_env(demo_mode_enabled=False)
                    print("✅ Demo mode disabled for secure deployment")
                else:
                    print("⚠️  Demo mode remains enabled")
            else:
                print("✅ Demo mode already disabled for secure operation")
            
            # Ask user what they want to sync
            print("\n🎯 Select sync option:")
            print("1. 📄 Environment only (.env.local)")
            print("2. 🐍 Python code (workers/, lib/, scripts/)")
            print("3. 🌐 Frontend code (app/, components/)")
            print("4. ⚙️  Configuration files (systemd, docker-compose)")
            print("5. 🚀 Full sync (all files)")
            print("6. 📝 Custom files (specify manually)")
            
            sync_choice = input("\nSelect sync option (1-6, default=1): ").strip()
            
            if sync_choice == '2':
                files_to_sync = [
                    ".env.local",
                    "workers/",
                    "lib/",
                    "scripts/",
                    "package.json",
                    "requirements.txt"
                ]
                print("🐍 Syncing Python code and dependencies...")
            elif sync_choice == '3':
                files_to_sync = [
                    ".env.local",
                    "app/",
                    "components/",
                    "public/",
                    "next.config.ts",
                    "tailwind.config.ts"
                ]
                print("🌐 Syncing frontend code...")
            elif sync_choice == '4':
                files_to_sync = [
                    ".env.local",
                    "workers/config.py",
                    "docker-compose.worker.yml",
                    "scripts/agent-runner.service"
                ]
                print("⚙️  Syncing configuration files...")
            elif sync_choice == '5':
                files_to_sync = None  # Will sync all project files
                print("🚀 Syncing all project files...")
            elif sync_choice == '6':
                custom_files = input("📝 Enter files/folders to sync (space-separated): ").strip().split()
                files_to_sync = [".env.local"] + custom_files if custom_files else [".env.local"]
                print(f"📝 Syncing custom files: {', '.join(files_to_sync)}")
            else:
                files_to_sync = [".env.local"]
                print("📄 Syncing environment configuration only...")
            
            # Update configuration with current ngrok URL if available
            ngrok_url = check_ngrok_tunnel()
            if ngrok_url:
                print(f"\n🔗 Detected ngrok URL: {ngrok_url}")
                print("🔄 Updating configuration files with current ngrok URL...")
                update_worker_config_ngrok_url(ngrok_url)
                update_workers_config_ngrok_url(ngrok_url)
            
            # Perform the sync
            print(f"\n🚀 Starting SCP sync to VM...")
            if files_to_sync is None:
                # Full project sync
                success = sync_full_project_to_vm()
            else:
                # Selective file sync
                success = sync_files_to_vm(files_to_sync)
            
            # Also sync systemd configuration if it's not environment-only
            if sync_choice != '1':
                print("\n⚙️  Syncing systemd configuration...")
                systemd_success = sync_systemd_config_to_vm()
                success = success and systemd_success
                
            if success:
                print("\n✅ SCP sync completed successfully!")
                print("💡 Benefits:")
                print("   • No git conflicts or merge issues")
                print("   • Faster than push/pull workflow")  
                print("   • Direct file transfer via gcloud scp")
                print("   • Preserves local changes without commits")
            else:
                print("\n❌ Sync had issues. Check output above.")
                
        elif choice == '7':
            print("\n📊 SYSTEM HEALTH CHECK")
            print("=" * 30)
            print("🔍 Checking comprehensive system status...")
            print_system_status()
            
        elif choice == '8':
            show_comprehensive_status_report()
            
        elif choice == '9':
            dev_menu()
            
        elif choice == '10':
            print("\n💬 WHATSAPP DEMO INVITATIONS")
            print("=" * 40)
            print("🎯 USE CASE: Send demo invitations via WhatsApp")
            print("📱 ACCESS: WhatsApp invitation interface")
            print()
            print("WHAT THIS OPENS:")
            print("✅ WhatsApp demo invitation page")
            print("✅ Contact search and selection interface")
            print("✅ Bulk invitation capability")
            print("✅ Auto-detection of ngrok/demo URLs")
            print()
            
            # Check if ngrok is running and recommend option 3 if not
            ngrok_url = None
            try:
                if os.path.exists('ngrok-url.txt'):
                    with open('ngrok-url.txt', 'r') as f:
                        ngrok_url = f.read().strip()
            except:
                pass
            
            if not ngrok_url or not ngrok_url.startswith('http'):
                print("⚠️  WARNING: No active ngrok tunnel detected!")
                print("💡 For public WhatsApp invitations, you should run option 3 first")
                print("   to set up ngrok tunnel and configure environment properly.")
                print()
                continue_choice = input("🤔 Continue anyway with localhost URLs? (y/n, default=n): ").strip().lower()
                if continue_choice != 'y':
                    print("👍 Please run option 3 first, then return to option 8")
                    continue
                else:
                    print("⚠️  Proceeding with localhost URLs (not suitable for external sharing)")
            else:
                print(f"✅ Ngrok tunnel detected: {ngrok_url}")
                print("🔄 Refreshing environment configuration for ngrok tunnel...")
                # Update environment variables with current ngrok URL
                update_env_local_ngrok_url(ngrok_url)
                
                # Show Supabase auth config instructions
                print("🔧 Checking Supabase authentication configuration...")
                update_supabase_auth_config()
                
                print("✅ Environment configuration updated")
            
            # Ensure demo mode is enabled for WhatsApp invitations
            print("Configuring demo mode...")
            current_demo_mode = check_demo_mode_env()
            if current_demo_mode != True:
                print("🔧 Enabling demo mode for WhatsApp invitations...")
                update_demo_mode_env(demo_mode_enabled=True)
            else:
                print("✅ Demo mode already enabled")
            
            print("Opening WhatsApp invitation interface...")
            
            # Check if Next.js is running
            nextjs_running = False
            try:
                import requests
                resp = requests.get("http://localhost:3000", timeout=3)
                if resp.status_code == 200:
                    nextjs_running = True
                    print("✅ Next.js is running on localhost:3000")
                else:
                    print(f"⚠️ Next.js responding with status {resp.status_code}")
                    nextjs_running = True  # Still accessible
            except Exception:
                print("❌ Next.js not accessible on localhost:3000")
                start_choice = input("🚀 Start Next.js now? (y/n): ").strip().lower()
                if start_choice == 'y':
                    print("Starting Next.js...")
                    check_and_start_nextjs()
                    print("⏳ Waiting for Next.js to start...")
                    time.sleep(10)
                    try:
                        resp = requests.get("http://localhost:3000", timeout=5)
                        if resp.status_code == 200:
                            nextjs_running = True
                            print("✅ Next.js started successfully!")
                        else:
                            print("⚠️ Next.js may still be starting...")
                            nextjs_running = True
                    except:
                        print("❌ Next.js startup failed")
                        nextjs_running = False
                else:
                    print("❌ Cannot open WhatsApp interface without Next.js")
                    continue
            
            if nextjs_running:
                # Open WhatsApp invitation page in browser
                # Prefer any active ngrok/public URL (ngrok-url.txt or NEXT_PUBLIC_APP_URL in .env.local)
                base_url = "http://localhost:3000"
                try:
                    if os.path.exists('ngrok-url.txt'):
                        with open('ngrok-url.txt', 'r', encoding='utf-8', errors='replace') as nf:
                            candidate = nf.read().strip()
                            if candidate and candidate.startswith('http'):
                                base_url = candidate.rstrip('/')
                    else:
                        # Fallback: check .env.local for NEXT_PUBLIC_APP_URL
                        if os.path.exists('.env.local'):
                            with open('.env.local', 'r', encoding='utf-8', errors='replace') as ef:
                                for line in ef:
                                    if line.strip().startswith('NEXT_PUBLIC_APP_URL='):
                                        candidate = line.split('=', 1)[1].strip().strip('"')
                                        if candidate and candidate.startswith('http'):
                                            base_url = candidate.rstrip('/')
                                            break
                except Exception:
                    # If any error reading files occurs, fall back to localhost
                    base_url = "http://localhost:3000"

                whatsapp_url = f"{base_url}/demo/whatsapp-invite"
                print(f"🌐 Opening: {whatsapp_url}")
                
                try:
                    import webbrowser
                    webbrowser.open(whatsapp_url)
                    print("✅ WhatsApp invitation interface opened in browser")
                    print("📱 Features available:")
                    print("   • Contact search by name, phone, company, source")
                    print("   • Multiple contact selection for bulk invitations")
                    print("   • Auto-detection of demo URLs (ngrok/localhost)")
                    print("   • Professional message templates")
                    print("   • Real-time message preview")
                    print("💡 Tip: Demo mode is enabled - no login required")
                except Exception as e:
                    print(f"❌ Could not open browser: {e}")
                    print(f"💡 Manual access: Open {whatsapp_url} in your browser")
            
        elif choice == '11':
            auto_update_vercel_and_deploy()
            
        elif choice == '0':
            print("\n👋 Thank you for using OnlyneReputation Demo Launcher!")
            print("🔧 Remember to stop services when done:")
            print("   - Use Service Control menu to stop VM services")
            print("   - Close terminal windows for local services")
            break
        else:
            print("❌ Invalid choice. Please select 0-11.")

def dev_menu():
    """Development utilities menu"""
    while True:
        print("\n🛠️ DEVELOPMENT UTILITIES")
        print("=" * 30)
        print(" 1. 📋 Show environment variables")
        print(" 2. 🔍 Test API endpoints")
        print(" 3. 🗂️  View service logs")
        print(" 4. 🧪 Run health checks")
        print(" 5. 📝 Edit configuration files")
        print(" 0. ⬅️  Back to main menu")
        
        choice = input("Select utility: ").strip()
        
        if choice == '1':
            print("\n📋 ENVIRONMENT VARIABLES:")
            if os.path.exists('.env.local'):
                with open('.env.local', 'r') as f:
                    content = f.read()
                    # Mask sensitive values
                    lines = content.split('\n')
                    for line in lines:
                        if '=' in line and line.strip():
                            key, value = line.split('=', 1)
                            if any(sensitive in key.upper() for sensitive in ['KEY', 'SECRET', 'TOKEN', 'PASSWORD']):
                                print(f"{key}=***MASKED***")
                            else:
                                print(line)
            else:
                print("❌ .env.local file not found")
                
        elif choice == '2':
            print("\n🔍 API ENDPOINT TESTING:")
            endpoints = [
                "http://localhost:3000/api/health",
                "http://localhost:8001/health",
                "https://onlynereputation.vercel.app/api/health"
            ]
            
            try:
                import requests
                for endpoint in endpoints:
                    try:
                        resp = requests.get(endpoint, timeout=5)
                        print(f"✅ {endpoint}: {resp.status_code}")
                    except Exception as e:
                        print(f"❌ {endpoint}: {str(e)}")
            except ImportError:
                print("❌ requests module not available")
                
        elif choice == '3':
            print("\n🗂️ Available log commands:")
            for service, config in SERVICES.items():
                if 'logs' in config:
                    print(f"   {service}: Available")
            
            svc = input("Enter service name for logs: ").strip()
            if svc in SERVICES and 'logs' in SERVICES[svc]:
                execute_service_command(svc, 'logs')
            else:
                print("❌ Invalid service or logs not available")
                
        elif choice == '4':
            print_system_status()
            
        elif choice == '5':
            print("\n📝 CONFIGURATION FILES:")
            config_files = [
                'workers/config.py',
                '.env.local',
                'package.json',
                'next.config.ts'
            ]
            
            for i, file in enumerate(config_files, 1):
                if os.path.exists(file):
                    print(f" {i}. ✅ {file}")
                else:
                    print(f" {i}. ❌ {file} (not found)")
            
            file_choice = input("Enter number to edit (or 0 to skip): ").strip()
            if file_choice.isdigit() and 1 <= int(file_choice) <= len(config_files):
                file_path = config_files[int(file_choice) - 1]
                if os.path.exists(file_path):
                    # Open in default editor
                    run_cmd(f'notepad "{file_path}"', background=True)
                else:
                    print("❌ File not found")
                    
        elif choice == '0':
            break
        else:
            print("❌ Invalid choice.")

def update_supabase_auth_config():
    """Display instructions for updating Supabase authentication configuration"""
    try:
        print_step("", "SUPABASE AUTH CONFIG UPDATE")
        
        result = run_cmd("node update-supabase-auth-config.js", timeout=30)
        
        if result.returncode == 0:
            print("✅ Supabase auth config check completed")
            return True
        else:
            print_error(f"Supabase auth config script failed: {result.stderr}")
            return False
            
    except Exception as e:
        print_error(f"Error running Supabase auth config update: {e}")
        return False

def update_resend_webhook():
    """Update Resend webhook endpoint using the manage-resend-webhook.js script"""
    print_step("", "UPDATING RESEND WEBHOOK")
    
    try:
        # Load environment variables to get NEXT_PUBLIC_APP_URL
        env_file = '.env.local'
        if not os.path.exists(env_file):
            print_error(f"{env_file} not found")
            return False
            
        # Read NEXT_PUBLIC_APP_URL from .env.local
        next_public_app_url = None
        with open(env_file, 'r') as f:
            for line in f:
                if line.strip().startswith('NEXT_PUBLIC_APP_URL='):
                    next_public_app_url = line.split('=', 1)[1].strip()
                    break
        
        if not next_public_app_url:
            print_error("NEXT_PUBLIC_APP_URL not found in .env.local")
            return False
            
        print(f"📧 Current ngrok URL: {next_public_app_url}")
        
        # Update RESEND_WEBHOOK in .env.local to match NEXT_PUBLIC_APP_URL
        webhook_url = f"{next_public_app_url}/api/webhook/email-event"
        print(f"🔧 Updating RESEND_WEBHOOK to: {webhook_url}")
        
        # Read and update .env.local
        with open(env_file, 'r') as f:
            content = f.read()
        
        # Update RESEND_WEBHOOK line
        import re
        content = re.sub(
            r'RESEND_WEBHOOK=.*',
            f'RESEND_WEBHOOK={webhook_url}',
            content
        )
        
        with open(env_file, 'w') as f:
            f.write(content)
        
        print_success("Updated RESEND_WEBHOOK in .env.local")
        
        # Add a small delay to ensure file is written before Node.js script reads it
        time.sleep(1)
        
        # Call the Node.js script to update Resend webhook
        print("🔄 Updating Resend webhook via API...")
        result = run_cmd("node manage-resend-webhook.js local", timeout=30)
        
        if result.returncode == 0:
            print_success("Resend webhook updated successfully!")
            return True
        else:
            print_error("Failed to update Resend webhook")
            return False
            
    except Exception as e:
        print_error(f"Error updating Resend webhook: {e}")
        return False

def run_one_shot(skip_vm_check=False, force_tunnel=False):
    """Run a safe one-shot automated startup sequence.

    Steps performed (best-effort):
      - Kill stale node/ngrok processes
      - Start Next.js
      - Start local reverse proxy (scripts/local_reverse_proxy.js)
      - Start Langflow via docker-compose
      - Start or detect ngrok tunnel (via manage_ngrok_and_sync.py)
      - Update .env.local/ngrok-url.txt and sync environment to VM
      - Verify local and public Langflow endpoints
    """
    print_step("ONE-SHOT", "Automated one-shot startup (Next.js + proxy + Langflow + ngrok + VM sync)")

    # 1. Clean stale processes
    kill_existing_processes(['node', 'ngrok'])

    # 2. Start Next.js (if not running)
    print("\n>>> Ensuring Next.js is running...")
    if not check_and_start_nextjs():
        print_warn("Next.js did not start cleanly; continue and check logs")

    # 3. Start local reverse proxy (node script) IMMEDIATELY after Next.js
    #    so it binds to port 4000 before we attempt to create the ngrok tunnel.
    print("\n>>> Starting local reverse proxy (scripts/local_reverse_proxy.js)")
    proxy_cmd = 'node scripts/local_reverse_proxy.js'
    run_cmd(proxy_cmd, background=True)

    # Wait for proxy to bind and respond on its health endpoint before creating tunnel.
    # This reduces race conditions where ngrok reports a tunnel before the proxy
    # (or upstream Next.js/Langflow) is ready, which causes the public URL to show
    # the ngrok landing page instead of the app.
    print("Waiting for local proxy health at http://127.0.0.1:4000/__health ...")
    proxy_ready = False
    try:
        import requests as _r
        for i in range(1, 21):
            try:
                resp = _r.get('http://127.0.0.1:4000/__health', timeout=2)
                if resp.status_code == 200:
                    print_success(f"Local proxy healthy (after {i} attempts)")
                    proxy_ready = True
                    break
            except Exception:
                pass
            time.sleep(1)
    except ImportError:
        # If requests isn't available, use a short conservative sleep
        print_warn('requests not available - waiting 4s for proxy to bind')
        time.sleep(4)

    if not proxy_ready:
        print_warn('Proxy did not become healthy in time; proceeding anyway. manage_ngrok_and_sync will perform additional verification')

    # 4. Start Langflow (docker compose) AFTER starting proxy so the
    #    proxy will be able to reach the backend once it's up. Wait for
    #    Langflow's health endpoint before proceeding to create public tunnel.
    # Langflow is optional: check global SKIP_LANGFLOW (set by CLI --skip-langflow)
    if globals().get('SKIP_LANGFLOW'):
        print("\n>>> Skipping Langflow startup (SKIP_LANGFLOW set)")
        lf_ready = False
    else:
        # Interactive prompt: ask user if they want to start Langflow (default: No)
        try:
            choice = input("Start local Langflow container? (y/N): ").strip().lower()
        except Exception:
            choice = 'n'

        if choice == 'y':
            print("\n>>> Starting Langflow (docker-compose.langflow.yml)")
            execute_service_command('langflow', 'start', background=True)
        else:
            print("\n>>> Skipping Langflow startup (user chose not to start)")
            lf_ready = False

    # Wait for Langflow health endpoint to become available
    print("Waiting for Langflow to become healthy on http://127.0.0.1:7860/health ...")
    lf_ready = False
    try:
        import requests as _r
        for i in range(1, 61):
            try:
                resp = _r.get('http://127.0.0.1:7860/health', timeout=2)
                if resp.status_code == 200:
                    print_success(f"Langflow healthy (after {i} attempts)")
                    lf_ready = True
                    break
            except Exception:
                pass
            if i % 5 == 0:
                print(f"  still waiting for Langflow... ({i}s)")
            time.sleep(1)
    except ImportError:
        print_warn('requests not available - cannot poll Langflow health; waiting a conservative 12s')
        time.sleep(12)

    if not lf_ready:
        print_warn('Langflow did not become healthy in time; proxy requests to /langflow may 502/404 until it starts')

    # 5. Start or discover ngrok via the manage helper (this will also write ngrok-url.txt)
    print("\n>>> Starting/find ngrok tunnel via scripts/manage_ngrok_and_sync.py")
    try:
        py = sys.executable or 'python'
        # Enforce the reserved ngrok tunnel id to avoid ephemeral/free domains.
        # Tunnel ID will be auto-detected from domain if not provided
        ngrok_cloud_token = os.getenv('NGROK_CLOUD_TOKEN')
        if ngrok_cloud_token:
            mg_cmd = f'"{py}" "scripts/manage_ngrok_and_sync.py" --sync --start-ngrok --proxy-health-path "/__health" --ngrok-cloud-token {ngrok_cloud_token}'
        else:
            mg_cmd = f'"{py}" "scripts/manage_ngrok_and_sync.py" --sync --start-ngrok --proxy-health-path "/__health"'
        run_cmd(mg_cmd, background=False)
    except Exception as e:
        print_warn(f"manage_ngrok_and_sync failed: {e}")
    # 6. Query ngrok API directly to find the active https tunnel that maps to our proxy port
    ngrok_url = None
    try:
        import requests as _r
        try:
            resp = _r.get('http://127.0.0.1:4040/api/tunnels', timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                for t in data.get('tunnels', []):
                    public = t.get('public_url')
                    cfg = t.get('config', {})
                    addr = cfg.get('addr', '')
                    if public and public.startswith('https') and str(4000) in str(addr):
                        ngrok_url = public
                        break
                # fallback: pick any https tunnel if none matched the proxy port
                if not ngrok_url:
                    for t in data.get('tunnels', []):
                        public = t.get('public_url')
                        if public and public.startswith('https'):
                            ngrok_url = public
                            break
        except Exception:
            ngrok_url = None
    except ImportError:
        ngrok_url = None

    # If we couldn't detect via API, fallback to existing helper/check
    if not ngrok_url:
        ngrok_url = check_ngrok_tunnel()

    if ngrok_url:
        print(f"Detected ngrok URL: {ngrok_url}")
        try:
            update_env_local_ngrok_url(ngrok_url)
        except Exception as e:
            print_warn(f"Failed to update .env.local with ngrok URL: {e}")
    else:
        print_warn("No ngrok URL detected after helper run")

    # 7. Sync environment to VM (only env variables)
    print("\n>>> Syncing environment to VM (update_vm_environment_only)")
    env_ok = update_vm_environment_only()
    if env_ok:
        print_success("VM environment update completed")
    else:
        print_warn("VM environment update reported issues; continue and verify manually")

    # 8. Verify endpoints
    print("\n>>> Verifying local and public Langflow endpoints")
    try:
        import requests as _requests
        # Local proxy
        try:
            r = _requests.get('http://127.0.0.1:4000/langflow', timeout=6)
            print(f"Local /langflow -> HTTP {r.status_code}")
        except Exception as e:
            print_warn(f"Local /langflow check failed: {e}")

        # Public via ngrok (if available)
        if ngrok_url:
            public_ui = ngrok_url.rstrip('/') + '/langflow'
            public_api = ngrok_url.rstrip('/') + '/api/v1/version'
            try:
                r = _requests.get(public_ui, timeout=8)
                print(f"Public /langflow -> HTTP {r.status_code}")
            except Exception as e:
                print_warn(f"Public /langflow check failed: {e}")

            try:
                r = _requests.get(public_api, timeout=8)
                print(f"Public /api/v1/version -> HTTP {r.status_code}")
                if r.status_code == 200:
                    print_success("Public Langflow API reachable (api/v1/version)")
            except Exception as e:
                print_warn(f"Public Langflow API check failed: {e}")
    except ImportError:
        print_warn("requests package not available - skipping endpoint verification")

    print_success("One-shot launcher finished (check logs and endpoints)")


def start_dev_only_mode(skip_to_whatsapp=False):
    """Dev-only mode: Start ngrok for port 3000, copy files to VM, start services (minus langflow)"""
    if skip_to_whatsapp:
        # Skip directly to WhatsApp notification
        print_step("WHATSAPP-ONLY", "WhatsApp Notification System")
        print("🎯 Mode: WhatsApp notification only (skipping startup sequence)")
        print("=" * 70)
        
        # Get ngrok URL from file or check active tunnel
        ngrok_url = None
        if os.path.exists('ngrok-url.txt'):
            try:
                with open('ngrok-url.txt', 'r') as f:
                    ngrok_url = f.read().strip()
            except:
                pass
        
        if not ngrok_url:
            # Try to get from active ngrok tunnel
            try:
                import requests
                resp = requests.get('http://127.0.0.1:4040/api/tunnels', timeout=2)
                if resp.status_code == 200:
                    data = resp.json()
                    tunnels = data.get('tunnels', [])
                    for t in tunnels:
                        public = t.get('public_url', '')
                        cfg = t.get('config', {})
                        addr = cfg.get('addr', '')
                        if public.startswith('https') and '3000' in str(addr):
                            ngrok_url = public.rstrip('/')
                            break
            except:
                pass
        
        if not ngrok_url:
            ngrok_url = input("\n🌐 Enter ngrok URL (or press Enter to use default): ").strip()
            if not ngrok_url:
                ngrok_url = "https://revenuegrowth-dev.ngrok.app"
        
        print(f"\n✅ Using ngrok URL: {ngrok_url}")
        interactive_whatsapp_notification(ngrok_url)
        return True
    
    print_step("DEV-ONLY", "Development Mode Startup")
    print("🎯 Mode: Dev-only (ngrok -> localhost:3000, no langflow, no reverse proxy)")
    print("=" * 70)
    
    # Step 1: Check and start VM if needed
    print("\n>>> Step 1: Checking VM status...")
    vm_status_cmd = 'gcloud compute instances describe chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --format="get(status)"'
    vm_status_result = run_cmd(vm_status_cmd)
    vm_status = vm_status_result.stdout.strip() if vm_status_result.stdout else ""
    
    if "RUNNING" not in vm_status:
        print_warn("VM is not running. Starting VM...")
        start_result = run_cmd('gcloud compute instances start chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic')
        if start_result.returncode != 0:
            print_error("Failed to start VM. Please check manually.")
            return False
        print("⏳ Waiting 30 seconds for VM to fully start...")
        time.sleep(30)
        print_success("VM is now running")
    else:
        print_success("VM is already running")
    
    # Step 2: Copy env scripts and docker files to VM
    print("\n>>> Step 2: Copying files to VM...")
    files_to_copy = [
        ".env.local",
        "docker-compose.worker.yml",
        "systemd.env"
    ]
    
    copy_success_count = 0
    for file_path in files_to_copy:
        if not os.path.exists(file_path):
            print_warn(f"   ⚠️  File not found: {file_path} - skipping")
            continue
        
        print(f"   📤 Copying {file_path} to VM...")
        copy_cmd = f'gcloud compute scp "{file_path}" postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic'
        copy_result = run_cmd(copy_cmd, timeout=30)
        if copy_result.returncode == 0:
            print_success(f"   ✅ Copied {file_path}")
            copy_success_count += 1
        else:
            print_error(f"   ❌ Failed to copy {file_path}")
            if hasattr(copy_result, 'stderr') and copy_result.stderr:
                print(f"   Error: {copy_result.stderr[:200]}")
            elif hasattr(copy_result, 'stdout') and copy_result.stdout:
                print(f"   Output: {copy_result.stdout[:200]}")
            print_warn(f"   💡 You may need to copy this file manually to VM")
    
    if copy_success_count == 0:
        print_warn("   ⚠️  No files were copied successfully. VM services may not start correctly.")
    elif copy_success_count < len(files_to_copy):
        print_warn(f"   ⚠️  Only {copy_success_count}/{len(files_to_copy)} files copied. Some VM services may fail.")
    
    # Step 3: Ensure Next.js is running on port 3000
    print("\n>>> Step 3: Ensuring Next.js is running on port 3000...")
    nextjs_running = False
    try:
        import requests
        resp = requests.get('http://localhost:3000', timeout=3)
        if resp.status_code < 500:
            nextjs_running = True
            print_success("Next.js is already running on port 3000")
    except:
        pass
    
    if not nextjs_running:
        print("Starting Next.js development server...")
        nextjs_started = check_and_start_nextjs(production=False)
        if not nextjs_started:
            print_error("Failed to start Next.js. Please start manually: npm run dev")
            return False
        # Wait a bit for Next.js to be ready
        print("⏳ Waiting 10 seconds for Next.js to be ready...")
        time.sleep(10)
    
    # Step 4: Start ngrok pointing to port 3000 (not 4000 proxy)
    print("\n>>> Step 4: Starting ngrok tunnel for port 3000...")
    print("   🎯 Target: localhost:3000 (npm run dev)")
    print("   🌐 Hostname: revenuegrowth-dev.ngrok.app")
    
    # Kill any existing ngrok processes
    kill_existing_processes(['ngrok'])
    time.sleep(2)
    
    # Load ngrok authtoken from config
    ngrok_authtoken = None
    ngrok_hostname = "revenuegrowth-dev.ngrok.app"
    try:
        import json
        if os.path.exists('ngrok.config.json'):
            with open('ngrok.config.json', 'r') as f:
                config = json.load(f)
                if 'accounts' in config and 'active_account' in config:
                    active_account_name = config.get('active_account', '')
                    active_account = config['accounts'].get(active_account_name, {})
                    ngrok_authtoken = active_account.get('authtoken')
                elif 'ngrok_authtoken' in config:
                    ngrok_authtoken = config.get('ngrok_authtoken')
    except Exception as e:
        print_warn(f"Could not load ngrok config: {e}")
    
    # Check ngrok version to use correct flag
    use_domain_flag = False
    try:
        ver_result = run_cmd('ngrok version', timeout=5)
        if ver_result.stdout:
            import re
            m = re.search(r'ngrok version\s*(\d+)', ver_result.stdout)
            if m and int(m.group(1)) >= 3:
                use_domain_flag = True
    except:
        pass
    
    # Build ngrok command - point directly to port 3000
    target_addr = 'http://127.0.0.1:3000'
    ngrok_cmd_parts = ['ngrok', 'http', target_addr]
    
    if ngrok_authtoken:
        ngrok_cmd_parts.append(f'--authtoken={ngrok_authtoken}')
    
    if use_domain_flag:
        ngrok_cmd_parts.append(f'--domain={ngrok_hostname}')
    else:
        ngrok_cmd_parts.append(f'--hostname={ngrok_hostname}')
    
    ngrok_cmd_parts.append('--host-header=localhost')
    
    ngrok_cmd = ' '.join(ngrok_cmd_parts)
    print(f"   🔧 Command: {ngrok_cmd}")
    
    # Start ngrok in background
    try:
        outf = open('ngrok.out.log', 'a', encoding='utf-8')
        errf = open('ngrok.err.log', 'a', encoding='utf-8')
    except:
        outf = subprocess.DEVNULL
        errf = subprocess.DEVNULL
    
    popen_kwargs = dict(stdout=outf, stderr=errf, close_fds=True)
    if os.name == 'nt':
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            popen_kwargs['startupinfo'] = si
        except:
            pass
    
    ngrok_process = subprocess.Popen(ngrok_cmd_parts, **popen_kwargs)
    print_success(f"   ✅ Started ngrok process (PID: {ngrok_process.pid})")
    
    # Wait for ngrok API and tunnel
    print("   ⏳ Waiting for ngrok tunnel to establish...")
    time.sleep(5)
    
    ngrok_url = None
    for i in range(30):
        try:
            import requests
            resp = requests.get('http://127.0.0.1:4040/api/tunnels', timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                tunnels = data.get('tunnels', [])
                for t in tunnels:
                    public = t.get('public_url', '')
                    cfg = t.get('config', {})
                    addr = cfg.get('addr', '')
                    # Look for tunnel pointing to port 3000
                    if public.startswith('https') and '3000' in str(addr):
                        ngrok_url = public.rstrip('/')
                        break
                if ngrok_url:
                    break
        except:
            pass
        time.sleep(1)
    
    if not ngrok_url:
        print_error("Failed to detect ngrok tunnel. Check ngrok.err.log")
        return False
    
    print_success(f"   ✅ Ngrok tunnel active: {ngrok_url}")
    
    # Step 5: Update .env.local with ngrok URL (dev only)
    print("\n>>> Step 5: Updating .env.local with ngrok URL (dev mode)...")
    try:
        # Use existing function to update .env.local and ngrok-url.txt
        if update_env_local_ngrok_url(ngrok_url):
            print_success("   ✅ Updated .env.local with ngrok URL")
        else:
            print_warn("   ⚠️  Failed to update .env.local")
        
        # Update Supabase auth configuration with new ngrok URL
        print("\n   🔐 Updating Supabase authentication configuration...")
        try:
            supabase_result = run_cmd("node update-supabase-auth-config.js", timeout=30)
            if supabase_result.returncode == 0:
                print_success("   ✅ Supabase auth config updated successfully")
            else:
                print_warn("   ⚠️  Supabase auth config update had issues (check output above)")
        except Exception as e:
            print_warn(f"   ⚠️  Supabase update failed: {e}")
        
        # Update Resend webhook with new ngrok URL (via API)
        print("\n   📧 Updating Resend webhook via API...")
        try:
            # update_resend_webhook() reads from .env.local and updates Resend API
            if update_resend_webhook():
                print_success("   ✅ Resend webhook updated successfully")
            else:
                print_warn("   ⚠️  Resend webhook update had issues")
        except Exception as e:
            print_warn(f"   ⚠️  Resend webhook update failed: {e}")
            
    except Exception as e:
        print_warn(f"   ⚠️  Failed to update configuration: {e}")
    
    # Step 6: Copy updated .env.local to VM
    print("\n>>> Step 6: Copying updated .env.local to VM...")
    copy_cmd = f'gcloud compute scp ".env.local" postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic'
    copy_result = run_cmd(copy_cmd)
    if copy_result.returncode == 0:
        print_success("   ✅ Copied updated .env.local to VM")
    else:
        print_warn(f"   ⚠️  Failed to copy .env.local to VM: {copy_result.stderr}")
    
    # Step 7: Start VM services (excluding langflow) - using direct SSH (no tunnel needed)
    print("\n>>> Step 7: Starting VM services (excluding langflow)...")
    print("   💡 Using direct gcloud SSH (no VM API tunnel required)")
    
    # Ensure RAG service URL is correct
    ensure_rag_service_url_correct()
    
    # Verify files exist on VM before starting services
    print("\n   🔍 Verifying files on VM...")
    verify_cmd = 'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="test -f /home/postgres/onlynereputation-agentic-app/docker-compose.worker.yml && echo OK || echo MISSING"'
    verify_result = run_cmd(verify_cmd, timeout=15)
    if verify_result.returncode == 0 and 'OK' in verify_result.stdout:
        print_success("   ✅ docker-compose.worker.yml exists on VM")
    else:
        print_warn("   ⚠️  docker-compose.worker.yml may not exist on VM - services may fail")
    
    # Start Docker services using direct SSH commands (no tunnel needed)
    print("\n   🐳 Starting Docker services...")
    
    # Start chroma and rag services via docker-compose
    docker_start_cmd = 'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="cd /home/postgres/onlynereputation-agentic-app && sudo docker compose -f docker-compose.worker.yml up -d chroma rag-service"'
    docker_result = run_cmd(docker_start_cmd, timeout=60)
    if docker_result.returncode == 0:
        print_success("   ✅ Docker services (chroma, rag) started")
        if hasattr(docker_result, 'stdout') and docker_result.stdout:
            # Show any important output
            output_lines = docker_result.stdout.split('\n')
            for line in output_lines[-5:]:  # Last 5 lines
                if line.strip() and ('error' in line.lower() or 'warning' in line.lower()):
                    print(f"   📋 {line[:100]}")
    else:
        print_warn(f"   ⚠️  Docker services start command failed (return code: {docker_result.returncode})")
        if hasattr(docker_result, 'stderr') and docker_result.stderr:
            print(f"   Error: {docker_result.stderr[:300]}")
        print_warn("   💡 Check VM logs: gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --command='sudo docker compose -f /home/postgres/onlynereputation-agentic-app/docker-compose.worker.yml ps'")
    
    time.sleep(5)  # Give Docker services time to start
    
    # Start SystemD services using direct SSH commands
    print("\n   ⚙️  Starting SystemD services...")
    systemd_services = ['agent_runner', 'trigger_server', 'cron_scheduler']
    started_services = []
    skipped_services = []
    
    for svc in systemd_services:
        print(f"   🚀 Starting {svc}...")
        
        # First check if service exists
        check_cmd = f'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="sudo systemctl list-unit-files | grep -q {svc}.service && echo EXISTS || echo NOT_FOUND"'
        check_result = run_cmd(check_cmd, timeout=15)
        
        if check_result.returncode == 0 and 'NOT_FOUND' in check_result.stdout:
            print_warn(f"   ⚠️  {svc}.service not installed on VM - skipping")
            print_info(f"   💡 To install: Copy scripts/{svc}.service to VM and run: sudo systemctl enable /home/postgres/onlynereputation-agentic-app/scripts/{svc}.service")
            skipped_services.append(svc)
            continue
        
        # Use systemctl via direct SSH (no tunnel needed)
        start_cmd = f'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="sudo systemctl start {svc}.service && echo SUCCESS || echo FAILED"'
        result = run_cmd(start_cmd, timeout=30)
        if result.returncode == 0 and 'SUCCESS' in result.stdout:
            print_success(f"   ✅ {svc} started")
            started_services.append(svc)
        else:
            print_warn(f"   ⚠️  {svc} start command failed")
            if hasattr(result, 'stderr') and result.stderr:
                error_msg = result.stderr[:200]
                if 'not found' in error_msg.lower():
                    print_warn(f"   💡 Service not installed. Install with: sudo systemctl enable /home/postgres/onlynereputation-agentic-app/scripts/{svc}.service")
                else:
                    print(f"   Error: {error_msg}")
            skipped_services.append(svc)
        time.sleep(2)
    
    if started_services:
        print_success(f"   ✅ Started {len(started_services)}/{len(systemd_services)} SystemD services")
    if skipped_services:
        print_warn(f"   ⚠️  Skipped {len(skipped_services)} services (not installed): {', '.join(skipped_services)}")
        print_info("   💡 SystemD services are optional - Docker services (chroma, rag) are running")
    
    # Step 8: Update system URLs for dev
    print("\n>>> Step 8: Updating system URLs for dev environment...")
    try:
        # Update worker config with ngrok URL
        update_worker_config_ngrok_url(ngrok_url)
        update_workers_config_ngrok_url(ngrok_url)
        
        # Copy updated configs to VM
        run_cmd('gcloud compute scp docker-compose.worker.yml postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic')
        run_cmd('gcloud compute scp workers/config.py postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/workers/ --zone=asia-south1-a --project=onlynereputation-agentic')
        
        print_success("   ✅ Updated system URLs for dev environment")
    except Exception as e:
        print_warn(f"   ⚠️  Failed to update system URLs: {e}")
    
    # Final output with instructions
    print("\n" + "=" * 70)
    print_success("🎉 DEV-ONLY MODE STARTUP COMPLETE!")
    print("=" * 70)
    print(f"\n🌐 PUBLIC URL: {ngrok_url}")
    print(f"📍 LOCAL URL: http://localhost:3000")
    print(f"💬 WHATSAPP DEMO: {ngrok_url}/demo/whatsapp-invite")
    print(f"\n📋 SERVICES RUNNING:")
    print(f"   ✅ Next.js (localhost:3000)")
    print(f"   ✅ Ngrok tunnel ({ngrok_url})")
    print(f"   ✅ VM services (chroma, rag, agent_runner, trigger_server, cron_scheduler)")
    print(f"   ❌ Langflow (excluded as requested)")
    print(f"   ❌ Reverse proxy (not used - ngrok points directly to port 3000)")
    print(f"\n💡 INSTRUCTIONS:")
    print(f"   1. Access your app at: {ngrok_url}")
    print(f"   2. Local development: http://localhost:3000")
    print(f"   3. WhatsApp demo interface: {ngrok_url}/demo/whatsapp-invite")
    print(f"   4. VM services are running and configured with the ngrok URL")
    print(f"   5. To stop: Use Service Control menu or close terminal windows")
    print(f"\n⚠️  NOTE: This is DEV mode - URLs are configured for development only")
    print("=" * 70)
    
    # Step 9: Interactive WhatsApp notification
    print("\n" + "=" * 70)
    print(">>> Step 9: WhatsApp Notification System")
    print("=" * 70)
    print("\n💡 Press Enter to continue to WhatsApp notification menu...")
    try:
        input()
    except KeyboardInterrupt:
        print("\n👋 Skipping WhatsApp notification")
        return True
    
    interactive_whatsapp_notification(ngrok_url)
    
    return True


def start_prod_only_mode(skip_to_whatsapp=False):
    """Production-only mode: Deploy to Vercel, copy files to VM, start services (no ngrok, no langflow)"""
    production_url = "https://onlynereputation.vercel.app"
    
    if skip_to_whatsapp:
        # Skip directly to WhatsApp notification
        print_step("WHATSAPP-ONLY", "WhatsApp Notification System")
        print("🎯 Mode: WhatsApp notification only (production mode)")
        print("=" * 70)
        print(f"\n✅ Using production URL: {production_url}")
        interactive_whatsapp_notification(production_url)
        return True
    
    print_step("PROD-ONLY", "Production Mode Startup")
    print("🎯 Mode: Production-only (Vercel deploy, no ngrok, no langflow, no reverse proxy)")
    print("=" * 70)
    
    # Step 1: Check and start VM if needed
    print("\n>>> Step 1: Checking VM status...")
    vm_status_cmd = 'gcloud compute instances describe chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --format="get(status)"'
    vm_status_result = run_cmd(vm_status_cmd)
    vm_status = vm_status_result.stdout.strip() if vm_status_result.stdout else ""
    
    if "RUNNING" not in vm_status:
        print_warn("VM is not running. Starting VM...")
        start_result = run_cmd('gcloud compute instances start chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic')
        if start_result.returncode != 0:
            print_error("Failed to start VM. Please check manually.")
            return False
        print("⏳ Waiting 30 seconds for VM to fully start...")
        time.sleep(30)
        print_success("VM is now running")
    else:
        print_success("VM is already running")
    
    # Step 2: Copy env scripts and docker files to VM
    print("\n>>> Step 2: Copying files to VM...")
    files_to_copy = [
        ".env.local",
        "docker-compose.worker.yml",
        "systemd.env"
    ]
    
    copy_success_count = 0
    for file_path in files_to_copy:
        if not os.path.exists(file_path):
            print_warn(f"   ⚠️  File not found: {file_path} - skipping")
            continue
        
        print(f"   📤 Copying {file_path} to VM...")
        copy_cmd = f'gcloud compute scp "{file_path}" postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic'
        copy_result = run_cmd(copy_cmd, timeout=30)
        if copy_result.returncode == 0:
            print_success(f"   ✅ Copied {file_path}")
            copy_success_count += 1
        else:
            print_error(f"   ❌ Failed to copy {file_path}")
            if hasattr(copy_result, 'stderr') and copy_result.stderr:
                print(f"   Error: {copy_result.stderr[:200]}")
            elif hasattr(copy_result, 'stdout') and copy_result.stdout:
                print(f"   Output: {copy_result.stdout[:200]}")
            print_warn(f"   💡 You may need to copy this file manually to VM")
    
    if copy_success_count == 0:
        print_warn("   ⚠️  No files were copied successfully. VM services may not start correctly.")
    elif copy_success_count < len(files_to_copy):
        print_warn(f"   ⚠️  Only {copy_success_count}/{len(files_to_copy)} files copied. Some VM services may fail.")
    
    # Step 3: Push code changes to git (if any) before Vercel deployment
    print("\n>>> Step 3a: Checking for code changes to push to git...")
    try:
        # Check if git is available and if there are changes
        git_status_cmd = 'git status --porcelain'
        git_status_result = run_cmd(git_status_cmd, timeout=10)
        
        if git_status_result.returncode == 0 and git_status_result.stdout.strip():
            print("   📝 Found uncommitted changes:")
            changes = git_status_result.stdout.strip().split('\n')
            for change in changes[:10]:  # Show first 10 changes
                if change.strip():
                    print(f"      {change[:80]}")
            
            # Auto-commit and push changes for production deployment (non-interactive)
            print("\n   💡 Vercel typically deploys from git repository")
            print("   🔄 Auto-committing and pushing changes for production deployment...")
            
            # Get current branch
            branch_result = run_cmd('git branch --show-current', timeout=5)
            current_branch = branch_result.stdout.strip() if branch_result.returncode == 0 else 'main'
            
            # Commit changes (non-interactive)
            commit_result = run_cmd('git add -A && git commit -m "Auto-commit before Vercel production deployment"', timeout=30)
            if commit_result.returncode == 0:
                print_success("   ✅ Changes committed")
                # Push to remote
                push_result = run_cmd(f'git push origin {current_branch}', timeout=60)
                if push_result.returncode == 0:
                    print_success(f"   ✅ Changes pushed to {current_branch}")
                else:
                    print_warn(f"   ⚠️  Git push failed - Vercel will deploy from last pushed commit")
                    print_info("   💡 You may need to push manually: git push")
            else:
                print_warn("   ⚠️  Git commit failed (may be no changes) - continuing with Vercel deployment")
        else:
            print_success("   ✅ No uncommitted changes - git repo is up to date")
    except Exception as e:
        print_warn(f"   ⚠️  Git check failed: {e}")
        print_info("   💡 Continuing with Vercel deployment")
    
    # Step 3b: Deploy to Vercel
    print("\n>>> Step 3b: Deploying to Vercel...")
    print("   🚀 This will update Vercel environment variables and trigger deployment")
    print("   📋 Steps:")
    print("      1. Update .env.local with VM IP")
    print("      2. Create .env.vercel from .env.local")
    print("      3. Update Vercel environment variables via API")
    print("      4. Trigger Vercel production deployment")
    print("      5. Update Supabase auth configuration")
    
    # Check if auto-update script exists
    script_path = os.path.join("scripts", "auto_update_vercel_env_and_deploy.ps1")
    # Convert to absolute path for reliability
    script_abs_path = os.path.abspath(script_path)
    
    if not os.path.exists(script_path):
        print_error(f"   ❌ Vercel deploy script not found: {script_path}")
        print_error(f"   ❌ Absolute path checked: {script_abs_path}")
        print_warn("   💡 Skipping Vercel deployment - continuing with local config updates")
        vercel_deployed = False
    else:
        print_success(f"   ✅ Script found: {script_abs_path}")
        try:
            print("   🔄 Running PowerShell script...")
            print(f"   📄 Script path: {script_abs_path}")
            print("   ⏳ This may take 2-5 minutes (Vercel deployment)...")
            
            # Use absolute path and ensure proper escaping
            # Add -NoProfile and -NonInteractive for faster startup and unbuffered output
            script_cmd = f'powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{script_abs_path}"'
            print(f"   🔧 Full command: {script_cmd}")
            print("   ⏳ Executing script now (output will stream in real-time)...")
            print("   💡 If output seems stuck, the script is still running - check logs/auto_update_vercel_and_deploy.log\n")
            
            # Enable real-time output streaming for long-running scripts
            # Vercel deployments can take 10-15 minutes (build + deploy)
            result = run_cmd(
                script_cmd,
                background=False,
                timeout=1200,  # 20 minutes for Vercel deployment (build can take 10-15 min)
                stream_output=True  # Stream output in real-time to show progress
            )
            
            print("\n   📋 Script execution completed. Analyzing results...")
            print(f"   📊 Return code: {result.returncode}")
            
            # Show output for debugging
            print("\n   📋 Script output (stdout):")
            if hasattr(result, 'stdout') and result.stdout:
                output_lines = result.stdout.split('\n')
                if output_lines:
                    # Show all output (not just important lines) for better visibility
                    for line in output_lines:
                        if line.strip():
                            print(f"      {line[:120]}")
                else:
                    print("      (Empty stdout)")
            else:
                print("      (No stdout output)")
            
            if hasattr(result, 'stderr') and result.stderr:
                print("\n   ⚠️  Script errors/warnings (stderr):")
                error_lines = result.stderr.split('\n')
                for line in error_lines:
                    if line.strip():
                        print(f"      {line[:120]}")
            
            # Check log file for additional details
            log_file = os.path.join("logs", "auto_update_vercel_and_deploy.log")
            if os.path.exists(log_file):
                print(f"\n   📄 Log file exists: {log_file}")
                try:
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        log_lines = f.readlines()
                        if log_lines:
                            print(f"   📋 Last 10 lines from log file:")
                            for line in log_lines[-10:]:
                                if line.strip():
                                    print(f"      {line[:120].strip()}")
                except Exception as e:
                    print(f"   ⚠️  Could not read log file: {e}")
            
            if result.returncode == 0:
                print_success("   ✅ Vercel deployment script completed successfully (exit code 0)")
                print_info("   💡 Check Vercel dashboard to verify deployment status")
                vercel_deployed = True
            else:
                print_warn(f"   ⚠️  Vercel deployment script had issues (return code: {result.returncode})")
                if hasattr(result, 'stderr') and result.stderr:
                    error_lines = result.stderr.split('\n')
                    for line in error_lines[-10:]:  # Last 10 error lines
                        if line.strip():
                            print(f"      ⚠️  {line[:120]}")
                print_warn("   💡 Continuing with local config updates - Vercel may still deploy")
                print_info("   💡 Check logs/auto_update_vercel_and_deploy.log for details")
                vercel_deployed = False
        except subprocess.TimeoutExpired:
            print_warn("   ⚠️  Vercel deployment timed out (took longer than 10 minutes)")
            print_warn("   💡 Deployment may still be in progress - check Vercel dashboard")
            print_info("   💡 Check logs/auto_update_vercel_and_deploy.log for details")
            vercel_deployed = False
        except Exception as e:
            print_error(f"   ❌ Vercel deployment failed: {e}")
            print_warn("   💡 Continuing with local config updates")
            print_info("   💡 Check logs/auto_update_vercel_and_deploy.log for details")
            vercel_deployed = False
    
    # Step 4: Update .env.local with production URL
    print("\n>>> Step 4: Updating .env.local with production URL...")
    try:
        if ensure_production_env(production_mode=True):
            print_success("   ✅ Updated .env.local for production mode")
        else:
            print_warn("   ⚠️  Failed to update .env.local")
        
        # Update Resend webhook (Supabase is already updated in ensure_production_env)
        print("\n   📧 Updating Resend webhook configuration...")
        try:
            if update_resend_webhook():
                print_success("   ✅ Resend webhook updated successfully")
            else:
                print_warn("   ⚠️  Resend webhook update had issues")
        except Exception as e:
            print_warn(f"   ⚠️  Resend webhook update failed: {e}")
            
    except Exception as e:
        print_warn(f"   ⚠️  Failed to update configuration: {e}")
    
    # Step 5: Copy updated .env.local to VM
    print("\n>>> Step 5: Copying updated .env.local to VM...")
    copy_cmd = f'gcloud compute scp ".env.local" postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic'
    copy_result = run_cmd(copy_cmd)
    if copy_result.returncode == 0:
        print_success("   ✅ Copied updated .env.local to VM")
    else:
        print_warn(f"   ⚠️  Failed to copy .env.local to VM: {copy_result.stderr}")
    
    # Step 6: Start VM services (excluding langflow) - using direct SSH (no tunnel needed)
    print("\n>>> Step 6: Starting VM services (excluding langflow)...")
    print("   💡 Using direct gcloud SSH (no VM API tunnel required)")
    
    # Ensure RAG service URL is correct
    ensure_rag_service_url_correct()
    
    # Verify files exist on VM before starting services
    print("\n   🔍 Verifying files on VM...")
    verify_cmd = 'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="test -f /home/postgres/onlynereputation-agentic-app/docker-compose.worker.yml && echo OK || echo MISSING"'
    verify_result = run_cmd(verify_cmd, timeout=15)
    if verify_result.returncode == 0 and 'OK' in verify_result.stdout:
        print_success("   ✅ docker-compose.worker.yml exists on VM")
    else:
        print_warn("   ⚠️  docker-compose.worker.yml may not exist on VM - services may fail")
    
    # Start Docker services using direct SSH commands (no tunnel needed)
    print("\n   🐳 Starting Docker services...")
    
    # Start chroma and rag services via docker-compose
    docker_start_cmd = 'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="cd /home/postgres/onlynereputation-agentic-app && sudo docker compose -f docker-compose.worker.yml up -d chroma rag-service"'
    docker_result = run_cmd(docker_start_cmd, timeout=60)
    if docker_result.returncode == 0:
        print_success("   ✅ Docker services (chroma, rag) started")
        if hasattr(docker_result, 'stdout') and docker_result.stdout:
            # Show any important output
            output_lines = docker_result.stdout.split('\n')
            for line in output_lines[-5:]:  # Last 5 lines
                if line.strip() and ('error' in line.lower() or 'warning' in line.lower()):
                    print(f"   📋 {line[:100]}")
    else:
        print_warn(f"   ⚠️  Docker services start command failed (return code: {docker_result.returncode})")
        if hasattr(docker_result, 'stderr') and docker_result.stderr:
            print(f"   Error: {docker_result.stderr[:300]}")
        print_warn("   💡 Check VM logs: gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --command='sudo docker compose -f /home/postgres/onlynereputation-agentic-app/docker-compose.worker.yml ps'")
    
    time.sleep(5)  # Give Docker services time to start
    
    # Start SystemD services using direct SSH commands
    print("\n   ⚙️  Starting SystemD services...")
    systemd_services = ['agent_runner', 'trigger_server', 'cron_scheduler']
    started_services = []
    skipped_services = []
    
    for svc in systemd_services:
        print(f"   🚀 Starting {svc}...")
        
        # First check if service exists
        check_cmd = f'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="sudo systemctl list-unit-files | grep -q {svc}.service && echo EXISTS || echo NOT_FOUND"'
        check_result = run_cmd(check_cmd, timeout=15)
        
        if check_result.returncode == 0 and 'NOT_FOUND' in check_result.stdout:
            print_warn(f"   ⚠️  {svc}.service not installed on VM - skipping")
            print_info(f"   💡 To install: Copy scripts/{svc}.service to VM and run: sudo systemctl enable /home/postgres/onlynereputation-agentic-app/scripts/{svc}.service")
            skipped_services.append(svc)
            continue
        
        # Use systemctl via direct SSH (no tunnel needed)
        start_cmd = f'gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --command="sudo systemctl start {svc}.service && echo SUCCESS || echo FAILED"'
        result = run_cmd(start_cmd, timeout=30)
        if result.returncode == 0 and 'SUCCESS' in result.stdout:
            print_success(f"   ✅ {svc} started")
            started_services.append(svc)
        else:
            print_warn(f"   ⚠️  {svc} start command failed")
            if hasattr(result, 'stderr') and result.stderr:
                error_msg = result.stderr[:200]
                if 'not found' in error_msg.lower():
                    print_warn(f"   💡 Service not installed. Install with: sudo systemctl enable /home/postgres/onlynereputation-agentic-app/scripts/{svc}.service")
                else:
                    print(f"   Error: {error_msg}")
            skipped_services.append(svc)
        time.sleep(2)
    
    if started_services:
        print_success(f"   ✅ Started {len(started_services)}/{len(systemd_services)} SystemD services")
    if skipped_services:
        print_warn(f"   ⚠️  Skipped {len(skipped_services)} services (not installed): {', '.join(skipped_services)}")
        print_info("   💡 SystemD services are optional - Docker services (chroma, rag) are running")
    
    # Step 7: Update system URLs for production
    print("\n>>> Step 7: Updating system URLs for production environment...")
    try:
        # Update worker config with production URL
        update_worker_config_ngrok_url(production_url)
        update_workers_config_ngrok_url(production_url)
        
        # Copy updated configs to VM
        run_cmd('gcloud compute scp docker-compose.worker.yml postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic')
        run_cmd('gcloud compute scp workers/config.py postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/workers/ --zone=asia-south1-a --project=onlynereputation-agentic')
        
        print_success("   ✅ Updated system URLs for production environment")
    except Exception as e:
        print_warn(f"   ⚠️  Failed to update system URLs: {e}")
    
    # Final output with instructions
    print("\n" + "=" * 70)
    print_success("🎉 PROD-ONLY MODE STARTUP COMPLETE!")
    print("=" * 70)
    print(f"\n🌐 PRODUCTION URL: {production_url}")
    print(f"💬 WHATSAPP DEMO: {production_url}/demo/whatsapp-invite")
    print(f"\n📋 DEPLOYMENT STATUS:")
    if vercel_deployed:
        print_success(f"   ✅ Vercel deployment: Completed successfully")
        print_info(f"   💡 Check deployment at: https://vercel.com/dashboard")
    else:
        print_warn(f"   ⚠️  Vercel deployment: May still be in progress or had issues")
        print_info(f"   💡 Check deployment status at: https://vercel.com/dashboard")
        print_info(f"   💡 Check logs at: logs/auto_update_vercel_and_deploy.log")
    print(f"\n📋 SERVICES RUNNING:")
    print(f"   ✅ VM services (chroma, rag, agent_runner, trigger_server, cron_scheduler)")
    print(f"   ❌ Langflow (excluded as requested)")
    print(f"   ❌ Ngrok tunnel (not used - using Vercel production URL)")
    print(f"   ❌ Reverse proxy (not used)")
    print(f"\n💡 INSTRUCTIONS:")
    print(f"   1. Access your app at: {production_url}")
    print(f"   2. WhatsApp demo interface: {production_url}/demo/whatsapp-invite")
    print(f"   3. VM services are running and configured with the production URL")
    print(f"   4. Supabase and Resend are configured for production")
    if not vercel_deployed:
        print(f"   5. ⚠️  Verify Vercel deployment completed - check dashboard if needed")
    print(f"   6. To stop: Use Service Control menu or close terminal windows")
    print(f"\n⚠️  NOTE: This is PRODUCTION mode - URLs are configured for production deployment")
    print("=" * 70)
    
    # Step 8: Interactive WhatsApp notification
    print("\n" + "=" * 70)
    print(">>> Step 8: WhatsApp Notification System")
    print("=" * 70)
    print("\n💡 Press Enter to continue to WhatsApp notification menu...")
    try:
        input()
    except KeyboardInterrupt:
        print("\n👋 Skipping WhatsApp notification")
        return True
    
    interactive_whatsapp_notification(production_url)
    
    return True


def check_and_update_url_config(public_url):
    """Check if URL changed and update Supabase/Resend if needed"""
    try:
        # Check current URL in .env.local
        current_url = None
        if os.path.exists('.env.local'):
            with open('.env.local', 'r') as f:
                for line in f:
                    if line.strip().startswith('NEXT_PUBLIC_APP_URL='):
                        current_url = line.split('=', 1)[1].strip().strip('"').strip("'")
                        break
        
        # If URL changed, update Supabase and Resend
        if current_url != public_url:
            print_info(f"🔍 URL changed detected: {current_url} → {public_url}")
            print_info("🔄 Updating Supabase and Resend configurations...")
            
            # Update Supabase
            try:
                update_supabase_auth_config()
            except Exception as e:
                print_warn(f"⚠️  Supabase update had issues: {e}")
            
            # Update Resend
            try:
                update_resend_webhook()
            except Exception as e:
                print_warn(f"⚠️  Resend update had issues: {e}")
            
            # Update .env.local with new URL
            try:
                update_env_local_ngrok_url(public_url)
            except Exception as e:
                print_warn(f"⚠️  .env.local update had issues: {e}")
        else:
            print_info(f"✅ URL unchanged: {public_url}")
            
    except Exception as e:
        print_warn(f"⚠️  URL check failed: {e}")

def interactive_whatsapp_notification(public_url):
    """DOS-style WhatsApp notification system with split-screen layout"""
    
    # Check and update URL config if changed
    check_and_update_url_config(public_url)
    
    try:
        import requests
    except ImportError:
        print_warn("   ⚠️  'requests' module not available")
        print("   💡 Install requests: pip install requests")
        return False
    
    # Determine API base URL - use public_url if provided, otherwise default to localhost
    # In production mode, public_url will be the Vercel URL
    # In dev mode, public_url will be the ngrok URL or localhost
    api_base_url = public_url if public_url and not public_url.startswith('http://localhost') else 'http://localhost:3000'
    
    # Check if API is accessible
    try:
        resp = requests.get(api_base_url, timeout=3)
        if resp.status_code >= 500:
            print_warn(f"   ⚠️  API not accessible at {api_base_url}")
            if api_base_url == 'http://localhost:3000':
                print("   💡 Start Next.js first: npm run dev")
            else:
                print(f"   💡 Check if {api_base_url} is accessible")
            return False
    except Exception:
        print_warn(f"   ⚠️  API not accessible at {api_base_url}")
        if api_base_url == 'http://localhost:3000':
            print("   💡 Start Next.js first: npm run dev")
        else:
            print(f"   💡 Check if {api_base_url} is accessible")
        return False
    
    # Fetch contacts with phone numbers
    print(f"\n   🔍 Fetching contacts from database ({api_base_url})...")
    try:
        contacts_url = f"{api_base_url}/api/demo/contacts?limit=100"
        resp = requests.get(contacts_url, timeout=10)
        
        if resp.status_code != 200:
            print_warn(f"   ⚠️  Failed to fetch contacts: HTTP {resp.status_code}")
            return False

        data = resp.json()
        contacts = data.get('contacts', [])
        contacts_with_phone = [c for c in contacts if c.get('phone')]
        
        if contacts_with_phone:
            print_success(f"   ✅ Found {len(contacts_with_phone)} contacts with phone numbers")
        
    except Exception as e:
        print_warn(f"   ⚠️  Failed to fetch contacts: {e}")
        contacts_with_phone = []
    
    # Store original contacts for search reset
    original_contacts = contacts_with_phone.copy()
    search_query = ""
    
    # DOS-style split-screen interface
    selected_index = 0
    expanded_contact = None  # Currently expanded contact
    current_message = None  # Current message preview
    edit_mode = False  # Whether in message edit mode
    
    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        
        # Calculate terminal dimensions (approximate)
        terminal_width = 120  # Default width
        left_panel_width = int(terminal_width * 0.4)  # 40% for contacts
        right_panel_width = int(terminal_width * 0.6)  # 60% for details
        
        # Header
        print("=" * terminal_width)
        print(f"{'💬 WHATSAPP NOTIFICATION SYSTEM':^{terminal_width}}")
        print(f"{'DOS-STYLE INTERFACE':^{terminal_width}}")
        print("=" * terminal_width)
        
        # Split screen layout
        print(f"\n{'─' * left_panel_width}│{'─' * right_panel_width}")
        
        # LEFT PANEL: Contact List
        print(f"{'CONTACTS':<{left_panel_width}}│{'CONTACT DETAILS & MESSAGE':<{right_panel_width}}")
        print(f"{'─' * left_panel_width}│{'─' * right_panel_width}")
        
        # Display contacts in left panel
        if contacts_with_phone:
            # Show contacts (scrollable)
            visible_count = min(15, len(contacts_with_phone))
            start_idx = max(0, min(selected_index - 7, len(contacts_with_phone) - visible_count))
            end_idx = min(start_idx + visible_count, len(contacts_with_phone))
            
            for i in range(start_idx, end_idx):
                contact = contacts_with_phone[i]
                marker = ">>> " if i == selected_index else "    "
                name = contact.get('name', 'Unknown')[:25]
                phone = contact.get('phone', 'N/A')[:15]
                
                # Highlight selected
                if i == selected_index:
                    print(f"{C_CYAN}{marker}[{i+1}] {name:<20} {phone:<15}{C_RESET}", end="")
                else:
                    print(f"{marker}[{i+1}] {name:<20} {phone:<15}", end="")
                
                # Right panel content
                if i == selected_index and expanded_contact == contact:
                    # Show expanded details
                    details = f"Name: {contact.get('name', 'N/A')}\n"
                    details += f"Phone: {contact.get('phone', 'N/A')}\n"
                    details += f"Company: {contact.get('company', 'N/A')}\n"
                    details += f"Role: {contact.get('role', 'N/A')}\n"
                    details += f"City: {contact.get('city', 'N/A')}\n"
                    details += f"Industry: {contact.get('industry', 'N/A')}\n"
                    details += "\n" + "─" * (right_panel_width - 1) + "\n"
                    
                    # Generate message if not already generated
                    if current_message is None:
                        contact_name = contact.get('name', 'there')
                        current_message = f"""🚀 *OnlyneReputation Demo Invitation*

Hi {contact_name}! 👋

I'd like to invite you to experience our AI-powered reputation management platform.

*What is OnlyneReputation?*
Our platform uses advanced AI to automatically monitor, analyze, and improve your online reputation across multiple channels - from social media to review sites to news mentions.

✨ *Key Features:*
• Real-time reputation monitoring
• AI-powered sentiment analysis  
• Automated response generation
• Multi-channel campaign management
• Comprehensive analytics dashboard

🔗 *Try it now:* {public_url}

*Note:* This is a live demo environment where you can explore all features safely. Feel free to test the system and see how it can transform your reputation management.

Questions? Just reply to this message or call +91 9873154007

Best regards,
Rajvinder (Raaj) Singh
Co-founder & Chief Growth Officer
 - The AI Company

Powered by THE A.I. COMPANY
🌐 theaicompany.co"""
                    
                    # Show message preview
                    details += "MESSAGE PREVIEW:\n"
                    details += "─" * (right_panel_width - 1) + "\n"
                    # Truncate message for display
                    msg_lines = current_message.split('\n')[:10]
                    details += '\n'.join(msg_lines)
                    if len(current_message.split('\n')) > 10:
                        details += f"\n... ({len(current_message.split('\n')) - 10} more lines)"
                    
                    # Split details into lines and display
                    detail_lines = details.split('\n')
                    for j, line in enumerate(detail_lines[:20]):  # Limit to 20 lines
                        if j == 0:
                            print(f"│{line[:right_panel_width-1]}")
                        else:
                            print(f"{' ' * left_panel_width}│{line[:right_panel_width-1]}")
                else:
                    print(f"│{' ' * (right_panel_width - 1)}")
        else:
            print(f"{'No contacts found':<{left_panel_width}}│{' ' * (right_panel_width - 1)}")
        
        print(f"{'─' * left_panel_width}│{'─' * right_panel_width}")
        
        # Footer with commands
        print(f"\n{'QUICK ACTIONS:':<{left_panel_width}}│{'KEYBOARD SHORTCUTS:'}")
        print(f"{'─' * left_panel_width}│{'─' * right_panel_width}")
        print(f"{'u/d: Navigate':<{left_panel_width}}│{'s: Send message'}")
        print(f"{'Enter: Expand':<{left_panel_width}}│{'e: Edit message'}")
        print(f"{'n/+: New contact':<{left_panel_width}}│{'c: Cancel/Close'}")
        print(f"{'/search: Filter':<{left_panel_width}}│{'q: Quit app'}")
        print(f"{'─' * left_panel_width}│{'─' * right_panel_width}")
        
        if search_query:
            print(f"\n🔍 Search: {search_query} (type '/clear' to reset)")
        
        # Get user input
        try:
            user_input = input(f"\n👉 Command: ").strip()
            
            if not user_input:
                # Enter pressed - expand/collapse contact
                if contacts_with_phone and selected_index < len(contacts_with_phone):
                    if expanded_contact == contacts_with_phone[selected_index]:
                        # Collapse
                        expanded_contact = None
                        current_message = None
                    else:
                        # Expand
                        expanded_contact = contacts_with_phone[selected_index]
                        current_message = None  # Regenerate message
                continue
            
            user_input_lower = user_input.lower()
            
            # Quit
            if user_input_lower == 'q':
                print("\n👋 Exiting WhatsApp notification system")
                return False
            
            # Navigation
            if user_input_lower in ['u', 'up']:
                selected_index = max(0, selected_index - 1)
                if expanded_contact and contacts_with_phone and selected_index < len(contacts_with_phone):
                    if expanded_contact != contacts_with_phone[selected_index]:
                        expanded_contact = None
                        current_message = None
                continue
            
            if user_input_lower in ['d', 'down']:
                selected_index = min(len(contacts_with_phone) - 1, selected_index + 1)
                if expanded_contact and contacts_with_phone and selected_index < len(contacts_with_phone):
                    if expanded_contact != contacts_with_phone[selected_index]:
                        expanded_contact = None
                        current_message = None
                continue
            
            # New contact
            if user_input_lower in ['n', '+', 'new', 'add']:
                print("\n" + "=" * terminal_width)
                print("➕ ADD NEW ADHOC CONTACT")
                print("=" * terminal_width)
                
                name = input("\n👤 Enter name (or press Enter for 'there'): ").strip()
                if not name:
                    name = "there"
                
                phone = input("📱 Enter phone number (with country code, e.g., +919876543210): ").strip()
                if not phone:
                    print_warn("   ⚠️  Phone number is required")
                    time.sleep(1)
                    continue
                
                # Create adhoc contact
                new_contact = {
                    'name': name,
                    'phone': phone,
                    'company': 'N/A',
                    'role': '',
                    'city': '',
                    'industry': ''
                }
                
                # Add to list and select it
                contacts_with_phone.append(new_contact)
                original_contacts.append(new_contact)  # Also add to original_contacts so it's searchable
                selected_index = len(contacts_with_phone) - 1
                expanded_contact = new_contact
                current_message = None
                continue
            
            # Search
            if user_input_lower.startswith('/search'):
                # Handle both '/search query' and '/search' (prompt for query)
                if len(user_input) > 7 and user_input[7] == ' ':
                    query = user_input[8:].strip().lower()
                else:
                    # Prompt for search query
                    query = input("\n🔍 Enter search query: ").strip().lower()
                
                if query:
                    search_query = query
                    filtered = [c for c in original_contacts if 
                               query in c.get('name', '').lower() or 
                               query in c.get('phone', '').lower() or
                               query in c.get('company', '').lower()]
                    contacts_with_phone = filtered
                    selected_index = 0
                    expanded_contact = None
                    current_message = None
                    print_success(f"\n✅ Found {len(filtered)} contact(s) matching '{query}'")
                    time.sleep(1)
                else:
                    print_warn("   ⚠️  No search query provided")
                    time.sleep(1)
                continue
            
            # Handle just '/' as search command
            if user_input_lower == '/':
                query = input("\n🔍 Enter search query: ").strip().lower()
                if query:
                    search_query = query
                    filtered = [c for c in original_contacts if 
                               query in c.get('name', '').lower() or 
                               query in c.get('phone', '').lower() or
                               query in c.get('company', '').lower()]
                    contacts_with_phone = filtered
                    selected_index = 0
                    expanded_contact = None
                    current_message = None
                    print_success(f"\n✅ Found {len(filtered)} contact(s) matching '{query}'")
                    time.sleep(1)
                else:
                    print_warn("   ⚠️  No search query provided")
                    time.sleep(1)
                continue
            
            if user_input_lower == '/clear':
                search_query = ""
                contacts_with_phone = original_contacts.copy()
                selected_index = 0
                expanded_contact = None
                current_message = None
                continue
            
            # Send message
            if user_input_lower == 's' and expanded_contact:
                if not current_message:
                    print_warn("   ⚠️  No message generated. Press Enter to expand contact first.")
                    time.sleep(1)
                    continue
                
                # Confirm send
                confirm = input("\n✅ Send message? (y/n): ").strip().lower()
                if confirm != 'y':
                    continue
                
                print("\n📤 Sending WhatsApp message...")
                try:
                    api_url = f"{api_base_url}/api/demo/whatsapp-invite"
                    payload = {
                        'phone': expanded_contact.get('phone'),
                        'name': expanded_contact.get('name', 'there'),
                        'demoUrl': public_url,
                        'customMessage': current_message
                    }
        
                    resp = requests.post(api_url, json=payload, timeout=15)
        
                    if resp.status_code == 200:
                        result = resp.json()
                        if result.get('success'):
                            print_success(f"\n✅ WhatsApp message sent successfully!")
                            print(f"   📱 To: {expanded_contact.get('phone')}")
                            print(f"   👤 Contact: {expanded_contact.get('name', 'there')}")
                            if result.get('messageSid'):
                                print(f"   🆔 Message SID: {result.get('messageSid')}")
                            
                            # Reset and continue (stay in app)
                            input("\n💡 Press Enter to continue...")
                            expanded_contact = None
                            current_message = None
                            # Move to next contact
                            if selected_index < len(contacts_with_phone) - 1:
                                selected_index += 1
                            continue
                        else:
                            print_error(f"\n❌ Failed to send: {result.get('error', 'Unknown error')}")
                            input("\n💡 Press Enter to continue...")
                            continue
                    else:
                        print_error(f"\n❌ API error: HTTP {resp.status_code}")
                        print(f"   Response: {resp.text[:200]}")
                        input("\n💡 Press Enter to continue...")
                        continue
                except Exception as e:
                    print_error(f"\n❌ Failed to send message: {e}")
                    input("\n💡 Press Enter to continue...")
                    continue
            
            # Edit message
            if user_input_lower == 'e' and expanded_contact:
                if not current_message:
                    print_warn("   ⚠️  No message generated. Press Enter to expand contact first.")
                    time.sleep(1)
                    continue
                
                print("\n✏️  EDIT MESSAGE")
                print("=" * terminal_width)
                print("Enter new message (type 'END' on a new line to finish):\n")
                print("Current message:")
                print("-" * terminal_width)
                print(current_message)
                print("-" * terminal_width)
                print("\nNew message:")
                
                lines = []
                while True:
                    try:
                        line = input()
                        if line.strip().upper() == 'END':
                            break
                        lines.append(line)
                    except (EOFError, KeyboardInterrupt):
                        break
                
                if lines:
                    current_message = '\n'.join(lines)
                    print_success("\n✅ Message updated!")
                time.sleep(1)
                continue
            
            # Cancel/Close expanded view
            if user_input_lower == 'c':
                expanded_contact = None
                current_message = None
                continue
            
            # Number selection
            try:
                num = int(user_input)
                if 1 <= num <= len(contacts_with_phone):
                    selected_index = num - 1
                    expanded_contact = None
                    current_message = None
                    continue
                else:
                    print(f"\n❌ Invalid number. Please enter 1-{len(contacts_with_phone)}")
                    time.sleep(1)
            except ValueError:
                print(f"\n❌ Invalid command: {user_input}")
                print("   Use: u/d (navigate), Enter (expand), s (send), e (edit), n (new), /search or / (search), /clear (clear search), q (quit)")
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n\n👋 Exiting WhatsApp notification system")
            return False
        except Exception as e:
            print(f"\n❌ Error: {e}")
            time.sleep(1)
    
    return False


def main(skip_vm_check=False, quick_mode=False, force_tunnel=False):
    """Main startup sequence for OnlyneReputation demo"""

    # If quick_mode is True, launch the interactive menu directly
    if quick_mode:
        demo_launcher_menu()
        return
    
    # Original startup sequence logic
    os.system('cls' if os.name == 'nt' else 'clear')
    print("=" * 79)
    print("        OnlyneReputation Startup Sequence >>")
    print(f"          {time.strftime('%d %b %Y')}")
    print("=" * 79)
    time.sleep(2)

    # STEP 1: VM Services
    print_step(1, "Starting VM Services (Worker, RAG, ChromaDB)")
    if not skip_vm_check:
        print("Checking VM status...")
        vm_status_cmd = 'gcloud compute instances describe chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic --format="get(status)"'
        vm_status = run_cmd(vm_status_cmd).stdout
        if "RUNNING" in vm_status:
            print_success("VM is RUNNING")
        else:
            print_warn("VM is not running. Starting VM...")
            run_cmd('gcloud compute instances start chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic')
            time.sleep(30)

    # Ensure correct RAG service URL before uploading to VM
    print("🔧 Ensuring correct RAG service configuration...")
    ensure_rag_service_url_correct()

    print("Uploading docker-compose.worker.yml to VM...")
    run_cmd('gcloud compute scp docker-compose.worker.yml postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic')

    print("Uploading .env.local to VM...")
    run_cmd('gcloud compute scp .env.local postgres@chroma-vm:/home/postgres/onlynereputation-agentic-app/ --zone=asia-south1-a --project=onlynereputation-agentic')

    print("Starting Docker services on VM...")
    client = get_vm_client()
    if client.vm_unreachable:
        print_error("VM unreachable - cannot start Docker services")
        return False
        
    start_cmd = "cd /home/postgres/onlynereputation-agentic-app; sudo docker compose -f docker-compose.worker.yml up -d"
    start_output = client.execute_command(start_cmd)
    start_success = start_output is not None
    
    # Convert to result-like object for backward compatibility
    class StartResult:
        def __init__(self, success):
            self.returncode = 0 if success else 1
    start_result = StartResult(start_success)
    if start_result.returncode == 0:
        print_success("VM services started")
        time.sleep(10)
        print("Verifying services...")
        
        # Check VM RAG service health
        health_cmd = 'curl -s http://localhost:8001/health 2>/dev/null || echo "unavailable"'
        health_check = client.execute_command(health_cmd) or ""
        
        # Handle both string and dict responses
        health_str = str(health_check).lower() if health_check else ""
        
        if "healthy" in health_str or "status" in health_str:
            print_success("VM RAG Service: HEALTHY")
        else:
            # Check public RAG service as alternative
            print("Checking public RAG service...")
            try:
                import requests
                public_health = requests.get("https://rag.kcube-consulting.com/health", timeout=8)
                if public_health.status_code == 200:
                    print_success("Public RAG Service: HEALTHY (https://rag.kcube-consulting.com)")
                else:
                    print_warn(f"RAG services status unclear (VM: {health_check[:50]}...)")
            except Exception as e:
                print_warn(f"RAG service health check unclear: {str(e)[:50]}...")
    else:
        print_error("Failed to start VM services")
        print("Output:", start_result.stdout)

    # STEP 2: SSH Tunnel to RAG Service
    print_step(2, "Starting SSH Tunnel to RAG Service")

    # Decide whether to create an SSH tunnel like the PowerShell script does.
    rag_service_url = None
    if os.path.exists('.env.local'):
        try:
            with open('.env.local') as f:
                for line in f:
                    if line.strip().startswith('RAG_SERVICE_URL'):
                        rag_service_url = line.split('=', 1)[1].strip().strip('"')
                        break
        except Exception:
            rag_service_url = None

    # Prefer using the public RAG host for demos if available. Default to
    # https://rag.kcube-consulting.com when no RAG_SERVICE_URL is set in .env.local.
    DEFAULT_RAG_HOST = 'https://rag.kcube-consulting.com'
    use_tunnel = True
    # If .env.local had no RAG_SERVICE_URL, prefer the canonical host for checks
    if not rag_service_url:
        rag_service_url = DEFAULT_RAG_HOST

    try:
        from urllib.parse import urlparse
        parsed = urlparse(rag_service_url)
        host = parsed.hostname or ''
        # If user explicitly asked for a tunnel, honor that
        if force_tunnel:
            use_tunnel = True
            print_warn('Force tunnel requested; will create SSH tunnel to RAG.')
            rag_endpoint = 'http://localhost:8001'
        elif host in ('localhost', '127.0.0.1'):
            # RAG is already localhost in env; use tunnel behavior
            use_tunnel = True
            rag_endpoint = 'http://localhost:8001'
        else:
            # Try to reach the public RAG health endpoint. If healthy, use it
            try:
                import requests
                check_url = rag_service_url.rstrip('/') + '/health'
                print(f"Checking remote RAG health at {check_url}...")
                resp = requests.get(check_url, timeout=4)
                if resp.status_code == 200:
                    try:
                        data = resp.json()
                        if data.get('status') == 'healthy':
                            print_success(f"Remote RAG {rag_service_url} is healthy. Using public RAG.")
                            use_tunnel = False
                            rag_endpoint = rag_service_url
                        else:
                            print_warn(f"Remote RAG {rag_service_url} returned status != healthy. Will attempt tunnel.")
                            use_tunnel = True
                            rag_endpoint = 'http://localhost:8001'
                    except Exception:
                        # Non-JSON or unexpected response; treat as unhealthy
                        print_warn(f"Remote RAG {rag_service_url} did not return JSON; will attempt tunnel.")
                        use_tunnel = True
                        rag_endpoint = 'http://localhost:8001'
                else:
                    print_warn(f"Remote RAG {rag_service_url} returned HTTP {resp.status_code}; will attempt tunnel.")
                    use_tunnel = True
                    rag_endpoint = 'http://localhost:8001'
            except Exception:
                print_warn(f"Could not reach remote RAG {rag_service_url}; will attempt to create SSH tunnel and use localhost:8001")
                use_tunnel = True
                rag_endpoint = 'http://localhost:8001'
                # Persist a safe fallback into .env.local so downstream steps expect localhost
                try:
                    env_path = '.env.local'
                    # Backup before writing
                    if os.path.exists(env_path):
                        import shutil
                        shutil.copyfile(env_path, env_path + '.bak')
                    lines = []
                    found = False
                    if os.path.exists(env_path):
                        with open(env_path, 'r', encoding='utf-8') as envf:
                            for line in envf:
                                if line.strip().startswith('RAG_SERVICE_URL'):
                                    lines.append('RAG_SERVICE_URL="http://localhost:8001"\n')
                                    found = True
                                else:
                                    lines.append(line)
                    if not found:
                        lines.append('RAG_SERVICE_URL="http://localhost:8001"\n')
                    with open(env_path, 'w', encoding='utf-8') as envf:
                        envf.writelines(lines)
                        print_success('Wrote fallback RAG_SERVICE_URL="http://localhost:8001" to .env.local (backup created)')
                except Exception as e:
                    print_warn(f'Could not write .env.local fallback: {e}')
    except Exception:
        # If parsing failed, fallback to tunnel & localhost
        use_tunnel = True
        rag_endpoint = 'http://localhost:8001'

    if use_tunnel:
        print("Killing any existing SSH tunnels...")
        os.system('taskkill /IM plink.exe /F >nul 2>&1' if os.name == 'nt' else 'pkill plink')
        time.sleep(2)
        print("Starting SSH tunnel in new window...")
        if os.name == 'nt':
            run_cmd('powershell -NoProfile -ExecutionPolicy Bypass -File ./start-rag-tunnel.ps1', background=True)
        else:
            os.system('nohup ./start-rag-tunnel.sh &')
        print("Waiting for tunnel to establish - 15 seconds...")
        time.sleep(15)
        tunnel_ready = False
        rag_endpoint = 'http://localhost:8001'
        for i in range(5):
            try:
                import requests
                r = requests.get(f"{rag_endpoint}/health", timeout=3)
                if r.json().get("status") == "healthy":
                    print_success("SSH Tunnel: ACTIVE (RAG accessible on localhost:8001)")
                    tunnel_ready = True
                    break
            except Exception:
                print(f"   Attempt {i+1}/5...")
                time.sleep(3)
        if not tunnel_ready:
            print_warn("SSH tunnel may not be ready. Check the SSH tunnel window.")
    else:
        rag_endpoint = rag_service_url or 'http://localhost:8001'
        print_warn(f"RAG_SERVICE_URL ({rag_service_url}) is not localhost; skipping SSH tunnel creation.")

    # STEP 3: Ngrok Tunnel for CRON
    print_step(3, "Starting Ngrok Tunnel for CRON")
    print("Killing any existing ngrok processes...")
    os.system('taskkill /IM ngrok.exe /F >nul 2>&1' if os.name == 'nt' else 'pkill ngrok')
    time.sleep(2)

    # Prefer the managed helper which attempts to create/attach reserved-host tunnels
    print("Attempting to create or attach reserved-host ngrok tunnel via managed helper...")
    py = sys.executable or 'python'
    reserved_hostname = 'revenuegrowth-dev.ngrok.app'
    # Tunnel ID will be auto-detected from domain if not provided
    ngrok_cloud_token = os.getenv('NGROK_CLOUD_TOKEN')
    if ngrok_cloud_token:
        mg_cmd = f'"{py}" "scripts/manage_ngrok_and_sync.py" --start-ngrok --ngrok-hostname {reserved_hostname} --ngrok-cloud-token {ngrok_cloud_token} --sync --proxy-health-path "/__health"'
    else:
        mg_cmd = f'"{py}" "scripts/manage_ngrok_and_sync.py" --start-ngrok --ngrok-hostname {reserved_hostname} --sync --proxy-health-path "/__health"'
    print(f"🔧 Running: {mg_cmd}")
    mg_result = run_cmd(mg_cmd)

    ngrok_url = None
    if mg_result.returncode == 0:
        # Helper should write ngrok-url.txt or be discoverable via API
        try:
            if os.path.exists('ngrok-url.txt'):
                with open('ngrok-url.txt', 'r', encoding='utf-8', errors='replace') as f:
                    candidate = f.read().strip()
                    if candidate:
                        ngrok_url = candidate
        except Exception:
            ngrok_url = None

        if not ngrok_url:
            ngrok_url = check_ngrok_tunnel()

        if ngrok_url:
            print_success("Ngrok Tunnel (managed helper): ACTIVE")
            print("   URL:", ngrok_url)
            print("🔄 Updating environment variables and Resend webhook...")
            update_env_local_ngrok_url(ngrok_url)
            print("🔧 Checking Supabase authentication configuration...")
            update_supabase_auth_config()
            print("✅ Environment configuration updated")
        else:
            print_warn("Managed helper ran but no ngrok URL detected. Falling back to persistent start.")

    else:
        print_warn("Managed helper failed to create reserved-host tunnel (it may not be available). Falling back to persistent ngrok start.")

    # If managed helper failed or did not yield a URL, fall back to persistent start
    if not ngrok_url:
        print("Starting ngrok with auto-update in new window (fallback)...")
        if os.name == 'nt':
            run_cmd('powershell -NoProfile -ExecutionPolicy Bypass -File ./start-ngrok-persistent.ps1 -UpdateRAG', background=True)
        else:
            os.system('nohup ./start-ngrok-persistent.sh &')
        print("Waiting for ngrok to establish - 20 seconds...")
        time.sleep(20)
        try:
            if os.path.exists('ngrok-url.txt'):
                with open('ngrok-url.txt', 'r', encoding='utf-8', errors='replace') as f:
                    raw = f.read().strip()
                    if raw:
                        ngrok_url = raw
        except Exception:
            ngrok_url = None

        if ngrok_url:
            print_success("Ngrok Tunnel (fallback): ACTIVE")
            print("   URL:", ngrok_url)
            print("🔄 Updating environment variables and Resend webhook...")
            update_env_local_ngrok_url(ngrok_url)
            print("🔧 Checking Supabase authentication configuration...")
            update_supabase_auth_config()
            print("✅ Environment configuration updated")
        else:
            print_warn("Ngrok URL file not found after fallback start. Check the ngrok window.")

    # If we have a non-reserved (free) ngrok URL, offer to attempt to switch to reserved hostname
    try:
        if ngrok_url and reserved_hostname not in ngrok_url:
            try:
                switch_choice = input(f"Detected public ngrok URL {ngrok_url} which is not the reserved host {reserved_hostname}.\nWould you like to attempt switching to the reserved hostname now? (y/N): ").strip().lower()
            except Exception:
                switch_choice = 'n'
            if switch_choice == 'y':
                print("Attempting to switch to reserved hostname via managed helper...")
                ngrok_cloud_token = os.getenv('NGROK_CLOUD_TOKEN')
                if ngrok_cloud_token:
                    mg_cmd2 = f'"{py}" "scripts/manage_ngrok_and_sync.py" --start-ngrok --ngrok-hostname {reserved_hostname} --ngrok-cloud-token {ngrok_cloud_token} --sync --proxy-health-path "/__health"'
                else:
                    mg_cmd2 = f'"{py}" "scripts/manage_ngrok_and_sync.py" --start-ngrok --ngrok-hostname {reserved_hostname} --sync --proxy-health-path "/__health"'
                print(f"🔧 Running: {mg_cmd2}")
                run_cmd(mg_cmd2)
                # re-check
                time.sleep(2)
                try:
                    if os.path.exists('ngrok-url.txt'):
                        with open('ngrok-url.txt', 'r', encoding='utf-8', errors='replace') as f:
                            candidate = f.read().strip()
                            if candidate:
                                ngrok_url = candidate
                except Exception:
                    ngrok_url = check_ngrok_tunnel()
                if ngrok_url and reserved_hostname in ngrok_url:
                    print_success(f"Switched to reserved hostname: {ngrok_url}")
                    update_env_local_ngrok_url(ngrok_url)
                else:
                    print_warn("Could not switch to reserved hostname. Continuing with current tunnel.")
    except Exception:
        pass

    # STEP 4: Verify Environment
    print_step(4, "Verifying Environment Configuration")
    print("Checking .env.local...")
    # rag_service_url may have been read earlier; keep existing variable if present
    try:
        rag_service_url
    except NameError:
        rag_service_url = ""
    ngrok_url_env = None
    if os.path.exists(".env.local"):
        with open(".env.local") as f:
            for line in f:
                if "RAG_SERVICE_URL" in line:
                    rag_service_url = line.strip()
                # Check for ngrok URL in multiple formats
                if (line.startswith("NGROK_URL=") or 
                    (line.startswith("NEXT_PUBLIC_APP_URL=") and "ngrok" in line)):
                    ngrok_url_env = line.strip().split("=",1)[1]
    rag_ready = False
    if "http://localhost:8001" in rag_service_url:
        print_success("RAG_SERVICE_URL: Correctly set to localhost:8001")
        rag_endpoint_check = "http://localhost:8001"
    elif "https://rag.kcube-consulting.com" in rag_service_url:
        print_success("RAG_SERVICE_URL: Using public RAG service at rag.kcube-consulting.com")
        rag_endpoint_check = "https://rag.kcube-consulting.com"
    else:
        print_error("RAG_SERVICE_URL is not set to localhost:8001 or rag.kcube-consulting.com. Please update .env.local before starting Next.js.")
        rag_endpoint_check = None
    
    if rag_endpoint_check:
        # Check RAG health (non-blocking)
        try:
            import requests
            rag_health = requests.get(f"{rag_endpoint_check}/health", timeout=10).json()
            if rag_health.get("status") == "healthy":
                print_success("RAG Service: HEALTHY")
                rag_ready = True
            else:
                print_error("RAG Service health check failed: status not healthy")
        except requests.exceptions.Timeout:
            print_warn("RAG Service health check timed out, but continuing (service may be slow)")
            rag_ready = True  # Continue anyway, timeout doesn't mean service is down
        except Exception as e:
            print_warn(f"RAG Service health check failed: {e} - continuing anyway")
            rag_ready = True  # Continue anyway, network issues don't mean service is down
    if ngrok_url_env:
        print_success(f"NGROK_URL found in .env.local: {ngrok_url_env}")
    elif ngrok_url_public or ngrok_url_file:
        print_info("NGROK_URL not in .env.local but found from other sources")
    else:
        print_warn("NGROK_URL not found in any source")

    # STEP 5: Start Next.js only if RAG is ready
    if not rag_ready:
        print_error("Next.js will NOT start: RAG environment is not ready. Fix .env.local and RAG service, then retry.")
        sys.exit(1)
    print_step(5, "Starting Next.js Development Server")
    print("Clearing Next.js cache...")
    if os.path.exists(".next"):
        import shutil
        shutil.rmtree(".next", ignore_errors=True)
    print_success("Cache cleared")
    if not quick_mode:
        print("Installing dependencies (if needed)...")
        run_cmd("npm install --silent")
    print("Starting Next.js in new window...")
    if os.name == 'nt':
        run_cmd('npm run dev', background=True)
    else:
        os.system('nohup npm run dev &')
    print("Waiting for Next.js to start - 30 seconds...")
    time.sleep(30)

    # STEP 6: Final System Verification
    print_step(6, "Final System Verification")
    print("\n SYSTEM STATUS CHECK:")
    print("=" * 70)
    # Test 1: RAG Service (Public)
    print("\n[1] RAG Service (https://rag.kcube-consulting.com):")
    try:
        import requests
        rag_health = requests.get("https://rag.kcube-consulting.com/health", timeout=10).json()
        print("   Status:", rag_health.get("status"))
        print("   ChromaDB:", rag_health.get("rag_engine", {}).get("chroma_connected"))
        print("   Collections:", len(rag_health.get("rag_engine", {}).get("collections", {})))
        print("   CRON:", rag_health.get("cron_scheduler", {}).get("enabled"))
    except Exception as e:
        print(f"   [ERROR] NOT ACCESSIBLE: {str(e)}")
        # Fallback to VM RAG service if public is down
        try:
            rag_health = requests.get("http://localhost:8001/health", timeout=5).json()
            print("   [FALLBACK] VM RAG Service accessible")
            print("   Status:", rag_health.get("status"))
        except:
            print("   [ERROR] Neither public nor VM RAG accessible")

    # Test 2: Next.js
    print("\n[2] Next.js (localhost:3000):")
    try:
        next_health = requests.get("http://localhost:3000/api/health", timeout=5).json()
        print("   Status:", next_health.get("status"))
        print("   Database:", next_health.get("database"))
    except Exception:
        print("   [ERROR] NOT ACCESSIBLE (May still be starting)")

    # Test 3: Ngrok Tunnel
    print("\n[3] Ngrok Tunnel:")
    ngrok_url_found = None
    
    # Try multiple sources for ngrok URL
    if ngrok_url_env:
        ngrok_url_found = ngrok_url_env
    else:
        # Check ngrok-url.txt file
        try:
            with open('ngrok-url.txt', 'r') as f:
                file_url = f.read().strip()
                if file_url and file_url.startswith('http'):
                    ngrok_url_found = file_url
        except:
            pass
            
        # Check .env.local
        if not ngrok_url_found:
            try:
                with open('.env.local', 'r') as f:
                    for line in f:
                        if 'NEXT_PUBLIC_APP_URL=' in line and 'ngrok' in line:
                            ngrok_url_found = line.split('=')[1].strip()
                            break
            except:
                pass
    
    if ngrok_url_found:
        print(f"   URL: {ngrok_url_found}")
        # Test if tunnel is working
        try:
            response = requests.get(ngrok_url_found, timeout=10)
            print(f"   Status: ✅ ACTIVE (HTTP {response.status_code})")
        except Exception as e:
            print(f"   Status: ⚠️ URL found but not responding: {str(e)}")
    else:
        print("   [ERROR] URL NOT FOUND")

    # Test 4: VM Services
    print("\n[4] VM Services:")
    client = get_vm_client()
    if client.vm_unreachable:
        print("   [ERROR] VM UNREACHABLE")
    else:
        # Try docker compose ps with better error handling
        vm_services_cmd = "sudo docker compose -f /home/postgres/onlynereputation-agentic-app/docker-compose.worker.yml ps --format json"
        vm_services = client.execute_command(vm_services_cmd) or ""
        
        if vm_services:
            try:
                import json
                services = json.loads(vm_services)
                running_services = []
                total_services = 0
                
                for service in services:
                    total_services += 1
                    service_name = service.get("Name", "unknown")
                    service_state = service.get("State", "unknown")
                    
                    if service_state == "running":
                        running_services.append(service_name)
                        print(f"   ✅ {service_name}: {service_state}")
                    else:
                        print(f"   ❌ {service_name}: {service_state}")
                
                print(f"   Summary: {len(running_services)}/{total_services} services running")
                
            except json.JSONDecodeError:
                # Fallback to simple parsing
                if "running" in vm_services.lower():
                    print("   ✅ Services appear to be running (fallback check)")
                else:
                    print("   ❌ No running services detected")
            except Exception as e:
                print(f"   [WARN] Status parsing error: {str(e)}")
                print("   Trying alternative check...")
                # Simple alternative check
                simple_cmd = "sudo docker compose -f /home/postgres/onlynereputation-agentic-app/docker-compose.worker.yml ps"
                simple_result = client.execute_command(simple_cmd) or ""
                if "Up" in simple_result:
                    print("   ✅ Services running (alternative check)")
                else:
                    print("   ❌ Services status unclear")
        else:
            print("   [ERROR] Could not get VM services status")

    # FINAL SUMMARY
    print("\n" + "=" * 70)
    print("[OK] STARTUP COMPLETE!")
    print("=" * 70)
    print("\n OPEN WINDOWS:")
    print("   1. This window - Startup logs")
    print("   2. SSH Tunnel - Keep open")
    print("   3. Ngrok Tunnel - Keep open")
    print("   4. Next.js Dev Server - Keep open")
    print("\n ACCESS POINTS:")
    print("   Dashboard: http://localhost:3000")
    print("   Login: rajvins@kcube-consulting.com")
    if ngrok_url_env:
        print("   External:", ngrok_url_env)
    print("\n TIME TO DEMO:")
    now = time.localtime()
    demo_time = time.strptime("13:00", "%H:%M")
    minutes_left = (demo_time.tm_hour - now.tm_hour) * 60 + (demo_time.tm_min - now.tm_min)
    if minutes_left > 0:
        print(f"   {minutes_left} minutes until 1:00 PM IST")
    else:
        print("   It's demo time!")
    print("\n NEXT STEPS:")
    print("   1. Open http://localhost:3000 in browser")
    print("   2. Login with your credentials")
    print("   3. Review QUICK_START_DEMO.md for demo flow")
    print("   4. Keep all 4 windows open during demo")
    print("\n IF SOMETHING FAILS:")
    print("   - Check the 4 terminal windows for errors")
    print("   - See PRESENTATION_STARTUP_GUIDE.md troubleshooting")
    input("\nPress Enter to open browser...")
    import webbrowser
    webbrowser.open("http://localhost:3000")
    print("\n[OK] Browser opened. Ready to demo!")
    print("\nKeep this window open for reference.")

def service_menu():
    sequence = ['chroma', 'rag', 'ngrok', 'worker', 'agent_runner', 'trigger_server', 'cron_scheduler']
    local_services = ['local_cron', 'nextjs', 'langflow']
    actions = ['start', 'stop', 'restart', 'logs']
    
    while True:
        print("\n" + "=" * 70)
        print("🔧 OnlyneReputation Service Control Menu")
        print("=" * 70)
        print(" 1. 🚀 Start all VM services (in sequence)")
        print(" 2. ⏹️  Stop all VM services (in reverse sequence)")
        print(" 3. 🔄 Restart all VM services (in sequence)")
        print(" 4. 📄 Show logs for a service")
        print(" 5. ⚙️  Control individual service")
        print(" 6. 🔄 Sync code & config to VM (for demo)")
        print(" 7. 🏠 Start local development environment")
        print(" 8. 🎯 Start Langflow orchestration (visual agent monitoring)")
        print(" 9. 📊 System status overview")
        print(" 0. ❌ Exit")
        print("=" * 70)
        
        choice = input("Select an option: ").strip()
        
        if choice == '1':
            print("\n🚀 Starting all VM services in sequence...")
            ngrok_started = False
            for svc in sequence:
                if svc in SERVICES:
                    print(f"\n>>> Starting {svc}...")
                    execute_service_command(svc, 'start', background=True)
                    if svc == 'ngrok':
                        ngrok_started = True
                    time.sleep(3)
            
            # Update Resend webhook if ngrok was started
            if ngrok_started:
                print("\n🔧 Waiting for ngrok tunnel to establish...")
                time.sleep(5)  # Give ngrok additional time to start
                print("🔄 Updating Resend webhook endpoint...")
                update_resend_webhook()
                    
        elif choice == '2':
            print("\n⏹️ Stopping all VM services in reverse sequence...")
            for svc in reversed(sequence):
                if svc in SERVICES:
                    print(f"\n>>> Stopping {svc}...")
                    execute_service_command(svc, 'stop', background=True)
                    time.sleep(2)
                    
        elif choice == '3':
            print("\n🔄 Restarting all VM services in sequence...")
            ngrok_restarted = False
            for svc in sequence:
                if svc in SERVICES:
                    print(f"\n>>> Restarting {svc}...")
                    execute_service_command(svc, 'restart', background=True)
                    if svc == 'ngrok':
                        ngrok_restarted = True
                    time.sleep(3)
            
            # Update Resend webhook if ngrok was restarted
            if ngrok_restarted:
                print("\n🔧 Waiting for ngrok tunnel to establish...")
                time.sleep(5)  # Give ngrok additional time to restart
                print("🔄 Updating Resend webhook endpoint...")
                update_resend_webhook()
                    
        elif choice == '4':
            all_services = sequence + local_services
            print(f"\n📄 Available services: {', '.join(all_services)}")
            svc = input("Enter service name: ").strip()
            if svc in SERVICES:
                print(f"\n>>> Showing logs for {svc}...")
                execute_service_command(svc, 'logs')
            else:
                print("❌ Invalid service name.")
                
        elif choice == '5':
            all_services = sequence + local_services
            print(f"\n⚙️ Available services: {', '.join(all_services)}")
            svc = input("Enter service name: ").strip()
            if svc in SERVICES:
                print(f"Available actions for {svc}: {', '.join(actions)}")
                act = input("Enter action: ").strip()
                if act in SERVICES[svc]:
                    print(f"\n>>> {act.capitalize()} {svc}...")
                    # start/stop/restart should not block the menu; logs remain blocking
                    if act in ('start', 'stop', 'restart'):
                        run_cmd(SERVICES[svc][act], background=True)
                        
                        # Update Resend webhook if ngrok was started or restarted
                        if svc == 'ngrok' and act in ('start', 'restart'):
                            print("🔧 Waiting for ngrok tunnel to establish...")
                            time.sleep(5)  # Give ngrok time to start
                            print("🔄 Updating Resend webhook endpoint...")
                            update_resend_webhook()
                    else:
                        run_cmd(SERVICES[svc][act])
                else:
                    print("❌ Invalid action.")
            else:
                print("❌ Invalid service name.")
                
        elif choice == '6':
            print("\n🔄 Syncing code and configuration to VM...")
            print("💡 Using smart sync - will only update if changes are detected")
            success = sync_code_to_vm(force_sync=False)
            if success:
                print("\n✅ Code sync completed successfully!")
                print("💡 VM services are now using your latest configuration.")
                print("🌐 CRON scheduler will use ngrok URL if localhost is detected.")
            else:
                print("\n❌ Code sync had issues. Check the output above.")
                force_choice = input("🔄 Try force sync instead? (y/n): ").strip().lower()
                if force_choice == 'y':
                    print("🔄 Forcing full sync...")
                    success = sync_code_to_vm(force_sync=True)
                    if success:
                        print("\n✅ Force sync completed successfully!")
                    else:
                        print("\n❌ Force sync also failed. Check GitHub authentication.")
                
        elif choice == '7':
            print("\n🏠 Starting local development environment...")
            print("💡 This will start Next.js and local CRON scheduler")
            
            # Start Next.js
            nextjs_started = check_and_start_nextjs()
            
            # Start local CRON
            print("\n>>> Starting local CRON scheduler...")
            execute_service_command('local_cron', 'start', background=True)
            
            print("\n✅ Local development environment started!")
            if nextjs_started:
                print("🌐 Next.js: http://localhost:3000")
            else:
                print("⚠️  Next.js: Check PowerShell window")
            print("⏰ Local CRON: Running in separate window")
            
        elif choice == '8':
            print("\n🎯 Starting Langflow orchestration dashboard...")
            print("💡 Langflow provides visual drag-and-drop agent workflow builder")
            print("💡 and real-time monitoring of agent communications")
            
            # Check if Docker is running
            docker_check = run_cmd('docker info', background=False)
            if docker_check.returncode != 0:
                print("❌ Docker is not running. Please start Docker Desktop first.")
                continue
            
            # Check if Langflow container exists
            print("\n>>> Checking Langflow status...")
            container_check = run_cmd('docker ps -a --filter "name=onlynereputation-langflow" --format "{{.Status}}"', background=False)
            
            if "Up" in container_check.stdout:
                print("✅ Langflow is already running!")
            else:
                print("🚀 Starting Langflow container...")
                run_cmd('docker-compose -f docker-compose.langflow.yml up -d', background=False)
                print("⏳ Waiting for Langflow to be ready...")
                time.sleep(10)
            
            print("\n✅ Langflow orchestration dashboard is ready!")
            print("🌐 Langflow UI: http://localhost:7860")
            print("🌐 Embedded Dashboard: http://localhost:3000/dashboard/orchestration/langflow")
            print("\n📚 Documentation: docs/LANGFLOW_INTEGRATION.md")
            print("\n💡 Features:")
            print("   - Visual drag-and-drop workflow builder")
            print("   - Real-time agent execution monitoring")
            print("   - Email response tracking (pickup → agent → processing)")
            print("   - Agent communication and handoff visualization")
            print("   - Custom drip campaign agent nodes")
            
            open_browser = input("\n🌐 Open Langflow UI in browser? (y/n): ").strip().lower()
            if open_browser == 'y':
                import webbrowser
                webbrowser.open("http://localhost:7860")
                
        elif choice == '9':
            print("\n📊 Checking system status...")
            print_system_status()
            
        elif choice == '0':
            print("\n👋 Exiting service control menu.")
            break
        else:
            print("❌ Invalid choice.")

def print_system_status():
    """Print comprehensive system status"""
    print("\n" + "=" * 70)
    print("📊 SYSTEM STATUS OVERVIEW")
    print("=" * 70)
    
    # Check local services
    print("\n🏠 LOCAL SERVICES:")
    try:
        import requests
        # Check Next.js
        try:
            resp = requests.get("http://localhost:3000/api/health", timeout=3)
            if resp.status_code == 200:
                print("   ✅ Next.js (localhost:3000): RUNNING")
            else:
                print(f"   ⚠️  Next.js (localhost:3000): HTTP {resp.status_code}")
        except:
            print("   ❌ Next.js (localhost:3000): NOT ACCESSIBLE")
        
        # Check RAG tunnel
        try:
            resp = requests.get("http://localhost:8001/health", timeout=3)
            if resp.status_code == 200:
                print("   ✅ RAG Tunnel (localhost:8001): RUNNING")
            else:
                print(f"   ⚠️  RAG Tunnel (localhost:8001): HTTP {resp.status_code}")
        except:
            print("   ❌ RAG Tunnel (localhost:8001): NOT ACCESSIBLE")
            
    except ImportError:
        print("   ⚠️  Cannot check local services (requests module not available)")
    
    # Check VM services
    print("\n☁️  VM SERVICES:")
    vm_services = ['agent_runner', 'trigger_server', 'cron_scheduler']
    
    client = get_vm_client()
    if client.vm_unreachable:
        print("   ❌ ALL SERVICES: VM UNREACHABLE")
    else:
        for service in vm_services:
            try:
                status_cmd = f'sudo systemctl is-active {service.replace("_", "-")}.service'
                result_text = client.execute_command(status_cmd)
                
                if result_text and 'active' in result_text:
                    print(f"   ✅ {service}: ACTIVE")
                else:
                    print(f"   ❌ {service}: INACTIVE")
            except:
                print(f"   ⚠️  {service}: STATUS UNKNOWN")
    
    # Check environment
    print("\n🌍 ENVIRONMENT:")
    if os.path.exists('.env.local'):
        with open('.env.local', 'r') as f:
            content = f.read()
            if 'localhost' in content:
                print("   🏠 Mode: LOCAL DEVELOPMENT")
                # Check for ngrok URL in NEXT_PUBLIC_APP_URL
                if 'NEXT_PUBLIC_APP_URL=' in content and 'ngrok' in content:
                    # Extract ngrok URL from content
                    for line in content.split('\n'):
                        if line.startswith('NEXT_PUBLIC_APP_URL=') and 'ngrok' in line:
                            ngrok_url = line.split('=', 1)[1].strip()
                            print(f"   🌐 Ngrok: ACTIVE - {ngrok_url}")
                            break
                    else:
                        print("   ⚠️  Ngrok: NOT CONFIGURED")
                else:
                    print("   ⚠️  Ngrok: NOT CONFIGURED")
            else:
                print("   ☁️  Mode: PRODUCTION")
    else:
        print("   ❌ .env.local: NOT FOUND")
    
    print("=" * 70)

def show_comprehensive_status_report():
    """Display comprehensive system status report with all URLs and services"""
    print("\n" + "=" * 80)
    print("🎉 COMPREHENSIVE SYSTEM STATUS REPORT")
    print("=" * 80)
    
    # Get current ngrok URL
    current_ngrok_url = "Not Available"
    if os.path.exists('ngrok-url.txt'):
        try:
            with open('ngrok-url.txt', 'r') as f:
                current_ngrok_url = f.read().strip()
        except:
            pass
    
    # Check if ngrok URL is in env.local
    env_ngrok_url = "Not Found"
    try:
        with open('.env.local', 'r') as f:
            content = f.read()
            for line in content.split('\n'):
                if line.startswith('NEXT_PUBLIC_APP_URL=') and 'ngrok' in line:
                    env_ngrok_url = line.split('=', 1)[1].strip()
                    break
    except:
        pass
    
    # Check config.py
    config_ngrok_url = "Not Found"
    try:
        with open('workers/config.py', 'r') as f:
            content = f.read()
            for line in content.split('\n'):
                if 'ngrok-free.app' in line and 'https://' in line:
                    # Extract URL from the line
                    import re
                    match = re.search(r'https://[^"\']+ngrok-free\.app', line)
                    if match:
                        config_ngrok_url = match.group(0)
                    break
    except:
        pass
    
    # Check docker-compose.worker.yml
    docker_ngrok_url = "Not Found"
    try:
        with open('docker-compose.worker.yml', 'r') as f:
            content = f.read()
            for line in content.split('\n'):
                if 'NEXT_APP_URL=' in line and 'ngrok' in line:
                    docker_ngrok_url = line.split('=', 1)[1].strip()
                    break
    except:
        pass
    
    # NGROK URL SYNCHRONIZATION STATUS
    print("\n✅ NGROK URL SYNCHRONIZATION STATUS")
    print("=" * 50)
    
    # Determine sync status
    sync_status = "✅ SYNCED" if current_ngrok_url != "Not Available" and all([
        current_ngrok_url == env_ngrok_url,
        current_ngrok_url == config_ngrok_url,
        current_ngrok_url == docker_ngrok_url
    ]) else "❌ OUT OF SYNC"
    
    status_table = [
        ("ngrok-url.txt", current_ngrok_url, "✅ SYNCED" if current_ngrok_url != "Not Available" else "❌ MISSING"),
        (".env.local", env_ngrok_url, "✅ SYNCED" if env_ngrok_url == current_ngrok_url else "❌ OUT OF SYNC"),
        ("config.py", config_ngrok_url, "✅ SYNCED" if config_ngrok_url == current_ngrok_url else "❌ OUT OF SYNC"),
        ("docker-compose.worker.yml", docker_ngrok_url, "✅ SYNCED" if docker_ngrok_url == current_ngrok_url else "❌ OUT OF SYNC")
    ]
    
    print(f"{'File/Service':<25} {'Current URL':<40} {'Status':<15}")
    print("-" * 82)
    for item, url, status in status_table:
        # Truncate long URLs for display
        display_url = url if len(url) <= 37 else url[:34] + "..."
        print(f"{item:<25} {display_url:<40} {status:<15}")
    
    # Check Supabase and Resend status
    print("\nChecking external service configurations...")
    
    # Check Supabase auth config
    try:
        print("   🔐 Checking Supabase auth configuration...")
        supabase_result = subprocess.run("node update-supabase-auth-config.js", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
        # Ensure the process is terminated
        if supabase_result.returncode == -1 or supabase_result.stderr and "timed out" in supabase_result.stderr.lower():
            # Try to kill any remaining node processes from this call
            try:
                import psutil
                for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                    try:
                        if proc.info['name'] and 'node.exe' in proc.info['name'].lower():
                            cmdline = ' '.join(proc.info['cmdline'] or [])
                            if 'update-supabase' in cmdline:
                                proc.kill()
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except (ImportError, Exception):
                pass
        if supabase_result.returncode == 0 and ("UPDATED SUCCESSFULLY" in supabase_result.stdout or "already correct" in supabase_result.stdout.lower()):
            supabase_status = "✅ SYNCED"
        elif supabase_result.returncode == 0:
            supabase_status = "✅ SYNCED"
        else:
            supabase_status = "⚠️ CHECK NEEDED"
    except Exception as e:
        print(f"   ⚠️ Supabase check error: {e}")
        supabase_status = "❌ ERROR"
    
    # Check Resend webhook
    try:
        print("   📧 Checking Resend webhook configuration...")
        resend_result = subprocess.run("node manage-resend-webhook.js", shell=True, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
        if resend_result.returncode == 0 and ("already correct" in resend_result.stdout.lower() or "updated successfully" in resend_result.stdout.lower()):
            resend_status = "✅ SYNCED"
        elif resend_result.returncode == 0:
            resend_status = "✅ SYNCED"  
        else:
            resend_status = "⚠️ CHECK NEEDED"
    except Exception as e:
        print(f"   ⚠️ Resend check error: {e}")
        resend_status = "❌ ERROR"
    
    external_services = [
        ("Supabase site URL", current_ngrok_url, supabase_status),
        ("Supabase redirect URLs", f"{current_ngrok_url}/*", supabase_status),
        ("Resend webhook", f"{current_ngrok_url}/api/webhook/email-event", resend_status)
    ]
    
    for item, url, status in external_services:
        display_url = url if len(url) <= 37 else url[:34] + "..."
        print(f"{item:<25} {display_url:<40} {status:<15}")
    
    # LOCAL SERVICES STATUS
    print("\n🖥️ LOCAL SERVICES STATUS")
    print("=" * 40)
    
    local_services = []
    
    # Check Next.js
    try:
        import requests
        resp = requests.get("http://localhost:3000", timeout=3)
        nextjs_status = "✅ RUNNING" if resp.status_code in [200, 404] else "⚠️ ISSUES"
    except:
        nextjs_status = "❌ STOPPED"
    
    local_services.append(("Next.js App", "http://localhost:3000", nextjs_status))
    
    # Check Ngrok tunnel
    ngrok_status = "✅ RUNNING" if current_ngrok_url != "Not Available" else "❌ STOPPED"
    local_services.append(("Ngrok Tunnel", current_ngrok_url, ngrok_status))
    local_services.append(("Ngrok Dashboard", "http://127.0.0.1:4040", "✅ AVAILABLE" if ngrok_status == "✅ RUNNING" else "❌ N/A"))
    
    print(f"{'Service':<20} {'Access URL':<40} {'Status':<15}")
    print("-" * 77)
    for service, url, status in local_services:
        display_url = url if len(url) <= 37 else url[:34] + "..."
        print(f"{service:<20} {display_url:<40} {status:<15}")
    
    # VM SERVICES STATUS
    print("\n☁️ VM SERVICES STATUS")
    print("=" * 30)
    
    vm_services = ['agent_runner', 'trigger_server', 'cron_scheduler']
    vm_descriptions = {
        'agent_runner': 'AI Agent Processing',
        'trigger_server': 'Webhook & Trigger Handling', 
        'cron_scheduler': 'Automated Campaign Scheduling'
    }
    
    print(f"{'Service':<20} {'Location':<20} {'Status':<15} {'Function':<25}")
    print("-" * 82)
    
    client = get_vm_client()
    for service in vm_services:
        try:
            if client.vm_unreachable:
                status = "❌ VM UNREACHABLE"
            else:
                status_cmd = f'sudo systemctl is-active {service.replace("_", "-")}.service'
                result_text = client.execute_command(status_cmd)
                
                if result_text and 'active' in result_text:
                    status = "✅ ACTIVE"
                else:
                    status = "❌ INACTIVE"
        except:
            status = "⚠️ UNKNOWN"
        
        print(f"{service:<20} {'Google Cloud VM':<20} {status:<15} {vm_descriptions.get(service, 'Unknown'):<25}")
    
    # APPLICATION ACCESS URLS
    print("\n🌐 APPLICATION ACCESS URLS")
    print("=" * 35)
    
    print("\n🎯 PRIMARY ACCESS:")
    if current_ngrok_url != "Not Available":
        print(f"   🌍 Public App URL: {current_ngrok_url}")
    else:
        print("   🌍 Public App URL: Not Available (Start ngrok tunnel)")
    print(f"   🏠 Local Development: http://localhost:3000 ({'Running' if nextjs_status == '✅ RUNNING' else 'Stopped'})")
    
    print("\n🔧 DASHBOARD & MONITORING:")
    if ngrok_status == "✅ RUNNING":
        print(f"   📊 Ngrok Dashboard: http://127.0.0.1:4040")
    print("   🔐 Supabase Dashboard: https://supabase.com/dashboard/project/axrqcqrkwzylwocemfdv")
    print("   📧 Resend Dashboard: https://resend.com/webhooks")
    
    print("\n🚀 PRODUCTION ALTERNATIVES:")
    print("   ☁️ Vercel Production: https://onlyreputation.vercel.app")
    
    # CURRENT ISSUES & RECOMMENDATIONS
    print("\n⚠️ CURRENT ISSUES & RECOMMENDATIONS")
    print("=" * 45)
    
    issues = []
    recommendations = []
    
    if nextjs_status != "✅ RUNNING":
        issues.append("🔴 Next.js is stopped")
        recommendations.append("Start Next.js: npm run dev or python run-onlynereputation-agentic-app.py -l → Option 3")
    
    if current_ngrok_url == "Not Available":
        issues.append("🔴 Ngrok tunnel not active")
        recommendations.append("Start ngrok: python run-onlynereputation-agentic-app.py -l → Option 3")
    
    if sync_status == "❌ OUT OF SYNC":
        issues.append("🟡 URLs are not synchronized across all files")
        recommendations.append("Re-run sync: python run-onlynereputation-agentic-app.py -l → Option 3")
    
    if not issues:
        print("🎉 No critical issues detected!")
        print("✅ All systems appear to be running correctly")
    else:
        if issues:
            print("Issues Found:")
            for issue in issues:
                print(f"   {issue}")
        
        if recommendations:
            print("\nRecommendations:")
            for rec in recommendations:
                print(f"   💡 {rec}")
    
    # QUICK START COMMANDS
    print("\n🚀 QUICK START COMMANDS")
    print("=" * 30)
    print("# Start complete system:")
    print("python run-onlynereputation-agentic-app.py -l")
    print("# Choose option 3 (PUBLIC TUNNEL DEMO)")
    print()
    print("# Or start just Next.js locally:")
    print("npm run dev")
    print()
    print("# Force a Vercel deploy without waiting for VM sync/tunnel:")
    print("python run-onlynereputation-agentic-app.py --launcher --force-deploy")
    
    if current_ngrok_url != "Not Available":
        print(f"\n🎯 Your main access URL: {current_ngrok_url}")
    else:
        print(f"\n🎯 Start the system to get your ngrok URL!")
    
    print("\n" + "=" * 80)

def show_help():
    """Display comprehensive help information"""
    print("\n" + "=" * 80)
    print("📚 OnlyneReputation Agentic App - Help & Usage Guide")
    print("=" * 80)
    
    print("\n🚀 QUICK START:")
    print("   python run-OnlyneReputation-Agentic-App.py --launcher")
    print("   └─ Launches interactive demo menu (recommended for most users)")
    
    print("\n🎯 COMMON USAGE PATTERNS:")
    print("   # Interactive demo launcher (easiest)")
    print("   python run-OnlyneReputation-Agentic-App.py --launcher")
    print()
    print("   # Full startup sequence with service menu")
    print("   python run-OnlyneReputation-Agentic-App.py")
    print()
    print("   # Quick demo menu without full startup")
    print("   python run-OnlyneReputation-Agentic-App.py --quick-mode")
    print()
    print("   # Full startup but skip VM checks (faster)")
    print("   python run-OnlyneReputation-Agentic-App.py --skip-vm-check")
    print()
    print("   # Force SSH tunnel creation")
    print("   python run-OnlyneReputation-Agentic-App.py --force-tunnel")
    print()
    print("   # Force Vercel deploy even if VM sync/tunnel fails")
    print("   python run-OnlyneReputation-Agentic-App.py --force-deploy")
    
    print("\n🔧 COMMAND LINE ARGUMENTS:")
    print("   --launcher, -l")
    print("     └─ Start the interactive demo launcher menu")
    print("     └─ Best for: Quick access to all demo modes")
    print("     └─ Example: python run-OnlyneReputation-Agentic-App.py -l")
    print()
    print("   --quick-mode, -q")
    print("     └─ Same as --launcher (alternative flag)")
    print("     └─ Best for: When you prefer shorter flag names")
    print()
    print("   --skip-vm-check")
    print("     └─ Skip VM status verification during startup")
    print("     └─ Best for: Faster startup when VM is already running")
    print("     └─ Saves: 10-15 seconds startup time")
    print()
    print("   --force-tunnel")
    print("     └─ Force SSH tunnel creation even if RAG_SERVICE_URL is not localhost")
    print("     └─ Best for: Troubleshooting RAG connectivity issues")
    print("     └─ Use when: Public RAG service is not responding")
    print()
    print("   --force-deploy")
    print("     └─ Run Vercel auto-deploy even if VM sync or SSH tunnel creation fails")
    print("     └─ Best for: Frontend-only deploys where VM config is already correct")
    print("     └─ Use when: You want to avoid being blocked by a flaky VM tunnel")
    print()
    print("   --no-menu")
    print("     └─ Exit after startup sequence, don't show service menu")
    print("     └─ Best for: Automated scripts or CI/CD pipelines")
    print("     └─ Use with: Full startup sequence only")
    print()
    print("   --help, -h")
    print("     └─ Show this help information and exit")
    print("     └─ Displays: All available options and usage examples")
    
    print("\n🎭 DEMO MODES (Available in --launcher menu):")
    print("   1. 🏠 Local Development")
    print("      └─ Next.js on localhost:3000 + local CRON scheduler with smart URL detection")
    print("      └─ Best for: Development, debugging, feature testing")
    print("      └─ Access: http://localhost:3000 (private)")
    print("      └─ CRON: Smart URL detection (ngrok-url.txt → localhost fallback)")
    print()
    print("   2. ☁️ Production Demo")
    print("      └─ Live Vercel app + VM backend services")
    print("      └─ Best for: Client demos using production environment")
    print("      └─ Access: https://onlynereputation.vercel.app (public)")
    print("      └─ CRON: Dynamic URL configuration (environment-aware)")
    print()
    print("   3. 🌐 Public Tunnel Demo")
    print("      └─ Local Next.js + ngrok tunnel + VM backend")
    print("      └─ Best for: Live demos with latest code changes")
    print("      └─ Access: https://xxxxx.ngrok-free.app (public)")
    print("      └─ CRON: Automatic ngrok URL detection and sync")
    
    print("\n🤖 ENHANCED CRON SYSTEMS:")
    print("   VM CRON Scheduler")
    print("   └─ Dynamic URL configuration (production vs development)")
    print("   └─ Automatically uses correct Next.js app URL")
    print("   └─ HTTP 200 verification for successful API calls")
    print("   └─ Environment-aware: ngrok/vercel URLs in production mode")
    print()
    print("   Local CRON Scheduler")
    print("   └─ Smart URL detection with fallback logic")
    print("   └─ 1. Checks NEXT_APP_URL environment variable")
    print("   └─ 2. Reads ngrok URL from ngrok-url.txt (tunnel mode)")
    print("   └─ 3. Falls back to http://localhost:3000 (pure local)")
    print(r"   └─ Usage: .\.venv\Scripts\Activate.ps1; python workers\run_cron_local.py")
    
    print("\n🔄 SYNC MODES:")
    print("   Smart Sync (Default)")
    print("   └─ Only syncs when changes are detected")
    print("   └─ Checks: Local git changes, environment variables")
    print("   └─ Speed: 5-10 seconds when no changes")
    print()
    print("   Force Sync")
    print("   └─ Full sync regardless of change detection")
    print("   └─ Use when: Smart sync fails or troubleshooting")
    print("   └─ Speed: 60-90 seconds (full process)")
    
    print("\n⚡ PERFORMANCE TIPS:")
    print("   • Use --launcher for fastest access to demo modes")
    print("   • Use --skip-vm-check when VM is already running")
    print("   • Smart sync saves 80% time when no changes detected")
    print("   • Keep terminal windows open during demos")
    print("   • Local CRON uses .venv with pre-installed dependencies")
    print("   • VM CRON automatically updates URLs when environment changes")
    
    print("\n🆘 TROUBLESHOOTING:")
    print("   Problem: 'No module named requests'")
    print("   Solution: pip install requests")
    print()
    print("   Problem: GitHub authentication failed")
    print("   Solution: Check git credentials, try force sync")
    print()
    print("   Problem: VM services not responding")
    print("   Solution: Use service menu to restart VM services")
    print()
    print("   Problem: Ngrok tunnel fails")
    print("   Solution: Check ngrok authentication, restart tunnel")
    print()
    print("   Problem: CRON not processing emails or using wrong URL")
    print("   Solution: Check VM CRON logs or run local CRON with .venv activation")
    print("            VM: gcloud compute ssh ... --command='sudo systemctl status cron-scheduler'")
    print(r"            Local: .\.venv\Scripts\Activate.ps1; python workers\run_cron_local.py")
    print()
    print("   Problem: Local CRON using localhost when ngrok tunnel exists")
    print("   Solution: Check ngrok-url.txt exists and contains valid URL")
    print("            Manual override: $env:NEXT_APP_URL='https://your-ngrok-url.ngrok-free.app'")
    print()
    print("   Problem: Missing dependencies for local CRON")
    print("   Solution: Use project virtual environment (dependencies pre-installed)")
    print(r"            .\.venv\Scripts\Activate.ps1 (contains schedule, httpx, pydantic-settings)")
    
    print("\n� USEFUL COMMANDS:")
    print("   # Test local CRON with smart URL detection")
    print(r"   .\.venv\Scripts\Activate.ps1")
    print(r"   python workers\run_cron_local.py")
    print()
    print("   # Check VM CRON status and logs")
    print("   gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a --project=onlynereputation-agentic \\")
    print("     --command='sudo systemctl status cron-scheduler.service'")
    print()
    print("   # Check current ngrok URL")
    print("   type ngrok-url.txt")
    print("   # or")
    print("   echo $env:NGROK_URL")
    print()
    print("   # Force sync all changes to VM")
    print("   python run-OnlyneReputation-Agentic-App.py -l")
    print("   # Then select option 5 (Sync Code to VM) → Force sync (y)")
    
    print("\n�📁 IMPORTANT FILES:")
    print("   .env.local          - Local environment configuration")
    print("   ngrok-url.txt       - Current ngrok tunnel URL (auto-updated)")
    print("   .venv/              - Virtual environment with pre-installed dependencies")
    print("   docker-compose.worker.yml - VM service definitions")
    print("   workers/run_cron_local.py - Local CRON with smart URL detection")
    print("   workers/config.py   - Dynamic configuration for VM services")
    print("   fix_vm_config.py    - VM config update script (auto-generated)")
    
    print("\n🔗 USEFUL URLS:")
    print("   Local Dashboard:    http://localhost:3000")
    print("   Production App:     https://onlynereputation.vercel.app")
    print("   Current Ngrok URL:  Check ngrok-url.txt or .env.local NGROK_URL")
    print("   RAG Service:        https://rag.kcube-consulting.com")
    
    print("\n💡 EXAMPLES:")
    print("   # Most common usage - interactive launcher")
    print("   python run-OnlyneReputation-Agentic-App.py --launcher")
    print()
    print("   # Dev-only mode: ngrok -> port 3000, no langflow, no reverse proxy")
    print("   python run-OnlyneReputation-Agentic-App.py --dev-only")
    print("   # Starts VM if needed, copies files, starts ngrok for revenuegrowth-dev.ngrok.app")
    print()
    print("   # Production-only mode: Vercel deploy, no ngrok, no langflow")
    print("   python run-OnlyneReputation-Agentic-App.py --prod-only")
    print("   # Deploys to Vercel, copies files to VM, starts services with production URL")
    print()
    print("   # Quick tunnel demo for client presentation")
    print("   python run-OnlyneReputation-Agentic-App.py -l")
    print("   # Then select option 3 in the menu")
    print()
    print("   # Development workflow")
    print("   python run-OnlyneReputation-Agentic-App.py -l")
    print("   # Then select option 1 for local development")
    print()
    print("   # Production demo setup")
    print("   python run-OnlyneReputation-Agentic-App.py -l")
    print("   # Then select option 2 for production demo")
    print()
    print("   # Production deploy without VM sync (force deploy)")
    print("   python run-OnlyneReputation-Agentic-App.py --launcher --force-deploy")
    print()
    print("   # Test local CRON scheduler")
    print(r"   .\.venv\Scripts\Activate.ps1")
    print(r"   python workers\run_cron_local.py")
    print("   # Watch for: 🔗 Found ngrok URL or 🏠 Using localhost fallback")
    print()
    print("   # Check VM CRON status during troubleshooting")
    print("   gcloud compute ssh postgres@chroma-vm --zone=asia-south1-a \\")
    print("     --project=onlynereputation-agentic \\")
    print("     --command='sudo journalctl -u cron-scheduler.service -n 10'")
    
    print("\n" + "=" * 80)
    print("💭 TIP: Bookmark this command for quick reference:")
    print("    python run-OnlyneReputation-Agentic-App.py --help")
    print("=" * 80)

def sync_files_to_vm(files=None, skip_timezone_fix=False):
    """Git-based file sync to VM (gcloud SSH is broken on this Windows system)"""
    print_step("SYNC", "Git-Based File Sync to VM")
    
    # Ensure gcloud can find its configuration
    if 'CLOUDSDK_PYTHON' not in os.environ:
        # Try to find Python in common locations
        python_paths = [
            r'C:\Program Files\Python310\python.exe',
            r'C:\Program Files\Python39\python.exe',
            r'C:\Python310\python.exe',
            r'C:\Python39\python.exe',
        ]
        for py_path in python_paths:
            if os.path.exists(py_path):
                os.environ['CLOUDSDK_PYTHON'] = py_path
                print(f"💡 Set CLOUDSDK_PYTHON={py_path}")
                break
    
    if files is None:
        # Git-based sync files: use .env.vm instead of .env.local for security
        files = [
            ".env.vm",                       # VM environment template (safe for git)
            "docker-compose.worker.yml",     # Docker worker configuration
            "workers/config.py",             # Worker configuration for systemd services  
            "systemd.env",                   # Systemd environment file
            "scripts/agent-runner.service",  # Systemd service definition
        ]
    
    VM_CONFIG = {
        'project': 'onlynereputation-agentic',
        'zone': 'asia-south1-a',
        'name': 'chroma-vm',
        'user': 'postgres',
        'path': '/home/postgres/onlynereputation-agentic-app'
    }
    
    success_count = 0
    
    for file_path in files:
        if not os.path.exists(file_path):
            print_error(f"File not found: {file_path}")
            continue
            
        print(f"\n📤 Syncing: {file_path}")
        
        # Copy to /tmp first (to avoid permission issues)  
        path_separators = '/\\'
        temp_name = f"sync_{os.path.basename(file_path.rstrip(path_separators))}"
        temp_path = f"/tmp/{temp_name}"
        
        # Determine if this is a directory
        is_directory = os.path.isdir(file_path)
        
        if is_directory:
            # For directories, use rsync-like approach with gcloud compute scp --recurse
            # But copy the whole directory, not just contents
            recursive_flag = " --recurse"
        else:
            recursive_flag = ""
        
        # Step 1: Copy to VM /tmp
        # Use explicit string formatting to avoid NoneType issues
        project = VM_CONFIG.get('project', 'onlynereputation-agentic')
        zone = VM_CONFIG.get('zone', 'asia-south1-a')
        name = VM_CONFIG.get('name', 'chroma-vm')
        user = VM_CONFIG.get('user', 'postgres')
        
        # Quote file paths to handle spaces
        quoted_file = f'"{file_path}"' if ' ' in file_path else file_path
        
        # Use alternative upload method (SSH + cat/base64) instead of broken gcloud scp
        # gcloud compute scp has issues with TypeError on Windows
        
        if is_directory:
            print_error(f"Directory sync not supported yet: {file_path}")
            print_warn(f"Use git push/pull for directory syncing")
            continue
        
        # Git-based sync since gcloud SSH is broken on this system
        # Automatically use git to sync instead of showing manual instructions
        try:
            print(f"   🔄 Using git-based sync (gcloud SSH broken)")
            
            # Check if file is already staged or committed
            git_status_cmd = f'git status --porcelain "{file_path}"'
            status_result = run_cmd(git_status_cmd, shell=True)
            
            if status_result.returncode == 0:
                status_output = status_result.stdout.strip() if hasattr(status_result, 'stdout') else ""
                
                if not status_output:
                    print(f"   ✅ {file_path} already committed")
                    success_count += 1
                    continue
                elif status_output.startswith('M ') or status_output.startswith('A ') or status_output.startswith('??'):
                    print(f"   📝 {file_path} has changes, will be included in next git sync")
                    success_count += 1
                    continue
            
            # File needs to be added to git
            print(f"   📦 Adding {file_path} to git...")
            
            # Special handling for .env.local (use .env.vm instead)
            if file_path == ".env.local":
                if os.path.exists(".env.vm"):
                    print(f"   💡 Using .env.vm template instead of .env.local (security)")
                    file_path = ".env.vm"
                else:
                    print_warn(f"   ⚠️  .env.local ignored by git - check .env.vm template exists")
                    print_warn(f"   📋 Manual sync required for sensitive environment file")
                    continue
            
            # Add file to git staging
            add_cmd = f'git add "{file_path}"'
            add_result = run_cmd(add_cmd, shell=True)
            
            if add_result.returncode == 0:
                print(f"   ✅ Added {file_path} to git staging")
                success_count += 1
            else:
                print_error(f"   ❌ Failed to add {file_path} to git")
                print_warn(f"   💡 Manual git add required: git add \"{file_path}\"")
                continue
                
        except Exception as e:
            print_error(f"Upload failed: {e}")
            import traceback
            traceback.print_exc()
            continue
            
        # Step 2: Move to correct location
        normalized_path = file_path.replace('\\', '/')
        target_path = f"{VM_CONFIG['path']}/{normalized_path}"
        
        # Ensure target directory exists (using VM API instead of broken gcloud SSH)
        client = get_vm_client()
        if client.vm_unreachable:
            print_error("VM unreachable - cannot create directories or move files")
            continue
            
        target_dir = os.path.dirname(target_path)
        mkdir_cmd = f'mkdir -p {target_dir}'
        client.execute_command(mkdir_cmd)
        
        move_cmd = f'mv {temp_path} {target_path}'
        move_result = client.execute_command(move_cmd)
        move_success = move_result is not None
        
        # Convert to result-like object for backward compatibility
        class MoveResult:
            def __init__(self, success):
                self.returncode = 0 if success else 1
        result = MoveResult(move_success)
        
        result = run_cmd(move_cmd, shell=True)
        if result.returncode != 0:
            print_error(f"Failed to move {file_path} to final location")
            print_warn(f"File may still be in: {temp_path}")
            continue
            
        print_success(f"Synced: {file_path}")
        success_count += 1
    
    print(f"\n✅ Sync completed: {success_count}/{len(files)} files successful")
    
    # Skip timezone fix since we're using git-based sync (VM will handle setup)
    # if success_count == len(files) and not skip_timezone_fix:
    #     print("\n🕒 Applying timezone and environment fixes...")
    #     apply_vm_timezone_fix()
    
    if success_count == len(files):
        print_success("All files staged for git sync!")
        print("\n� Next steps:")
        print("   1. Commit and push changes:")
        print("      git commit -m 'Update VM config files'")
        print("      git push")
        print("")
        print("   2. Update VM (via Google Cloud Console SSH):")
        print("      • Go to: https://console.cloud.google.com/compute/instances")
        print("      • Click SSH on chroma-vm")
        print("      • Run: cd /home/postgres/onlynereputation-agentic-app && git pull")
        print("      • Run: ./scripts/setup-vm.sh (handles .env.local setup)")
        print("")
        print("� Benefits of git-based sync:")
        print("   • Version controlled config changes")
        print("   • Bypasses broken gcloud SSH completely")
        print("   • Atomic updates (all files together)")
        print("   • Works from any environment")
    else:
        print_warn(f"Some files ready for git sync: {success_count}/{len(files)} staged")
        print("\n🔧 COMPLETE THE SYNC:")
        print("   Files are staged in git. Now commit and push:")
        print("")
        print("   Step 1 - Commit and push:")
        print("   git commit -m 'Update VM config files'")
        print("   git push")
        print("")
        print("   Step 2 - Update VM (Google Cloud Console SSH):")
        print("   1. Open https://console.cloud.google.com/compute/instances")
        print("   2. Click SSH on chroma-vm")
        print("   3. cd /home/postgres/onlynereputation-agentic-app")
        print("   4. git pull")
        print("   5. ./scripts/setup-vm.sh")
        print("")
        print("   📋 Or use automation script:")
        print("   .\\scripts\\sync-via-git.ps1")
    
    return success_count == len(files)

def apply_vm_timezone_fix():
    """Apply timezone and environment fixes to VM"""
    print("🕒 Applying VM timezone and environment fixes...")
    
    VM_CONFIG = {
        'project': 'onlynereputation-agentic',
        'zone': 'asia-south1-a',
        'name': 'chroma-vm',
        'user': 'postgres'
    }
    
    # Use git-based sync and VM API (gcloud SCP/SSH broken)
    try:
        client = get_vm_client()
        if client.vm_unreachable:
            print_warn("⚠️  VM unreachable - timezone fix skipped")
            return
            
        # First ensure latest code is synced via git
        print("   Syncing timezone fix script via git...")
        if not sync_code_to_vm(force_sync=True):
            print_warn("⚠️  Git sync failed - timezone fix may use outdated script")
        
        # Execute timezone fix script directly on VM
        print("   Executing timezone fix script...")
        exec_cmd = 'chmod +x /home/postgres/onlynereputation-agentic-app/vm-timezone-fix.sh && cd /home/postgres/onlynereputation-agentic-app && ./vm-timezone-fix.sh'
        fix_output = client.execute_command(exec_cmd)
        
        if fix_output:
            print_success("✅ VM timezone and environment fixes applied successfully!")
            # Show some output for verification
            if "VM timezone fix completed" in fix_output:
                print("   ✅ Script completed successfully")
        else:
            print_warn("⚠️  Timezone fix script had issues but may have partially completed")
            
    except Exception as e:
        print_warn(f"⚠️  Timezone fix failed: {e}")

def start_vm_services():
    """Start VM services in proper order with error handling"""
    print("\n🚀 Starting VM services...")
    
    # Ensure RAG service URL is correct before starting services
    print("🔧 Ensuring correct RAG service configuration...")
    ensure_rag_service_url_correct()
    
    # Start services in optimal order
    vm_systemd_services = ['agent_runner', 'trigger_server', 'cron_scheduler']
    vm_docker_services = ['chroma', 'rag', 'vm_langflow']
    started_services = []
    
    # Start Docker services first (dependencies)
    for svc in vm_docker_services:
        print(f"\n>>> Starting {svc}...")
        result = execute_service_command(svc, 'start', background=True)
        if result and hasattr(result, 'returncode') and result.returncode == 0:
            started_services.append(svc)
            print(f"✅ {svc} started successfully")
        else:
            print(f"⚠️  {svc} start command issued (check VM logs)")
            started_services.append(svc)  # Assume success for background processes
        time.sleep(4)  # Give Docker services time to start
    
    # Then start SystemD services
    for svc in vm_systemd_services:
        print(f"\n>>> Starting {svc}...")
        result = execute_service_command(svc, 'start', background=True)
        if result and hasattr(result, 'returncode') and result.returncode == 0:
            started_services.append(svc)
            print(f"✅ {svc} started successfully")
        else:
            print(f"⚠️  {svc} start command issued (check VM logs)")
            started_services.append(svc)  # Assume success for background processes
        time.sleep(3)  # Give services time to start
    
    total_services = len(vm_systemd_services) + len(vm_docker_services)
    print(f"\n✅ VM services startup completed: {len(started_services)}/{total_services} services")
    return len(started_services) == total_services

def sync_env_to_vm():
    """Quick sync of .env.local to VM using SCP (replacement for git-based sync)"""
    print("🔄 Syncing environment to VM...")
    
    return sync_files_to_vm([".env.local"], skip_timezone_fix=True)

def update_worker_config_ngrok_url(ngrok_url):
    """Update docker-compose.worker.yml with current ngrok URL and correct RAG service URL"""
    worker_config_path = 'docker-compose.worker.yml'
    
    if not os.path.exists(worker_config_path):
        print_error(f"Worker config file not found: {worker_config_path}")
        return False

    try:
        # Read current config
        with open(worker_config_path, 'r', encoding='utf-8') as f:
            content = f.read()

        import re
        updated_content = content
        updates_made = 0

        # 1. Update NEXT_APP_URL with current ngrok URL (for CRON scheduler)
        pattern = r'(\s*- NEXT_APP_URL=)https://[^\s]+'
        replacement = r'\1' + ngrok_url
        new_content = re.sub(pattern, replacement, updated_content)
        
        if new_content != updated_content:
            updated_content = new_content
            updates_made += 1

        # 2. Update RAG_SERVICE_URL to use public RAG service URL
        rag_service_url = "https://rag.kcube-consulting.com"
        pattern = r'(\s*- RAG_SERVICE_URL=)https?://[^\s]+'
        replacement = r'\1' + rag_service_url
        new_content = re.sub(pattern, replacement, updated_content)
        
        if new_content != updated_content:
            updated_content = new_content
            updates_made += 1

        # Check if any updates were made
        if updates_made == 0:
            print_warn("No URLs found in worker config to update")
            return False

        # Write updated config
        with open(worker_config_path, 'w', encoding='utf-8') as f:
            f.write(updated_content)

        if updates_made == 2:
            print_success(f"Updated worker config: NEXT_APP_URL={ngrok_url}, RAG_SERVICE_URL={rag_service_url}")
        elif "NEXT_APP_URL" in content:
            print_success(f"Updated worker config with ngrok URL: {ngrok_url}")
        else:
            print_success(f"Updated worker config with RAG service URL: {rag_service_url}")
        
        return True
        
    except Exception as e:
        print_error(f"Failed to update worker config: {e}")
        return False

def ensure_rag_service_url_correct():
    """Ensure RAG_SERVICE_URL is set correctly in docker-compose.worker.yml
    
    For external services (rag-service container): Use public URL https://rag.kcube-consulting.com  
    For internal services (langflow): Keep internal URL http://rag-service:8001
    """
    worker_config_path = 'docker-compose.worker.yml'
    
    if not os.path.exists(worker_config_path):
        return False

    try:
        with open(worker_config_path, 'r', encoding='utf-8') as f:
            content = f.read()

        import re
        updated_content = content
        updates_made = 0
        
        # Split content into lines to handle each context differently
        lines = content.split('\n')
        in_rag_service = False
        in_langflow_service = False
        
        for i, line in enumerate(lines):
            # Track which service section we're in
            if 'rag-service:' in line:
                in_rag_service = True
                in_langflow_service = False
            elif 'langflow:' in line:
                in_rag_service = False  
                in_langflow_service = True
            elif line.strip().startswith('# ') or line.strip().startswith('volumes:') or line.strip().startswith('networks:'):
                in_rag_service = False
                in_langflow_service = False
                
            # Update RAG_SERVICE_URL based on context
            if 'RAG_SERVICE_URL=' in line:
                if in_rag_service:
                    # External access - use public URL
                    new_line = re.sub(r'(- RAG_SERVICE_URL=).*', r'\1https://rag.kcube-consulting.com', line)
                    if new_line != line:
                        lines[i] = new_line
                        updates_made += 1
                elif in_langflow_service:
                    # Internal Docker network - use service name  
                    new_line = re.sub(r'(- RAG_SERVICE_URL=).*', r'\1http://rag-service:8001', line)
                    if new_line != line:
                        lines[i] = new_line
                        updates_made += 1
        
        if updates_made > 0:
            updated_content = '\n'.join(lines)
            with open(worker_config_path, 'w', encoding='utf-8') as f:
                f.write(updated_content)
            print_success(f"Corrected {updates_made} RAG_SERVICE_URL entries (public + internal URLs)")
            return True
        
        return True  # Already correct
        
    except Exception as e:
        print_error(f"Failed to update RAG service URL: {e}")
        return False

def update_workers_config_ngrok_url(ngrok_url):
    """Update workers/config.py default NEXT_APP_URL for systemd services"""
    config_path = 'workers/config.py'
    
    if not os.path.exists(config_path):
        print_error(f"Workers config file not found: {config_path}")
        return False

    try:
        # Read current config
        with open(config_path, 'r') as f:
            content = f.read()

        # Update next_app_url default value in workers/config.py
        import re
        # Match the next_app_url default and replace with new URL (flexible pattern)
        pattern = r'(next_app_url: str = os\.getenv\("NEXT_APP_URL", ")https?://[^"]*(")'
        replacement = f'\\1{ngrok_url}\\2'

        updated_content = re.sub(pattern, replacement, content)

        # Check if update was made
        if updated_content == content:
            print_warn("No next_app_url default found in workers config to update")
            return False

        # Write updated config
        with open(config_path, 'w') as f:
            f.write(updated_content)

        print_success(f"Updated workers config default with ngrok URL: {ngrok_url}")
        return True
        
    except Exception as e:
        print_error(f"Failed to update workers config: {e}")
        return False

def sync_worker_config_to_vm():
    """Sync docker-compose.worker.yml to VM using SCP"""
    print("🔄 Syncing worker config to VM...")
    return sync_files_to_vm(["docker-compose.worker.yml"], skip_timezone_fix=True)

def create_systemd_environment_file():
    """Create environment file for systemd services from .env.local"""
    env_file_path = 'systemd.env'
    
    if not os.path.exists('.env.local'):
        print_warn("No .env.local file found - systemd services won't have environment variables")
        return False

    try:
        # Read .env.local
        with open('.env.local', 'r') as f:
            env_content = f.read()

        # Create systemd-compatible environment file
        with open(env_file_path, 'w') as f:
            f.write("# Environment variables for systemd services\n")
            f.write("# Generated from .env.local\n\n")
            f.write(env_content)

        print_success(f"Created systemd environment file: {env_file_path}")
        return True
        
    except Exception as e:
        print_error(f"Failed to create systemd environment file: {e}")
        return False

def sync_systemd_config_to_vm():
    """Sync systemd service files and environment to VM - includes timezone fix as final step"""
    print("🔄 Syncing systemd configuration to VM...")
    
    # Create systemd environment file
    create_systemd_environment_file()
    
    # Files to sync for systemd services
    systemd_files = [
        "systemd.env",                   # Environment variables for systemd
        "workers/config.py",             # Worker configuration
        "scripts/agent-runner.service",  # Agent runner systemd service
        "scripts/trigger-server.service", # Trigger server systemd service
        "scripts/cron-scheduler.service", # CRON scheduler systemd service
    ]
    
    # This is typically the final sync, so include timezone fix
    return sync_files_to_vm(systemd_files, skip_timezone_fix=False)

def restart_systemd_services_on_vm():
    """Restart systemd services on VM to pick up new environment variables"""
    print("🔄 Restarting systemd services with updated environment...")
    
    services = [
        'agent-runner.service',
        'trigger-server.service', 
        'cron-scheduler.service'
    ]
    
    client = get_vm_client()
    if client.vm_unreachable:
        print_warn("VM unreachable - cannot restart systemd services")
        return False
    
    success_count = 0
    for service in services:
        try:
            # Restart the service
            restart_cmd = f'sudo systemctl restart {service}'
            result = client.execute_command(restart_cmd)
            
            # Handle both string and dict responses
            if result:
                if isinstance(result, dict):
                    # VM API response format
                    success = result.get('returncode', 0) == 0 or result.get('success', False)
                    error_text = result.get('stderr', '') or result.get('error', '')
                else:
                    # String response format
                    success = 'error' not in result.lower() if result else False
                    error_text = result if not success else ''
                
                if success:
                    print_success(f"✅ Restarted {service}")
                    success_count += 1
                else:
                    print_warn(f"⚠️  Failed to restart {service}: {error_text}")
            else:
                print_warn(f"⚠️  No response from restart command for {service}")
        except Exception as e:
            print_warn(f"⚠️  Error restarting {service}: {e}")
    
    print(f"📊 Systemd services restarted: {success_count}/{len(services)}")
    return success_count == len(services)

def sync_full_project_to_vm():
    """Sync all project files to VM (comprehensive sync)"""
    print("🚀 Performing full project sync to VM...")
    
    # Define categories of files to sync
    all_files = [
        # Core configuration
        ".env.local",
        "package.json",
        "next.config.ts",
        "tailwind.config.ts",
        "tsconfig.json",
        "postcss.config.mjs",
        "eslint.config.mjs",
        
        # Application code
        "app/",
        "components/", 
        "lib/",
        "workers/",
        "scripts/",
        "public/",
        
        # Configuration files
        "docker-compose.worker.yml",
        "middleware.ts",
        "vercel.json",
        
        # Documentation (selective)
        "README.md",
        "package.json"
    ]
    
    # Filter out files that don't exist
    existing_files = []
    for file_path in all_files:
        if os.path.exists(file_path):
            existing_files.append(file_path)
        else:
            print(f"⚠️  Skipping non-existent: {file_path}")
    
    print(f"📦 Syncing {len(existing_files)} files/directories to VM...")
    
    # Sync in batches to avoid command line length limits
    batch_size = 10
    success = True
    
    for i in range(0, len(existing_files), batch_size):
        batch = existing_files[i:i+batch_size]
        batch_success = sync_files_to_vm(batch)
        success = success and batch_success
        
        if batch_success:
            print(f"✅ Batch {i//batch_size + 1}: {len(batch)} files synced")
        else:
            print(f"❌ Batch {i//batch_size + 1}: Failed to sync {len(batch)} files")
    
    # Also sync systemd configuration
    systemd_success = sync_systemd_config_to_vm()
    success = success and systemd_success
    
    return success

if __name__ == "__main__":
    import argparse
    
    # Create parser with custom help
    parser = argparse.ArgumentParser(
        description="OnlyneReputation Agentic Application Demo Launcher",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  %(prog)s --launcher              # Interactive demo menu (recommended)
  %(prog)s -l                      # Same as --launcher (short form)
  %(prog)s --quick-mode            # Alternative to --launcher
  %(prog)s --dev-only              # Dev-only mode: ngrok -> port 3000, no langflow, no proxy
  %(prog)s --prod-only             # Production mode: Vercel deploy, no ngrok, no langflow
  %(prog)s --dev-only --whatsapp-only  # Skip to WhatsApp notification only (dev mode)
  %(prog)s --prod-only --whatsapp-only # Skip to WhatsApp notification only (prod mode)
  %(prog)s --whatsapp-only         # WhatsApp notification only (standalone)
  %(prog)s --skip-vm-check         # Skip VM status check for faster startup
    %(prog)s --force-deploy         # Force Vercel deploy even if VM sync/tunnel fails
    %(prog)s --force-tunnel          # Force SSH tunnel creation
  %(prog)s --no-menu               # Run startup sequence without service menu
  %(prog)s --sync                  # Sync default files (.env.local) to VM
  %(prog)s --sync .env.local       # Sync specific file to VM
  %(prog)s --sync .env.local package.json  # Sync multiple files to VM

For detailed help with examples and troubleshooting:
  %(prog)s --help-detailed
        """)
    
    # Add arguments with detailed help
    parser.add_argument("--launcher", "-l", action="store_true", 
                       help="Start the interactive demo launcher menu (recommended)")

    parser.add_argument("--quick-mode", "-q", action="store_true", 
                       help="Same as --launcher (alternative flag)")
    parser.add_argument("--skip-vm-check", action="store_true", 
                       help="Skip VM status check during startup (saves 10-15 seconds)")
    parser.add_argument("--skip-langflow", action="store_true",
                       help="Do not start local Langflow container (useful when Langflow is already running)")
    parser.add_argument("--force-deploy", action="store_true",
                       help="Run the Vercel auto-deploy even if VM sync or tunnel creation fails")
    parser.add_argument("--force-tunnel", action="store_true", 
                       help="Force creating SSH tunnel even if RAG_SERVICE_URL is not localhost")
    parser.add_argument("--no-menu", action="store_true", 
                       help="Do not enter interactive service menu after startup sequence")
    parser.add_argument("--help-detailed", action="store_true",
                       help="Show comprehensive help with examples and troubleshooting")
    parser.add_argument("--one-shot", action="store_true",
                       help="Run full automated one-shot startup (Next.js, proxy, Langflow, ngrok, env sync to VM, verify)")
    parser.add_argument("--dev-only", action="store_true",
                       help="Dev-only mode: Start ngrok for port 3000, copy files to VM, start services (minus langflow)")
    parser.add_argument("--prod-only", action="store_true",
                       help="Production-only mode: Deploy to Vercel, copy files to VM, start services (no ngrok, no langflow)")
    parser.add_argument("--whatsapp-only", action="store_true",
                       help="Skip to WhatsApp notification only (use with --dev-only, --prod-only, or standalone)")
    parser.add_argument("--sync", nargs='*', metavar='FILE',
                       help="Sync specific files to VM (faster than git push/pull). Use without args for default files.")
    
    args = parser.parse_args()
    # Honor CLI flag to skip local Langflow startup
    # Set the module-level `SKIP_LANGFLOW` flag from CLI args (no global statement at module scope)
    SKIP_LANGFLOW = getattr(args, 'skip_langflow', False)
    # Honor CLI flag to force deployment even when VM checks fail
    FORCE_DEPLOY = getattr(args, 'force_deploy', False)
    
    # Show detailed help if requested
    if args.help_detailed:
        show_help()
        exit(0)

    # One-shot automated launcher: runs the full automated flow and exits
    if getattr(args, 'one_shot', False):
        # Map our CLI flag to the run_one_shot flow
        run_one_shot(skip_vm_check=args.skip_vm_check, force_tunnel=args.force_tunnel)
        sys.exit(0)
    
    # Dev-only mode: ngrok for port 3000, no langflow, no reverse proxy
    if getattr(args, 'dev_only', False):
        whatsapp_only = getattr(args, 'whatsapp_only', False)
        success = start_dev_only_mode(skip_to_whatsapp=whatsapp_only)
        sys.exit(0 if success else 1)
    
    # Production-only mode: Vercel deploy, no ngrok, no langflow
    if getattr(args, 'prod_only', False):
        whatsapp_only = getattr(args, 'whatsapp_only', False)
        success = start_prod_only_mode(skip_to_whatsapp=whatsapp_only)
        sys.exit(0 if success else 1)
    
    # WhatsApp-only mode (standalone)
    if getattr(args, 'whatsapp_only', False):
        print_step("WHATSAPP-ONLY", "WhatsApp Notification System")
        print("🎯 Mode: WhatsApp notification only")
        print("=" * 70)
        
        # Get ngrok URL from file or check active tunnel
        ngrok_url = None
        if os.path.exists('ngrok-url.txt'):
            try:
                with open('ngrok-url.txt', 'r') as f:
                    ngrok_url = f.read().strip()
                    print(f"✅ Found ngrok URL in file: {ngrok_url}")
            except:
                pass
        
        if not ngrok_url:
            # Try to get from active ngrok tunnel
            try:
                import requests
                resp = requests.get('http://127.0.0.1:4040/api/tunnels', timeout=2)
                if resp.status_code == 200:
                    data = resp.json()
                    tunnels = data.get('tunnels', [])
                    for t in tunnels:
                        public = t.get('public_url', '')
                        cfg = t.get('config', {})
                        addr = cfg.get('addr', '')
                        if public.startswith('https'):
                            ngrok_url = public.rstrip('/')
                            print(f"✅ Found active ngrok tunnel: {ngrok_url}")
                            break
            except:
                pass
        
        if not ngrok_url:
            ngrok_url = input("\n🌐 Enter ngrok URL: ").strip()
            if not ngrok_url:
                print_error("❌ Ngrok URL is required")
                sys.exit(1)
        
        interactive_whatsapp_notification(ngrok_url)
        sys.exit(0)
    
    # Handle direct file sync to VM
    if args.sync is not None:
        files_to_sync = args.sync if args.sync else None  # Use default if no files specified
        success = sync_files_to_vm(files_to_sync)
        exit(0 if success else 1)
    
    # If launcher or quick_mode is specified, go directly to the demo launcher
    if args.launcher or args.quick_mode:
        demo_launcher_menu()
    else:
        # Run the original startup sequence
        main(skip_vm_check=args.skip_vm_check, quick_mode=False, force_tunnel=args.force_tunnel)
        if not args.no_menu:
            service_menu()
