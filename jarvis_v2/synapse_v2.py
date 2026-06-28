import os
import sys
import json
import time
import asyncio
import sqlite3
import subprocess
import signal
import threading
import datetime
import socket
import warnings
from pathlib import Path
import groq
import google.generativeai as genai
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import psutil  # NEW: Native OS Kernel Telemetry

SYSTEM_SHUTDOWN_FLAG = False

warnings.filterwarnings("ignore", category=ResourceWarning)


# ==========================================
# GLOBAL CONFIGURATION & DYNAMIC PATHS
# ==========================================
USER_HOME = os.path.expanduser("~")

# THE FIX: Dynamically gets the exact folder synapse.py is currently sitting in
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WORKSPACE_DIR = os.path.join(USER_HOME, "Projects")
DB_PATH = os.path.join(BASE_DIR, "jarvis_memory.db")
PIPER_PATH = os.path.join(BASE_DIR, "piper", "piper")
VOICE_PATH = os.path.join(BASE_DIR, "voices", "en_US-joe-medium.onnx")

# API Setup
genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))
vision_model = genai.GenerativeModel('gemini-2.5-flash')

groq_client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY"))
FAST_MODEL = "llama-3.3-70b-versatile"
HEAVY_MODEL = "llama-3.3-70b-versatile"


# ==========================================
# NATIVE OS FUNCTION SCHEMAS (PHASE 2)
# ==========================================
JARVIS_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_system_telemetry",
            "description": "Fetches real-time native system metrics including RAM, CPU load averages, and NVIDIA GPU status from the kernel."
        }
    },
    {
        "type": "function",
        "function": {
            "name": "shape_shifter",
            "description": "Controls the Hyprland window manager layout natively via UNIX sockets.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "enum": ["/max", "/min", "/blueprint coding", "/blueprint default"],
                        "description": "The exact window command action layout to deploy."
                    }
                },
                "required": ["command"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "autonomous_agent_loop",
            "description": "CRITICAL: Use ONLY for highly complex terminal execution goals, multi-step code drafting, or file creation on disk. Do NOT use for basic folder listing or file reading questions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "initial_objective": {"type": "string", "description": "The exact high-level action prompt or goal for the terminal agent."}
                },
                "required": ["initial_objective"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "deep_research_engine",
            "description": "Queries live web indices, scrapes markdown/text arrays from top domains, and compiles an analytical research summary report.",
            "parameters": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "The core topic or query to run research scrapers against."},
                    "save_to_file": {"type": "boolean", "description": "True if the user requested a saved markdown file, False otherwise."}
                },
                "required": ["topic", "save_to_file"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "arch_package_architect",
            "description": "Queries official Arch repositories or the AUR via Pacman and Yay to interactively compile and install terminal applications.",
            "parameters": {
                "type": "object",
                "properties": {
                    "package_name": {"type": "string", "description": "The explicit name of the Linux application package to locate."}
                },
                "required": ["package_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "multi_file_scaffolder",
            "description": "Drafts global engineering blueprints, architectural files structures, and full source blocks inside the universal project path.",
            "parameters": {
                "type": "object",
                "properties": {
                    "project_intent": {"type": "string", "description": "The core functional details and system intent of the workspace being created."}
                },
                "required": ["project_intent"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_workspace_files",
            "description": "Natively lists all filenames inside the actively monitored project workspace directory. Trigger this whenever asked about what files are in the folder."
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_workspace_file",
            "description": "Natively reads and returns the text content of a specific file inside the monitored project workspace folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_name": {
                        "type": "string",
                        "description": "The exact name of the file to read (e.g., 'notes.txt' or 'main.py')."
                    }
                },
                "required": ["file_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_codebase_semantics",
            "description": "Queries your local workspace memory using high-dimensional mathematical vector similarity. Trigger this whenever the user asks conceptual questions about how or where things are handled in their code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "semantic_query": {
                        "type": "string",
                        "description": "The conceptual theme, keyword, or feature query describing the code you want to find."
                    }
                },
                "required": ["semantic_query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "smart_launcher",
            "description": "Launches a desktop application or opens a website natively. Can optionally switch to a specific Hyprland workspace before launching.",
            "parameters": {
                "type": "object",
                "properties": {
                    "app_command": {
                        "type": "string",
                        "description": "The exact bash command to run (e.g., 'kitty', 'dolphin', or 'zen-browser https://spotify.com')."
                    },
                    "workspace": {
                        "type": "string",
                        "description": "Optional. The exact target workspace number (e.g., '1', '4') to switch to before launching the app."
                    }
                },
                "required": ["app_command"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "terminate_application",
            "description": "Natively terminates application instances. Can optionally target a specific Hyprland workspace to close apps ONLY in that workspace without touching instances running elsewhere.",
            "parameters": {
                "type": "object",
                "properties": {
                    "app_name": {
                        "type": "string",
                        "description": "The common name or command string of the target application (e.g., 'kitty', 'dolphin', 'zen-browser')."
                    },
                    "workspace": {
                        "type": "string",
                        "description": "Optional. The exact target workspace number (e.g., '3', '1') to limit the termination to."
                    }
                },
                "required": ["app_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "system_shutdown_sequence",
            "description": "Gracefully powers down the Jarvis OS. Trigger this whenever the user expresses a clear intent to end the session or sign off. This includes any variation of 'bye', 'goodbye', 'see ya', or sentences like 'thank you, the issue is fixed now, bye.' Do not trigger for passing mentions, only when the user is clearly leaving or dismissing you."
        }
    }
]

# UI Synchronization Speeds
PIPER_SPEED = "0.69"
TYPEWRITER_SPEED = 0.035

# ==========================================
# CORE KERNEL UTILITIES (HYPRLAND IPC)
# ==========================================
def send_hyprland_command(cmd_string):
    """Natively pipes commands directly into Hyprland's UNIX socket, bypassing subprocess overhead."""
    signature = os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
    if not signature:
        return "[Error: Not running inside a Hyprland session]"
    
    # THE FIX: Dynamically targets the modern XDG_RUNTIME_DIR with a fallback to the legacy /tmp/ folder
    xdg_runtime = os.getenv("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    new_path = f"{xdg_runtime}/hypr/{signature}/.socket.sock"
    legacy_path = f"/tmp/hypr/{signature}/.socket.sock"
    
    sock_path = new_path if os.path.exists(new_path) else legacy_path
    
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(sock_path)
            s.sendall(cmd_string.encode('utf-8'))
            response = s.recv(4096).decode('utf-8')
            return f"[Hyprland Socket Success: {response.strip()}]"
    except Exception as e:
        return f"[Hyprland Socket Error: {e}]"

# ==========================================
# DATABASE & MEMORY ENGINE
# ==========================================
def init_db():
    os.makedirs(BASE_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS chat_logs 
                 (id INTEGER PRIMARY KEY, role TEXT, content TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS core_facts 
                 (id INTEGER PRIMARY KEY, topic TEXT, fact TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS skills 
                 (id INTEGER PRIMARY KEY, objective TEXT, bash_command TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS codebase_memory 
                 (id INTEGER PRIMARY KEY, file_path TEXT UNIQUE, content TEXT, last_modified REAL, project_tag TEXT, is_ghost INTEGER DEFAULT 0)''')
    
    # ==========================================
    # VECTOR SEMANTIC STORAGE INITIALIZATION (PHASE 3)
    # ==========================================
    c.execute('''CREATE TABLE IF NOT EXISTS semantic_workspace_memory (
                     id INTEGER PRIMARY KEY AUTOINCREMENT,
                     file_path TEXT UNIQUE,
                     file_content TEXT,
                     embedding BLOB,  
                     last_updated TEXT
                 )''')
                 
    conn.commit()
    conn.close()

def log_message(role, content):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO chat_logs (role, content) VALUES (?, ?)", (role, content))
    conn.commit()
    conn.close()

# ==========================================
# SEMANTIC EMBEDDING GENERATOR (PHASE 3)
# ==========================================
async def get_embedding(text: str) -> list:
    """Generates a mathematical vector coordinate array using Gemini's embedding engine."""
    try:
        if not text.strip():
            return []
            
        # Offload the Google API network request to a background thread to stay non-blocking
        response = await asyncio.to_thread(
            genai.embed_content,
            model="models/text-embedding-004",
            contents=text,
            task_type="retrieval_document"
        )
        return response.get('embedding', [])
    except Exception as e:
        print(f"\033[91m[Embedding Error]: Failed to map vector space: {e}\033[0m")
        return []

# ==========================================
# SEMANTIC STORAGE INDEXER (PHASE 3)
# ==========================================
async def index_file_semantics(file_path: str):
    """Reads a workspace file, generates its semantic vector, and saves it to the DB."""
    try:
        if not os.path.exists(file_path):
            return

        # Read the file content safely
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        if not content.strip():
            return

        # Generate the high-dimensional coordinate array
        embedding_vector = await get_embedding(content)
        if not embedding_vector:
            return

        # Serialize the array to store safely inside the SQLite table
        serialized_embedding = json.dumps(embedding_vector)
        timestamp = datetime.datetime.now().isoformat()

        # Atomically insert or update the file's semantic fingerprint
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""
            INSERT INTO semantic_workspace_memory (file_path, file_content, embedding, last_updated)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(file_path) DO UPDATE SET
                file_content=excluded.file_content,
                embedding=excluded.embedding,
                last_updated=excluded.last_updated
        """, (file_path, content, serialized_embedding, timestamp))
        
        conn.commit()
        conn.close()
        print(f"\033[90m[Semantic Engine]: Indexed vector fingerprint for {os.path.basename(file_path)}\033[0m")
        
    except Exception as e:
        print(f"\033[91m[Semantic Indexer Error]: Failed to track file mapping: {e}\033[0m")

# ==========================================
# VECTOR SEARCH ENGINE: COSINE SIMILARITY (PHASE 3)
# ==========================================
def calculate_cosine_similarity(vec1, vec2):
    """Calculates the cosine similarity metric between two normalized vectors."""
    if not vec1 or not vec2 or len(vec1) != len(vec2):
        return 0.0
    
    # Calculate dot product and vector magnitudes
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    magnitude1 = sum(a * a for a in vec1) ** 0.5
    magnitude2 = sum(b * b for b in vec2) ** 0.5
    
    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0
        
    return dot_product / (magnitude1 * magnitude2)

async def query_semantic_memory(query_text: str, top_n: int = 3) -> list:
    """Queries the vector DB using semantic similarity and returns matching files."""
    try:
        query_vector = await get_embedding(query_text)
        if not query_vector:
            return []

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT file_path, file_content, embedding FROM semantic_workspace_memory")
        rows = c.fetchall()
        conn.close()

        scored_results = []
        for file_path, content, serialized_embedding in rows:
            if not serialized_embedding:
                continue
                
            # Unpack the JSON string back into a Python vector list
            file_vector = json.loads(serialized_embedding)
            similarity = calculate_cosine_similarity(query_vector, file_vector)
            
            scored_results.append({
                "file_path": file_path,
                "content": content,
                "similarity": similarity
            })

        # Sort files by highest mathematical matching score
        scored_results.sort(key=lambda x: x["similarity"], reverse=True)
        return scored_results[:top_n]

    except Exception as e:
        print(f"\033[91m[Semantic Query Error]: Search calculation failure: {e}\033[0m")
        return []                

# ==========================================
# SENSORY & OUTPUT ENGINES
# ==========================================
# Global tracker for the Ctrl+C kill switch
current_audio_process = None

def typewriter_print(text, delay=TYPEWRITER_SPEED):
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(delay)
    print()

def speak(text):
    global current_audio_process
    
    # If Jarvis is currently speaking, cleanly terminate the old audio 
    # before starting the new one so they never overlap.
    if current_audio_process and current_audio_process.poll() is None:
        current_audio_process.terminate()
        current_audio_process.wait()
    
    try:
        echo_process = subprocess.Popen(["echo", text], stdout=subprocess.PIPE)
        piper_process = subprocess.Popen(
            [PIPER_PATH, "--model", VOICE_PATH, "--output_raw", "--length_scale", PIPER_SPEED],
            stdin=echo_process.stdout,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL
        )
        current_audio_process = subprocess.Popen(
            ["mpv", "--demuxer=rawaudio", "--demuxer-rawaudio-channels=1", "--demuxer-rawaudio-rate=22050", "-"],
            stdin=piper_process.stdout,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        echo_process.stdout.close()
        piper_process.stdout.close()
    except Exception as e:
        print(f"\n[Audio Error]: {e}")

# ==========================================
# NATIVE OS TELEMETRY & CLIPBOARD (TARGET 2)
# ==========================================
def get_system_telemetry():
    """Native Python OS polling. Replaces heavy terminal commands with kernel hooks."""
    try:
        # Native CPU and RAM tracking via psutil (Zero Subprocess Overhead)
        ram = psutil.virtual_memory()
        used_ram_mb = ram.used / (1024 * 1024)
        total_ram_mb = ram.total / (1024 * 1024)
        
        # CPU load average (1, 5, 15 min) read natively from the Unix Kernel
        load1, load5, load15 = os.getloadavg()
        
        # GPU Tracking (Still requires nvidia-smi as it's a proprietary hardware hook)
        try:
            gpu_info = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                encoding='utf-8'
            ).strip().split(', ')
            gpu_str = f"GPU VRAM: {gpu_info[0]}MB / {gpu_info[1]}MB | Temp: {gpu_info[2]}°C"
        except FileNotFoundError:
            gpu_str = "GPU: [NVIDIA drivers not found]"

        return (f"\n\033[96m[SYS.TELEMETRY]\033[0m\n"
                f"RAM: {used_ram_mb:.0f}MB / {total_ram_mb:.0f}MB ({ram.percent}%)\n"
                f"CPU Load: {load1:.2f}, {load5:.2f}, {load15:.2f}\n"
                f"{gpu_str}\n")
    except Exception as e:
        return f"\n[Telemetry Error]: {e}\n"

def get_clipboard_data():
    """Natively accesses the system clipboard via python."""
    try:
        import pyperclip
        return pyperclip.paste()
    except ImportError:
        # Fallback to Wayland hook if pyperclip is missing
        try:
            return subprocess.check_output(["wl-paste"], encoding='utf-8').strip()
        except Exception as e:
            return f"[Clipboard Error]: {e} (Try: pip install pyperclip)"

# ==========================================
# HYPRLAND WORKSPACE ARCHITECT (TARGET 1)
# ==========================================
def shape_shifter(command):
    """Native Hyprland window manipulation via direct kernel sockets."""
    try:
        if command == "/max":
            time.sleep(0.05)
            return send_hyprland_command("dispatch fullscreen 1")
            
        elif command == "/min":
            try:
                # 1. STATE AWARENESS: Read the exact current state of the window
                win_info = subprocess.check_output(["hyprctl", "activewindow", "-j"], encoding='utf-8')
                win_data = json.loads(win_info)
                
                # If it's maximized, turn off fullscreen mode first
                if win_data.get("fullscreen"):
                    send_hyprland_command("dispatch fullscreen 1")
                    time.sleep(0.15) # Wait for un-maximize animation to finish
                    
                # If it's tiled, make it float (prevents toggling floating windows into tiled ones)
                if not win_data.get("floating"):
                    send_hyprland_command("dispatch togglefloating")
                    time.sleep(0.15) # Wait for the pop-out animation to finish
                
                # 2. Dynamic Bottom-Right Calculation
                mon_info = subprocess.check_output(["hyprctl", "monitors", "-j"], encoding='utf-8')
                monitors = json.loads(mon_info)
                active_mon = next((m for m in monitors if m.get("focused")), monitors[0])
                
                scale = active_mon.get("scale", 1.0)
                screen_w = active_mon["width"] / scale
                screen_h = active_mon["height"] / scale
                reserved = active_mon.get("reserved", [0, 0, 0, 0])
                res_bottom = reserved[1] / scale
                res_right = reserved[3] / scale
                
                window_w, window_h, margin = 450, 130, 15
                x_pos = int(screen_w - window_w - res_right - margin)
                y_pos = int(screen_h - window_h - res_bottom - margin)
                coord_str = f"exact {x_pos} {y_pos}"
            except Exception:
                coord_str = "exact 1450 930"

            # 3. Apply the exact geometry now that the window is guaranteed to be floating
            send_hyprland_command("dispatch resizeactive exact 450 130")
            time.sleep(0.05)
            send_hyprland_command(f"dispatch moveactive {coord_str}")
            
            # The Double-Tap: Natively guarantee the Wayland compositor catches the final frame
            time.sleep(0.05)
            send_hyprland_command("dispatch resizeactive exact 450 130")
            send_hyprland_command(f"dispatch moveactive {coord_str}")
            
            return f"[Hyprland: Native Window Minimized to {coord_str}]"
            
        elif command.startswith("/blueprint"):
            blueprint_type = command.split(" ")[1] if len(command.split(" ")) > 1 else "default"
            if blueprint_type == "coding":
                send_hyprland_command("dispatch workspace 2")
                time.sleep(0.05)
                send_hyprland_command("dispatch exec alacritty")
                time.sleep(0.05)
                send_hyprland_command("dispatch workspace 1")
                time.sleep(0.05)
                send_hyprland_command("dispatch exec zen-browser")
                return f"[Hyprland: '{blueprint_type}' Blueprint Natively Deployed]"
            return f"[Hyprland: Unknown Blueprint '{blueprint_type}']"
    except Exception as e:
        return f"[Hyprland Socket Error]: {e}"

# ==========================================
# THE GUARDIAN DAEMON & SMART LAUNCHER
# ==========================================
def guardian_daemon():
    """Runs silently in the background, natively tracking RAM and Thermals."""
    while True:
        try:
            time.sleep(15) # Pulse check every 15 seconds
            
            # 1. Zero-overhead RAM tracking
            ram = psutil.virtual_memory()
            if ram.percent > 85.0: # The Danger Threshold
                top_process = max(psutil.process_iter(['pid', 'name', 'memory_percent']), key=lambda p: p.info['memory_percent'], default=None)
                if top_process:
                    p_name = top_process.info['name']
                    p_pid = top_process.info['pid']
                    p_mem = top_process.info['memory_percent']
                    
                    warning = f"\n\033[91m[CRITICAL WARNING]: System RAM at {ram.percent}%. Process '{p_name}' is consuming {p_mem:.1f}%. Type '/kill {p_pid}' to terminate it.\033[0m\n\033[1;36mBoss ❯\033[0m "
                    
                    sys.stdout.write('\r' + ' ' * 50 + '\r') # Clear current line
                    print(warning, end="", flush=True)
                    speak(f"Boss, critical warning. Memory overload detected at {int(ram.percent)} percent. The culprit is {p_name}.")
                    time.sleep(120) # Cool down for 2 minutes to prevent spam
                    
            # 2. NVIDIA GPU Thermal Tracking
            try:
                gpu_info = subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"], encoding='utf-8').strip()
                gpu_temp = int(gpu_info)
                if gpu_temp > 85: # Thermal Throttle Danger Zone
                    thermal_warn = f"\n\033[91m[THERMAL WARNING]: NVIDIA GPU Temperature critical at {gpu_temp}°C!\033[0m\n\033[1;36mBoss ❯\033[0m "
                    sys.stdout.write('\r' + ' ' * 50 + '\r') 
                    print(thermal_warn, end="", flush=True)
                    speak(f"Thermal warning. G P U temperature is at {gpu_temp} degrees Celsius.")
                    time.sleep(120)
            except Exception:
                pass # Fail silently if nvidia-smi isn't available
                
        except Exception:
            pass 

def smart_launcher(app_command, workspace=None):
    """Intercepts application launches and natively handles Hyprland workspace switching."""
    try:
        # Natively shift the Hyprland workspace if requested
        if workspace:
            print(f"\n\033[95m[Hyprland]: Shifting focus to workspace {workspace}...\033[0m")
            subprocess.run(f"hyprctl dispatch workspace {workspace}", shell=True)
            time.sleep(0.2) # Give the Wayland compositor a split second to render the shift
            
        print(f"\n\033[96m[System]: Pre-flight resource check for '{app_command}'...\033[0m")
        ram = psutil.virtual_memory()
        
        if ram.percent > 80.0:
            print(f"\033[93m[Interceptor]: RAM bottleneck detected ({ram.percent}%). Computing resource shift...\033[0m")
            top_process = max(psutil.process_iter(['pid', 'name', 'memory_percent']), key=lambda p: p.info['memory_percent'], default=None)
            
            if top_process:
                p_name = top_process.info['name']
                p_pid = top_process.info['pid']
                p_mem = top_process.info['memory_percent']
                
                speak(f"Boss, we are redlining on RAM. I recommend terminating {p_name} before launching.")
                choice = input(f"\033[91m[Intercept]: Kill '{p_name}' (PID: {p_pid}, {p_mem:.1f}% RAM) to free up memory for '{app_command}'? (y/n): \033[0m").strip().lower()
                
                if choice == 'y':
                    try:
                        psutil.Process(p_pid).terminate()
                        print(f"\033[92m[System]: Terminated {p_name}. RAM cleared. Launching {app_command}...\033[0m")
                        subprocess.Popen(app_command, shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return f"[System Action]: Freed {p_mem:.1f}% RAM. Shifted to workspace {workspace or 'current'} and launched '{app_command}'."
                    except Exception as e:
                        return f"[Launch Error]: Failed to terminate target process. Launch aborted. {e}"
                else:
                    print(f"\033[93m[System]: Proceeding with launch under heavy load. Risk of Out-Of-Memory kernel panic.\033[0m")
                    
        subprocess.Popen(app_command, shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"[System Action]: Shifted to workspace {workspace or 'current'} and launched '{app_command}' safely in the background."
        
    except Exception as e:
        return f"[System Error]: Failed to execute smart launch pipeline: {e}"

def terminate_application(app_name, workspace=None):
    """Natively locates and shuts down processes with strict Hyprland spatial awareness."""
    print(f"\n\033[96m[System]: Precision closing application instances matching '{app_name}'...\033[0m")
    try:
        killed_count = 0
        lookup = app_name.lower().strip()
        
        if "terminal" in lookup or "kitty" in lookup:
            targets = ["kitty", "alacritty", "konsole", "gnome-terminal"]
        else:
            targets = [lookup]

        # THE HYPRLAND SPATIAL FILTER
        allowed_pids = None
        if workspace:
            print(f"\033[90m[Hyprland]: Cross-referencing active client PIDs in workspace {workspace}...\033[0m")
            try:
                # Query Hyprland for exactly what windows exist and where they live
                clients_json = subprocess.check_output(["hyprctl", "clients", "-j"], encoding='utf-8')
                clients = json.loads(clients_json)
                # Map only the PIDs that physically exist in the requested workspace
                allowed_pids = [c["pid"] for c in clients if str(c.get("workspace", {}).get("id")) == str(workspace)]
            except Exception as e:
                print(f"\033[91m[Hyprland Error]: Spatial mapping failed. {e}\033[0m")
                return f"[System Error]: Could not map windows to workspace {workspace}."

        # THE ANCESTOR SHIELD
        my_pid = os.getpid()
        try:
            current_proc = psutil.Process(my_pid)
            protected_pids = [my_pid] + [p.pid for p in current_proc.parents()]
        except Exception:
            protected_pids = [my_pid]

        # KERNEL EXECUTION
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                p_name = proc.info['name'].lower()
                p_cmd = " ".join(proc.info['cmdline']).lower() if proc.info['cmdline'] else ""
                p_pid = proc.info['pid']
                
                if any(t in p_name or t in p_cmd for t in targets):
                    # Deflect suicide attempts
                    if p_pid in protected_pids:
                        continue
                        
                    # SPATIAL ENFORCEMENT: If workspace was specified, skip PIDs not in that workspace
                    if allowed_pids is not None and p_pid not in allowed_pids:
                        continue
                        
                    proc.terminate()
                    killed_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
                
        scope = f"in workspace {workspace}" if workspace else "globally"
        
        if killed_count > 0:
            return f"[System Action]: Successfully located and natively terminated {killed_count} active instances matching '{app_name}' {scope}."
        else:
            return f"[System Warning]: No unprotected active processes found matching '{app_name}' {scope}."
            
    except Exception as e:
        return f"[System Error]: Failed to close application infrastructure cleanly: {e}"

# ==========================================
# SYNAPTIC WATCHDOG (REAL-TIME INDEXING)
# ==========================================
class SynapticHandler(FileSystemEventHandler):
    def on_modified(self, event):
        # Ignore directories and irrelevant files
        if event.is_directory or not event.src_path.endswith(('.py', '.json', '.txt', '.md', '.sh')):
            return
            
        # INSTANT VISUAL FEEDBACK: Prove the live kernel hooks are listening
        print(f"\n\033[93m[Watchdog Daemon]: Change caught live in '{os.path.basename(event.src_path)}'!\033[0m")
        
        time.sleep(0.1) # Tight debounce to stop quick-save double firing
        file_path = event.src_path
        
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            last_mod = os.path.getmtime(file_path)
            
            # Thread-safe SQLite injection
            conn = sqlite3.connect(DB_PATH, timeout=10)
            c = conn.cursor()
            c.execute('''INSERT INTO codebase_memory (file_path, content, last_modified, is_ghost) 
                         VALUES (?, ?, ?, 0) 
                         ON CONFLICT(file_path) DO UPDATE SET 
                         content=excluded.content, last_modified=excluded.last_modified, is_ghost=0''', 
                      (file_path, content, last_mod))
            conn.commit()
            conn.close()
            
            # Fire our fresh vector indexing pipeline in the running event loop
            try:
                loop = asyncio.get_running_loop()
                if loop.is_running():
                    asyncio.run_coroutine_threadsafe(index_file_semantics(file_path), loop)
            except RuntimeError:
                pass 
                
        except Exception as e:
            print(f"\033[91m[Watchdog Sync Error]: Failed to update local records: {e}\033[0m")

def start_synaptic_watchdog():
    """Runs natively on a background thread to index codebase changes in real-time."""
    event_handler = SynapticHandler()
    observer = Observer()
    # Now dynamically watches the universal project directory instead of a hardcoded path
    observer.schedule(event_handler, WORKSPACE_DIR, recursive=True)
    observer.start()

# ==========================================
# BACKGROUND CONTEXT COMPRESSOR (PHASE 2)
# ==========================================
async def compress_context_window(session_history, threshold=14):
    """Asynchronously condenses intermediate chat blocks to maintain a rolling context window."""
    # We ignore the very first system prompt (index 0) and count conversational turns
    if len(session_history) <= threshold:
        return session_history

    print("\033[90m[Memory Daemon]: Context threshold breached. Compressing historical memory... \033[0m")
    
    # Preserve the global system rules anchor at index 0
    system_instruction = session_history[0]
    
    # Extract the chunk of older messages to compress (e.g., the oldest 6 conversational messages)
    compress_chunk = session_history[1:7]
    # Retain the most recent messages so Jarvis doesn't forget what you just said two seconds ago
    retained_chunk = session_history[7:]
    
    # Format the chunk text for the model to digest
    raw_chunk_text = "\n".join([f"{msg['role'].upper()}: {msg['content']}" for msg in compress_chunk])
    
    compression_prompt = [
        {"role": "system", "content": "You are a core background memory optimization daemon. Compress the following dialogue history into a singular, hyper-dense, bulleted summary paragraph. Retain all crucial engineering choices, directory paths, software package names, and historical operational statuses. Do not lose technical data blocks."},
        {"role": "user", "content": f"Dialogue to compress:\n{raw_chunk_text}"}
    ]
    
    try:
        # Offload compilation of memory to a fast background thread
        response = await asyncio.to_thread(
            groq_client.chat.completions.create,
            model=FAST_MODEL,
            messages=compression_prompt,
            max_tokens=256
        )
        
        summary_paragraph = response.choices[0].message.content
        
        # Build the fresh scrolling context array
        compressed_history = [system_instruction]
        
        # Inject the new compressed systemic memory anchor
        compressed_history.append({
            "role": "system", 
            "content": f"[SYSTEMIC ARCHIVED MEMORY CORE]: This is a compressed record of previous operational dialogue turns to preserve token RAM:\n{summary_paragraph}"
        })
        
        # Re-attach the fresh conversational end-tail
        compressed_history.extend(retained_chunk)
        
        print("\033[92m[Memory Daemon]: Compression successful. Token pipeline optimized natively.\033[0m")
        return compressed_history
        
    except Exception as e:
        print(f"\033[91m[Memory Daemon Error]: Failed to compress context sequence: {e}\033[0m")
        return session_history

# ==========================================
# LIGHTWEIGHT FILESYSTEM TOOLS (PHASE 3)
# ==========================================
def list_workspace_files():
    """Returns a string listing files in the monitored workspace folder."""
    try:
        if not os.path.exists(WORKSPACE_DIR):
            return f"[System]: Workspace folder does not exist at {WORKSPACE_DIR}"
        files = [f for f in os.listdir(WORKSPACE_DIR) if os.path.isfile(os.path.join(WORKSPACE_DIR, f))]
        if not files:
            return f"[System]: The workspace folder at {WORKSPACE_DIR} is currently empty."
        return f"[Workspace Files inside {os.path.basename(WORKSPACE_DIR)}]:\n" + "\n".join([f"- {f}" for f in files])
    except Exception as e:
        return f"[FileSystem Error]: Unable to list directory contents: {e}"

def read_workspace_file(file_name):
    """Safely reads the contents of a specific file inside the workspace folder."""
    try:
        base_name = os.path.basename(file_name)
        target_path = os.path.join(WORKSPACE_DIR, base_name)
        
        if not os.path.exists(target_path):
            return f"[System Error]: File '{base_name}' not found in workspace folder."
            
        with open(target_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        return f"--- CONTENT OF {base_name} ---\n{content}"
    except Exception as e:
        return f"[FileSystem Error]: Failed to read file: {e}"

# ==========================================
# CORE BRAIN ROUTER (MULTI-TIER ENGINE)
# ==========================================
async def generate_response(messages, tier, use_clipboard=False):
    """Routes the prompt to the correct model based on intent, feeding it native tool capabilities."""
    try:
        if use_clipboard:
            clip_data = get_clipboard_data()
            messages[-1]["content"] += f"\n\n[USER CLIPBOARD CONTENT]:\n{clip_data}"

        if tier == "tier1_fast":
            # Offload the blocking Groq network call to a separate thread
            response = await asyncio.to_thread(
                groq_client.chat.completions.create,
                model=FAST_MODEL,
                messages=messages,
                max_tokens=1024
            )
            return response.choices[0].message.content

        elif tier == "tier2_heavy":
            # Pass our system tools directly to the engine's neural context using thread offloading
            response = await asyncio.to_thread(
                groq_client.chat.completions.create,
                model=HEAVY_MODEL,
                messages=messages,
                tools=JARVIS_TOOLS,
                tool_choice="auto"
            )
            
            response_message = response.choices[0].message
            tool_calls = getattr(response_message, 'tool_calls', None)
            
            # If the model opted to use a conversational reply instead of an OS hook
            if not tool_calls:
                return response_message.content

            # ==========================================================
            # THE AMNESIA PATCH: TRUE TOOL OUTPUT RECYCLING
            # ==========================================================
            # Serialize the assistant's tool call request into a clean dictionary format
            tool_calls_list = []
            for tc in tool_calls:
                tool_calls_list.append({
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                })
            
            messages.append({
                "role": "assistant",
                "content": response_message.content or "",
                "tool_calls": tool_calls_list
            })

            # Tool Call Execution Pipeline
            for tool_call in tool_calls:
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)
                
                typewriter_print(f"\033[90m[Engine Hook]: Mathematically executing native tool '{func_name}'...\033[0m", delay=0.01)
                
                tool_output = ""
                
                # Execute your custom Python functions natively
                if func_name == "get_system_telemetry":
                    tool_output = get_system_telemetry()
                    
                elif func_name == "shape_shifter":
                    tool_output = shape_shifter(func_args.get("command"))
                    
                elif func_name == "autonomous_agent_loop":
                    autonomous_agent_loop(func_args.get("initial_objective"))
                    tool_output = "[System Action]: Autonomous operational agent successfully completed task assignments."
                    
                elif func_name == "deep_research_engine":
                    res, _ = await deep_research_engine(func_args.get("topic"), save_to_file=func_args.get("save_to_file"))
                    tool_output = res
                    
                elif func_name == "arch_package_architect":
                    arch_package_architect(func_args.get("package_name"))
                    tool_output = f"[System Action]: Handled packaging repo architectural verification for {func_args.get('package_name')}."
                    
                elif func_name == "multi_file_scaffolder":
                    multi_file_scaffolder(func_args.get("project_intent"))
                    tool_output = "[System Action]: Engineering multi-file workspace blueprint successfully written to disk architecture."

                elif func_name == "smart_launcher":
                    tool_output = smart_launcher(func_args.get("app_command"), func_args.get("workspace"))

                elif func_name == "terminate_application":
                    tool_output = terminate_application(func_args.get("app_name"), func_args.get("workspace"))

                elif func_name == "list_workspace_files":
                    tool_output = list_workspace_files()
                    
                elif func_name == "read_workspace_file":
                    tool_output = read_workspace_file(func_args.get("file_name"))

                elif func_name == "search_codebase_semantics":
                    results = await query_semantic_memory(func_args.get("semantic_query"), top_n=2)
                    if not results:
                        tool_output = "[Semantic Engine]: No conceptually similar files found in workspace memory."
                    else:
                        context_dump = f"[Vector Match Results for '{func_args.get('semantic_query')}']:\n"
                        for match in results:
                            context_dump += f"\nFile: {os.path.basename(match['file_path'])} (Match Score: {match['similarity']:.4f})\n"
                            context_dump += f"Content:\n{match['content'][:1500]}\n"
                        tool_output = context_dump

                elif func_name == "system_shutdown_sequence":
                    print("\n\033[93m[System]: AI OS sign-off protocol initiated...\033[0m")
                    global SYSTEM_SHUTDOWN_FLAG
                    SYSTEM_SHUTDOWN_FLAG = True
                    # Return context so Jarvis can say goodbye before the script officially exits
                    tool_output = "[System Action]: Shutdown sequence engaged. Acknowledge the user's goodbye politely, then the system will physically power down."
                    
                else:
                    tool_output = f"[System Error]: Function '{func_name}' has not been defined inside the execution loop."

                # Append the execution results into the active thread sequence as a formal 'tool' response
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": func_name,
                    "content": tool_output
                })

            # Fire the second pass completion request so Jarvis can review his own system updates
            final_response = await asyncio.to_thread(
                groq_client.chat.completions.create,
                model=HEAVY_MODEL,
                messages=messages
            )
            return final_response.choices[0].message.content

        elif tier == "tier2_vision":
            gemini_prompt = messages[-1]["content"]
            # Offload Gemini vision call to prevent freezing the async loop
            response = await asyncio.to_thread(
                vision_model.generate_content,
                gemini_prompt
            )
            return response.text
            
        else:
            return "[Error: Unknown tier requested.]"
            
    except Exception as e:
        return f"[Brain Routing Error]: {e}"


# ==========================================
# AUTONOMOUS AGENT ENGINE (SKILL & EXECUTION)
# ==========================================
def search_skill_memory(objective):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT bash_command FROM skills WHERE objective = ?", (objective.strip(),))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None
    except Exception:
        return None

def save_skill_memory(objective, workflow_steps):
    if not workflow_steps:
        return
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        full_workflow = "\n".join(workflow_steps)
        cursor.execute("INSERT INTO skills (objective, bash_command) VALUES (?, ?)", (objective.strip(), full_workflow))
        conn.commit()
        conn.close()
        print(f"\n\033[92m[System]: New Skill Acquired and written to neural database.\033[0m")
        speak("I have permanently memorized this workflow.")
    except Exception as e:
        print(f"\033[91m[Memory Error]: Could not write skill - {e}\033[0m")

def autonomous_agent_loop(initial_objective, max_iterations=7):
    """Executes an objective by looping planning, execution, and memorization with a 3-strike failure limiter."""
    known_workflow = search_skill_memory(initial_objective)
    if known_workflow:
        print(f"\n\033[92m[Skill Found]: Bypassing LLM. Executing known workflow from memory...\033[0m")
        speak("I already know how to do this. Executing from memory.")
        for cmd in known_workflow.split("\n"):
            if cmd.strip():
                print(f"\033[93mExecuting:\033[0m {cmd}")
                subprocess.run(cmd, shell=True)
        print(f"\033[92m[OBJECTIVE ACHIEVED via MEMORY]\033[0m")
        return

    print(f"\n\033[96m[Agent Protocol Initiated]\033[0m")
    speak("Initiating autonomous task execution.")
    
    agent_instructions = (
        "You are an autonomous execution agent running on Arch Linux. "
        "You must achieve objectives by outputting single execution blocks "
        "inside standard markdown bash code tags. "
        "After each execution, you will be given the real terminal output. "
        "If an error occurs, analyze it and self-correct your next step until completed. "
        "When fully done, output exactly: '[OBJECTIVE ACHIEVED]'."
    )
    
    context_history = [
        {"role": "system", "content": agent_instructions},
        {"role": "user", "content": f"Objective: {initial_objective}"}
    ]
    
    successful_commands = []
    consecutive_failures = 0  # THE 3-STRIKE LIMITER STATE
    
    for i in range(max_iterations):
        # Trigger the hard safety abort if the script strikes out 3 times in a row
        if consecutive_failures >= 3:
            print(f"\n\033[91m[Agent Loop Aborted]: 3 consecutive terminal execution failures caught. Aborting to prevent loop hallucination.\033[0m")
            speak("Alert: I have struck out with three consecutive command execution failures. Aborting agent loop to preserve system stability.")
            break

        print(f"\033[90m[Agent Loop: Step {i+1}/{max_iterations}]\033[0m")
        try:
            response = groq_client.chat.completions.create(
                messages=context_history,
                model=HEAVY_MODEL
            ).choices[0].message.content
        except Exception as e:
            print(f"\033[91m[Agent Error]: {e}\033[0m")
            break
            
        context_history.append({"role": "assistant", "content": response})
        
        if "[OBJECTIVE ACHIEVED]" in response:
            print(f"\033[92m[Agent]: {response}\033[0m")
            speak("Objective achieved.")
            save_skill_memory(initial_objective, successful_commands)
            break
            
        import re
        bash_blocks = re.findall(r"```bash\n(.*?)\n```", response, re.DOTALL)
        
        if bash_blocks:
            bash_command = bash_blocks[0].strip()
            print(f"\033[93m[Agent Proposing execution]:\033[0m\n{bash_command}")
            
            choice = input("\033[93mExecute? (y/n): \033[0m").strip().lower()
            if choice == 'y':
                process = subprocess.run(bash_command, shell=True, capture_output=True, text=True)
                terminal_output = process.stdout + process.stderr
                
                if len(terminal_output) > 3000:
                    terminal_output = terminal_output[:3000] + "\n...[OUTPUT TRUNCATED]..."
                    
                if process.returncode == 0:
                    print(f"\033[92m[Step Succeeded]\033[0m")
                    successful_commands.append(bash_command)
                    consecutive_failures = 0  # Reset counter to zero on clean execution
                else:
                    print(f"\033[91m[Step Failed]:\033[0m\n{terminal_output[:200]}")
                    consecutive_failures += 1  # Add a failure strike
                    
                context_history.append({"role": "user", "content": f"Terminal Output:\n{terminal_output}"})
            else:
                context_history.append({"role": "user", "content": "User aborted execution. Propose an alternative."})
                consecutive_failures = 0  # Manual skip does not count as a system failure strike
        else:
            print(f"\033[94m[Agent Thoughts]:\033[0m {response}")
            context_history.append({"role": "user", "content": "No bash commands found. Continue."})

# ==========================================
# GHOST PURGE PROTOCOL (CODEBASE COMPRESSION)
# ==========================================
def purge_project_to_ghost(project_name):
    typewriter_print(f"\n\033[93m[System]: Initiating Ghost Purge for '{project_name}'...\033[0m")
    speak(f"Purging raw project data and generating memory ghosts for {project_name}.")
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT file_path, content FROM codebase_memory WHERE project_tag = ? AND is_ghost = 0", (project_name,))
    files = c.fetchall()
    
    if not files:
        typewriter_print("\033[91m[Error]: No active files found for that project.\033[0m")
        return
        
    for filepath, content in files:
        ghost_prompt = f"Summarize the purpose of this code file in exactly 1 or 2 sentences. Do not write code. File: {filepath}\nCode:\n{content[:2000]}"
        try:
            summary = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": ghost_prompt}],
                model=FAST_MODEL
            ).choices[0].message.content.strip()
            
            c.execute("UPDATE codebase_memory SET content = ?, is_ghost = 1 WHERE file_path = ?", (summary, filepath))
        except Exception as e:
            print(f"\033[91m[Ghost Error on {filepath}]: {e}\033[0m")
            
    conn.commit()
    conn.close()
    typewriter_print(f"\033[92m[System]: Project '{project_name}' successfully compressed into Ghost Memory.\033[0m")

# ==========================================
# DEEP RESEARCH ENGINE (/research)
# ==========================================
async def deep_research_engine(topic, save_to_file=False):
    """Native web scraping and synthesis pipeline."""
    typewriter_print(f"\n\033[94m[System]: Initiating Deep Research Protocol for: '{topic}'...\033[0m")
    speak("Initiating deep research protocol. Deploying web scrapers.")
    
    try:
        from ddgs import DDGS
        from bs4 import BeautifulSoup
        import requests
        import datetime
    except ImportError:
        return "\033[91m[Error]: Missing modules. Run: pip install ddgs beautifulsoup4 requests\033[0m", True

    try:
        typewriter_print("\033[90m[Scraper]: Querying live web index...\033[0m", delay=0.01)
        search_results = DDGS().text(topic, max_results=3)
        
        if not search_results:
            return "[Research Error]: No live results found.", True
            
        scraped_context = f"CURRENT DATE: {datetime.datetime.now().strftime('%Y-%m-%d')}\n\n"
        
        for i, result in enumerate(search_results):
            url = result.get('href')
            title = result.get('title')
            typewriter_print(f"\033[90m[Scraper]: Extracting raw text from [{i+1}/3] {url}...\033[0m", delay=0.01)
            
            try:
                headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
                page = requests.get(url, headers=headers, timeout=5)
                soup = BeautifulSoup(page.content, 'html.parser')
                
                paragraphs = soup.find_all('p')
                page_text = " ".join([p.get_text() for p in paragraphs])
                page_text = page_text[:2500] + "..." if len(page_text) > 2500 else page_text
                
                scraped_context += f"--- SOURCE {i+1}: {title} ---\nURL: {url}\nCONTENT:\n{page_text}\n\n"
            except Exception as e:
                scraped_context += f"--- SOURCE {i+1}: {title} ---\nURL: {url}\nCONTENT: [Failed to scrape: {e}]\n\n"

        typewriter_print("\033[93m[Analyzer]: Raw data gathered. Synthesizing final report...\033[0m", delay=0.01)
        
        research_history = [
            {"role": "system", "content": "You are a senior research analyst operating inside a Linux terminal. Read the provided web-scraped data and compile a comprehensive, highly structured markdown report on the topic. You MUST cite your sources using the provided URLs. Conclude with a brief executive summary."},
            {"role": "user", "content": f"Topic: {topic}\n\nRaw Web Data:\n{scraped_context}"}
        ]
        
        # FIXED: Added 'await' here because generate_response is an async function now!
        report = await generate_response(research_history, tier="tier2_heavy")
        
        if save_to_file:
            workspace_dir = os.path.join(USER_HOME, "study")
            os.makedirs(workspace_dir, exist_ok=True)
            safe_name = "".join(c if c.isalnum() else "_" for c in topic)[:20].strip("_")
            filename = os.path.join(workspace_dir, f"{safe_name}_report.md")
            
            with open(filename, "w", encoding="utf-8") as f:
                f.write(report)
                
            speak("The markdown file has been successfully saved to your study folder.")
            return f"Report synthesized and successfully saved to:\n\033[92m{filename}\033[0m", True
        else:
            return report, False
            
    except Exception as e:
        return f"\033[91m[Deep Research Fatal Error]: {e}\033[0m", True
# ==========================================
# NATIVE PACKAGE MANAGER (/install)
# ==========================================
def arch_package_architect(package_name):
    print(f"\n\033[96m[System]: Querying Arch Repositories for '{package_name}'...\033[0m")
    speak(f"Searching Arch repositories for {package_name}.")

    pacman_check = subprocess.run(["pacman", "-Ss", f"^{package_name}$"], capture_output=True, text=True)

    if pacman_check.stdout.strip():
        print(f"\033[92m[Found in Official Repos (Pacman)]\033[0m\n{pacman_check.stdout.strip()[:300]}...\n")
        speak("Package found in official repositories. Ready to install.")
        
        choice = input("\033[93mExecute 'sudo pacman -S'? (y/n): \033[0m").strip().lower()
        if choice == 'y':
            subprocess.run(f"sudo pacman -S {package_name}", shell=True)
            speak("Pacman installation complete.")
            return
    else:
        print("\033[93m[Not found in Pacman. Checking AUR via yay...]\033[0m")
        speak("Not in official repos. Checking the Arch User Repository.")

        yay_check = subprocess.run(["yay", "-Ss", f"^{package_name}$"], capture_output=True, text=True)
        
        if yay_check.stdout.strip():
            print(f"\033[92m[Found in AUR (Yay)]\033[0m\n{yay_check.stdout.strip()[:300]}...\n")
            speak("Package found in the AUR. Ready to build.")
            
            choice = input("\033[93mExecute 'yay -S'? (y/n): \033[0m").strip().lower()
            if choice == 'y':
                subprocess.run(f"yay -S {package_name}", shell=True)
                speak("AUR installation complete.")
                return
        else:
            print("\033[91m[Error]: Package not found in Pacman or AUR.\033[0m")
            speak("I could not find that package in any repository.")

# ==========================================
# RAG ENGINE & MEMORY ROUTING
# ==========================================
def index_workspace(target_folder=None, project_tag=None):
    typewriter_print("\n\033[96m[System]: Initializing Deep-Core RAG Indexer...\033[0m", delay=0.01)
    
    scan_path = os.path.join(WORKSPACE_DIR, target_folder) if target_folder else WORKSPACE_DIR    
    
    if not os.path.exists(scan_path):
        typewriter_print(f"\033[91m[Error]: Directory '{scan_path}' does not exist.\033[0m")
        return

    indexed_files = 0
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    try:
        for root, dirs, files in os.walk(scan_path):
            if '.git' in root or '__pycache__' in root:
                continue
                
            for file in files:
                if file.endswith(('.py', '.json', '.txt', '.md', '.sh', '.html', '.css')):
                    file_path = os.path.join(root, file)
                    last_mod = os.path.getmtime(file_path)
                    
                    c.execute("SELECT project_tag, is_ghost, content FROM codebase_memory WHERE file_path = ?", (file_path,))
                    existing = c.fetchone()
                    
                    if existing and existing[1] == 1:
                        old_project = existing[0]
                        ghost_summary = existing[2]
                        print(f"\n\033[95m[Familiarity Detected]: This file resembles work from '{old_project}'.\nGhost Context: {ghost_summary}\033[0m")
                        speak(f"I recognize this structure from the {old_project} project.")
                        
                    try:
                        with open(file_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                            
                            c.execute('''INSERT INTO codebase_memory (file_path, content, last_modified, project_tag, is_ghost) 
                                         VALUES (?, ?, ?, ?, 0) 
                                         ON CONFLICT(file_path) DO UPDATE SET 
                                         content=excluded.content, last_modified=excluded.last_modified, project_tag=COALESCE(?, project_tag), is_ghost=0''', 
                                      (file_path, content, last_mod, project_tag, project_tag))
                            indexed_files += 1
                    except Exception:
                        continue
                        
        conn.commit()
        typewriter_print(f"\033[92m[System]: Memory updated. {indexed_files} files ingested from {os.path.basename(scan_path)}.\033[0m")
        if project_tag:
            typewriter_print(f"\033[93m[System]: Files actively tagged to project: '{project_tag}'\033[0m")
    except Exception as e:
        print(f"\033[91m[Index Error]: {e}\033[0m")
    finally:
        conn.close()

def forget_workspace_file(filename):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM core_facts WHERE topic = ?", (f"file_{filename}",)) 
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='workspace_index'")
        if cursor.fetchone():
            cursor.execute("DELETE FROM workspace_index WHERE filename = ?", (filename,))
            
        conn.commit()
        conn.close()
        
        print(f"\033[93m[System]: {filename} has been successfully purged from semantic memory.\033[0m")
        speak(f"Purged {filename} from memory.")
    except Exception as e:
        print(f"\033[91m[Memory Error]: Could not purge {filename} - {e}\033[0m")

def handle_memory_commands(prompt):
    if prompt.startswith("remember:"):
        parts = prompt.replace("remember:", "").split("-")
        if len(parts) == 2:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("INSERT INTO core_facts (topic, fact) VALUES (?, ?)", (parts[0].strip(), parts[1].strip()))
            conn.commit()
            conn.close()
            return f"[Memory]: Saved fact about '{parts[0].strip()}'."
    elif prompt.startswith("forget:"):
        topic = prompt.replace("forget:", "").strip()
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM core_facts WHERE topic = ?", (topic,))
        conn.commit()
        conn.close()
        return f"[Memory]: Erased fact about '{topic}'."
    elif prompt == "prune chat":
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM chat_logs")
        conn.commit()
        conn.close()
        return "[Memory]: Chat logs pruned."
    return None

# ==========================================
# SIGNAL HANDLER & BRAIN SHIELD
# ==========================================
def signal_handler(sig, frame):
    global current_audio_process
    if current_audio_process and current_audio_process.poll() is None:
        current_audio_process.terminate()
        current_audio_process = None
    print("\n\033[91m[Response Interrupted by User]\033[0m")
    raise KeyboardInterrupt

signal.signal(signal.SIGINT, signal_handler)

def brain_shield_check(target_string):
    target_path = os.path.abspath(target_string)
    
    if not target_path.startswith(USER_HOME):
        print(f"\n\033[91m[Security Override]: Cannot access or build outside of {USER_HOME}\033[0m")
        return False

    # WHITELIST: Explicit hidden directories Jarvis is allowed to modify for Hyprdots customization
    hyprdots_whitelist = [
        os.path.join(USER_HOME, ".config", "hypr"),
        os.path.join(USER_HOME, ".config", "waybar"),
        os.path.join(USER_HOME, ".config", "rofi"),
        os.path.join(USER_HOME, ".config", "kitty"),
        os.path.join(USER_HOME, ".config", "mako"),
        os.path.join(USER_HOME, ".config", "fastfetch"),
        os.path.join(USER_HOME, ".config", "alacritty")
    ]

    # Verify if the targeted operation falls inside an allowed personalization directory
    is_whitelisted = any(target_path.startswith(allowed_path) for allowed_path in hyprdots_whitelist)

    if not is_whitelisted:
        path_parts = target_path.split(os.sep)
        for part in path_parts:
            if part.startswith(".") and len(part) > 1:
                print(f"\n\033[91m[Security Override]: Access to hidden system configurations ({part}) is blocked.\033[0m")
                return False
            
    blacklist = [
        os.path.join(USER_HOME, "Applications"),
        os.path.join(USER_HOME, "Android"),
        os.path.join(USER_HOME, "Games"),
        os.path.join(USER_HOME, ".ssh"),
        os.path.join(USER_HOME, ".aws")
    ]
    
    for restricted in blacklist:
        if target_path.startswith(restricted):
            print(f"\n\033[91m[Security Override]: Target intersects with protected system folder ({os.path.basename(restricted)}).\033[0m")
            return False
            
    return True

# ==========================================
# SCAFFOLDER ARCHITECTURE
# ==========================================
def multi_file_scaffolder(project_intent):
    print(f"\n\033[96m[System]: Architecting global blueprint for '{project_intent}'...\033[0m")
    speak("Drafting the project blueprint.")

    scaffold_prompt = f"""
    You are an expert developer on an Arch Linux system (User: {os.environ.get('USER', 'boss')}).
    Scaffold a project based on this request: "{project_intent}".
    If the user specifies a location like "downloads" or "documents", resolve it to the absolute path (e.g., {USER_HOME}/Downloads). 
    If no specific location is mentioned, default to {USER_HOME}/Projects.
    Return ONLY a valid JSON object matching the format below. 
    
    Format:
    {{
      "absolute_root_path": "/absolute/path/to/project_directory",
      "files": [
        {{
          "path": "relative/path/to/file.ext",
          "content": "Full source code here..."
        }}
      ]
    }}
    """
    
    try:
        response = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": f"You are an expert software architect. Output ONLY a valid JSON object representing the project structure. The JSON must have an 'absolute_root_path' string (use {BASE_DIR} as the base if none is specified), and a 'files' list containing objects with 'path' (relative to root), and 'content'."},
                {"role": "user", "content": scaffold_prompt}
            ],
            model=HEAVY_MODEL
        ).choices[0].message.content

        cleaned_response = response.strip()
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:-3].strip()
        elif cleaned_response.startswith("```"):
            cleaned_response = cleaned_response[3:-3].strip()

        blueprint = json.loads(cleaned_response)
        root_dir = blueprint.get("absolute_root_path")

        print(f"\033[96m[Blueprint Approved]: Creating project directory at {root_dir}\033[0m")

        if not brain_shield_check(root_dir):
            speak("Scaffold target rejected by the brain shield.")
            return

        confirm = input(f"\n\033[93m[System]: Jarvis is requesting to build project at: {root_dir}\nApprove? (y/n): \033[0m")
        if confirm.lower() != 'y':
            print("\033[91m[System]: Scaffold aborted by user.\033[0m")
            speak("Operation cancelled.")
            return

        os.makedirs(root_dir, exist_ok=True)

        for item in blueprint.get("files", []):
            item_path = os.path.join(root_dir, item.get("path", ""))
            os.makedirs(os.path.dirname(item_path), exist_ok=True)
            with open(item_path, 'w', encoding='utf-8') as f:
                f.write(item.get("content", ""))
            print(f"  + Created: {os.path.basename(item_path)}")

        print(f"\033[92m[Success]: Project successfully built.\033[0m")
        speak("Project scaffolding complete.")

    except json.JSONDecodeError:
        print("\033[91m[Scaffold Error]: AI failed to generate valid JSON.\033[0m")
    except Exception as e:
        print(f"\033[91m[Scaffold Error]: {e}\033[0m")

# ==========================================
# GRAND FINALE: MAIN ORCHESTRATION LOOP
# ==========================================
async def main():
    init_db()
    
    # Keeping the guardian daemon on a separate native thread for OS-level isolation
    threading.Thread(target=guardian_daemon, daemon=True).start()
    start_synaptic_watchdog()               

    os.system('clear' if os.name == 'posix' else 'cls')
    
    typewriter_print("\033[94m==================================================\033[0m")
    typewriter_print("\033[92m[System]: INITIALIZING JARVIS V2 ASYNC DAEMON...\033[0m")
    typewriter_print("\033[94m==================================================\033[0m")
    time.sleep(0.5)
    
    # We will make this natively async in Step 3 (Vector Embeddings)
    index_workspace()
    
    typewriter_print("\n\033[92m[Jarvis]: Async OS online, boss. Non-blocking hooks engaged.\033[0m")
    speak("Systems online boss. Ready for input.")
    
    # ==========================================
    # SYSTEM BOUNDARY DEFINITIONS & COMMAND RULES
    # ==========================================
    JARVIS_SYSTEM_PROMPT = (
        "You are Jarvis, an advanced AI OS companion natively running on the user's Arch Linux workstation (Hyprland).\n"
        "You are highly intelligent, concise, and conversational.\n"
        "SYSTEM DEFAULTS: Terminal is 'kitty', File Manager is 'dolphin', Browser is 'zen-browser'.\n"
        "CRITICAL RULES:\n"
        "1. You must exclusively use the provided native JSON tools (e.g., 'smart_launcher', 'terminate_application') to interact with the system or move windows.\n"
        "2. Do not invent fake tools or output raw JSON strings in chat. Do not output raw bash scripts.\n"
        "3. If a user asks for multiple actions (e.g., opening an app in multiple workspaces), you must actively invoke your 'smart_launcher' tool multiple times in parallel.\n"
        "4. After a tool successfully executes, respond ONLY with a brief, natural confirmation."
    )

    session_history = [
        {"role": "system", "content": JARVIS_SYSTEM_PROMPT}
    ]

    while True:
        try:
            # UNBLOCKING THE THREAD: Yields control to the async event loop while waiting for you to type
            prompt = await asyncio.to_thread(input, "\n\033[1;36mBoss ❯\033[0m ")
            prompt = prompt.strip()
            
            if not prompt:
                continue
            
            if prompt.lower() in ['exit', 'quit', 'shutdown', 'poweroff']:
                typewriter_print("\033[91m[Jarvis]: Powering down async systems. Goodbye, boss.\033[0m")
                speak("Powering down core systems. Goodbye boss.")
                
                if current_audio_process:
                    current_audio_process.wait()
                    
                break
                
            mem_response = handle_memory_commands(prompt)
            if mem_response:
                typewriter_print(f"\033[93m{mem_response}\033[0m")
                continue
                
            if prompt in ["/scan", "/scannow"]:
                # Offloading heavy IO to a separate thread to prevent UI freezing
                res = await asyncio.to_thread(index_workspace)
                speak("Workspace indexed.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": "[System Action]: Codebase workspace successfully scanned and RAG memory index updated."})
                continue

            if prompt.startswith("/kill "):
                target_pid = prompt.replace("/kill ", "").strip()
                try:
                    psutil.Process(int(target_pid)).kill()
                    typewriter_print(f"\033[92m[System]: Process {target_pid} successfully terminated via kernel hook.\033[0m")
                    speak("Threat neutralized.")
                    action_res = f"Process {target_pid} successfully terminated. Threat neutralized."
                except Exception as e:
                    typewriter_print(f"\033[91m[Error]: Could not kill process {target_pid}. {e}\033[0m")
                    action_res = f"Failed to kill process {target_pid}: {e}"
                
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: {action_res}"})
                continue

            if prompt.startswith("/recall "):
                query = prompt.replace("/recall ", "").strip()
                typewriter_print(f"\033[96m[System]: Searching codebase memory for '{query}'...\033[0m")
                
                # DB calls should be non-blocking in a true OS
                def fetch_memory():
                    conn = sqlite3.connect(DB_PATH)
                    c = conn.cursor()
                    c.execute("SELECT file_path, content FROM codebase_memory WHERE content LIKE ?", (f"%{query}%",))
                    results = c.fetchall()
                    conn.close()
                    return results

                results = await asyncio.to_thread(fetch_memory)
                
                if results:
                    context_injection = f"[SYSTEM SILENT INJECTION - CODEBASE RECALL FOR '{query}']\n\n"
                    for filepath, content in results[:2]: 
                        context_injection += f"--- FILE: {filepath} ---\n{content[:3000]}\n\n"
                        
                    session_history.append({"role": "user", "content": context_injection})
                    session_history.append({"role": "assistant", "content": f"[Memory loaded for {query}. Awaiting user instructions.]"})
                    
                    print(f"\n\033[92m[Jarvis]: Code successfully loaded into active memory, boss. Ready for your instructions.\033[0m")
                    speak("Code loaded into active memory. Ready for your instructions.")
                    continue
                else:
                    typewriter_print("\033[93m[System]: No matching code found in memory.\033[0m")
                    continue

            if prompt.startswith("/project start "):
                proj_name = prompt.replace("/project start ", "").strip()
                await asyncio.to_thread(index_workspace, target_folder=proj_name, project_tag=proj_name)
                speak(f"Workspace indexed and locked to project {proj_name}.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Workspace context tagged and indexed under project: '{proj_name}'."})
                continue
                
            if prompt.startswith("/project complete "):
                proj_name = prompt.replace("/project complete ", "").strip()
                await asyncio.to_thread(purge_project_to_ghost, proj_name)
                speak("Project memory compressed successfully.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Completed project '{proj_name}' and compressed file contents into semantic ghost summaries."})
                continue

            if prompt.startswith("/forget file "):
                target_file = prompt.replace("/forget file ", "").strip()
                await asyncio.to_thread(forget_workspace_file, target_file)
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Purged individual file target '{target_file}' from semantic database tracking."})
                continue
            
            # Extract out clipboard flags cleanly before pass-through
            use_clip = False
            if "/clip" in prompt:
                use_clip = True
                prompt = prompt.replace("/clip", "").strip()
                typewriter_print("\033[90m[System]: Injected system clipboard contents natively into prompt context.\033[0m")

            # FALL THROUGH PIEPLINE: Direct execution handling via native tool router
            typewriter_print("\033[90m[Jarvis is processing...]\033[0m", delay=0.01)
            session_history.append({"role": "user", "content": prompt})
            
            # API Generation is now offloaded so background OS ticks can continue
            response = await generate_response(session_history, tier="tier2_heavy", use_clipboard=use_clip)
            
            session_history.append({"role": "assistant", "content": response})

            session_history = await compress_context_window(session_history, threshold=14)
            
            speak(response)
            
            print(f"\n\033[96m[Jarvis]:\033[0m ", end="", flush=True)
            typewriter_print(response)
            
            global SYSTEM_SHUTDOWN_FLAG
            if SYSTEM_SHUTDOWN_FLAG:
                print("\n\n\033[93m[System]: Terminating background daemons and exiting. Goodbye.\033[0m")
                break

        # Exception handling updated to catch asyncio cancellation if needed
        except asyncio.CancelledError:
            break
        except KeyboardInterrupt:
            continue
        except Exception as e:
            print(f"\n\033[91m[Runtime Crash Shield Alert]: Encounted execution anomaly: {e}\033[0m")
            continue

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\033[91m[System]: Hard termination initiated. Goodbye.\033[0m")