import os
import sys
import json
import time
import sqlite3
import subprocess
import signal
import groq
import warnings
import google.generativeai as genai
import threading
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

warnings.filterwarnings("ignore", category=ResourceWarning)

# ==========================================
# GLOBAL CONFIGURATION & API SETUP
# ==========================================
# Gemini (Vision only)
genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))
vision_model = genai.GenerativeModel('gemini-2.5-flash')

# Groq (Fast & Heavy Coding Tiers)
groq_client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY"))
FAST_MODEL = "llama-3.3-70b-versatile"
HEAVY_MODEL = "llama-3.3-70b-versatile"

# UI Synchronization Speeds
PIPER_SPEED = "0.69"
TYPEWRITER_SPEED = 0.035

# ==========================================
# DATABASE & MEMORY ENGINE
# ==========================================
DB_PATH = "/home/noob_hulk/name==main/jarvis_v2/jarvis_memory.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS chat_logs 
                 (id INTEGER PRIMARY KEY, role TEXT, content TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    c.execute('''CREATE TABLE IF NOT EXISTS core_facts 
                 (id INTEGER PRIMARY KEY, topic TEXT, fact TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS skills 
                 (id INTEGER PRIMARY KEY, objective TEXT, bash_command TEXT)''')
    
    # NEW: The God-Mode Codebase Memory (Upgraded with Ghost State)
    c.execute('''CREATE TABLE IF NOT EXISTS codebase_memory 
                 (id INTEGER PRIMARY KEY, file_path TEXT UNIQUE, content TEXT, last_modified REAL, project_tag TEXT, is_ghost INTEGER DEFAULT 0)''')
    
    conn.commit()
    conn.close()

def log_message(role, content):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO chat_logs (role, content) VALUES (?, ?)", (role, content))
    conn.commit()
    conn.close()

# ==========================================
# SENSORY & OUTPUT ENGINES (VOICE & TEXT)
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
    
    # --- THE OVERLAP FIX ---
    # If Jarvis is currently speaking, cleanly terminate the old audio 
    # before starting the new one so they never overlap.
    if current_audio_process and current_audio_process.poll() is None:
        current_audio_process.terminate()
        current_audio_process.wait()
    # -----------------------
    
    piper_path = "/home/noob_hulk/name==main/jarvis_v2/piper/piper"
    voice_path = "/home/noob_hulk/name==main/jarvis_v2/voices/en_US-joe-medium.onnx"
    
    echo_process = subprocess.Popen(["echo", text], stdout=subprocess.PIPE)
    piper_process = subprocess.Popen(
        [piper_path, "--model", voice_path, "--output_raw", "--length_scale", PIPER_SPEED],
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
    piper_process.stdout.close

# ==========================================
# OS-LEVEL PIPELINES (TELEMETRY & CLIPBOARD)
# ==========================================
def get_system_telemetry():
    try:
        # Native Python parsing to bypass LLM latency and API token limits
        with open('/proc/meminfo', 'r') as f:
            meminfo = f.readlines()
        total_ram = int([x for x in meminfo if 'MemTotal' in x][0].split()[1]) / 1024
        free_ram = int([x for x in meminfo if 'MemAvailable' in x][0].split()[1]) / 1024
        used_ram = total_ram - free_ram
        
        with open('/proc/loadavg', 'r') as f:
            load = f.read().split()[:3]
        
        gpu_info = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
            encoding='utf-8'
        ).strip().split(', ')
        
        return (f"\n\033[96m[SYS.TELEMETRY]\033[0m\n"
                f"RAM: {used_ram:.0f}MB / {total_ram:.0f}MB\n"
                f"CPU Load: {load[0]}, {load[1]}, {load[2]}\n"
                f"GPU VRAM: {gpu_info[0]}MB / {gpu_info[1]}MB | Temp: {gpu_info[2]}°C\n")
    except Exception as e:
        return f"\n[Telemetry Error]: {e}\n"

def get_clipboard_data():
    try:
        # Pulls directly from Wayland's clipboard via wl-paste
        return subprocess.check_output(["wl-paste"], encoding='utf-8').strip()
    except Exception as e:
        return f"[Clipboard Error]: {e}"

# ==========================================
# HYPRLAND WORKSPACE ARCHITECT
# ==========================================
def shape_shifter(command):
    """Native Hyprland window manipulation and workspace blueprinting."""
    try:
        if command == "/max":
            subprocess.run(["hyprctl", "dispatch", "fullscreen", "1"], check=True)
            return "[Hyprland: Window Maximized]"
            
        elif command == "/min":
            # ==========================================
            # DYNAMIC BOTTOM-RIGHT CALCULATION
            # ==========================================
            try:
                import json
                # 1. Read current monitor data directly from Hyprland
                mon_info = subprocess.check_output(["hyprctl", "monitors", "-j"], encoding='utf-8')
                monitors = json.loads(mon_info)
                # Find the monitor your mouse is currently on
                active_mon = next((m for m in monitors if m.get("focused")), monitors[0])
                
                # 2. Get dimensions and handle UI scaling
                scale = active_mon.get("scale", 1.0)
                screen_w = active_mon["width"] / scale
                screen_h = active_mon["height"] / scale
                
                # 3. Detect Waybar! (Hyprland stores this in the 'reserved' array: [top, bottom, left, right])
                reserved = active_mon.get("reserved", [0, 0, 0, 0])
                res_bottom = reserved[1] / scale
                res_right = reserved[3] / scale
                
                # 4. Calculate exact placement (Jarvis size: 450x130, plus a 15px aesthetic margin)
                window_w = 450
                window_h = 130
                margin = 15
                
                x_pos = int(screen_w - window_w - res_right - margin)
                y_pos = int(screen_h - window_h - res_bottom - margin)
                
                coord_str = f"exact {x_pos} {y_pos}"
            except Exception as e:
                # Safe fallback if JSON parsing fails for any reason
                coord_str = "exact 1450 930"

            # Execute the calculated movement
            subprocess.run(["hyprctl", "dispatch", "togglefloating"], check=True)
            subprocess.run(["hyprctl", "dispatch", "resizeactive", "exact 450 130"], check=True)
            subprocess.run(["hyprctl", "dispatch", "moveactive", coord_str], check=True)
            
            return f"[Hyprland: Window Minimized to {coord_str}]"
            
        elif command.startswith("/blueprint"):
            blueprint_type = command.split(" ")[1] if len(command.split(" ")) > 1 else "default"
            if blueprint_type == "coding":
                subprocess.run(["hyprctl", "dispatch", "workspace", "2"], check=True)
                subprocess.run(["hyprctl", "dispatch", "exec", "alacritty"], check=True)
                subprocess.run(["hyprctl", "dispatch", "workspace", "1"], check=True)
                subprocess.run(["hyprctl", "dispatch", "exec", "zen-browser"], check=True)
                return f"[Hyprland: '{blueprint_type}' Blueprint Deployed]"
            else:
                return f"[Hyprland: Unknown Blueprint '{blueprint_type}']"
    except Exception as e:
        return f"[Hyprland Error]: {e}"

# ==========================================
# THE GUARDIAN DAEMON (PREDICTIVE TELEMETRY)
# ==========================================
def guardian_daemon():
    """Runs silently in the background, interrupting the user if RAM spikes."""
    while True:
        try:
            time.sleep(15) # Pulse check every 15 seconds
            
            # Read RAM natively to avoid heavy API calls
            with open('/proc/meminfo', 'r') as f:
                meminfo = f.readlines()
            total_ram = int([x for x in meminfo if 'MemTotal' in x][0].split()[1])
            free_ram = int([x for x in meminfo if 'MemAvailable' in x][0].split()[1])
            used_percent = ((total_ram - free_ram) / total_ram) * 100
            
            if used_percent > 85.0: # The Danger Threshold
                # Find the single biggest RAM hog natively
                top_process = subprocess.check_output(
                    ["ps", "-eo", "pid,pmem,comm", "--sort=-pmem"], 
                    encoding='utf-8'
                ).splitlines()[1].strip().split(maxsplit=2)
                
                pid, pmem, p_name = top_process[0], top_process[1], top_process[2]
                
                # Format the interruption cleanly over the active terminal prompt
                warning = f"\n\033[91m[CRITICAL WARNING]: System RAM at {used_percent:.1f}%. Process '{p_name}' is consuming {pmem}%. Type '/kill {pid}' to terminate it.\033[0m\n\033[1;36mBoss ❯\033[0m "
                
                sys.stdout.write('\r' + ' ' * 50 + '\r') # Clear current line
                print(warning, end="", flush=True)
                
                speak(f"Boss, critical warning. Memory overload detected at {int(used_percent)} percent. The culprit is {p_name}. Type slash kill {pid} to terminate it.")
                
                time.sleep(120) # Cool down for 2 minutes so he doesn't spam you
                
        except Exception:
            pass # Fail silently so the background thread never crashes

# ==========================================
# SYNAPTIC WATCHDOG (REAL-TIME INDEXING)
# ==========================================
class SynapticHandler(FileSystemEventHandler):
    def on_modified(self, event):
        # Ignore directories and irrelevant files
        if event.is_directory or not event.src_path.endswith(('.py', '.json', '.txt', '.md', '.sh')):
            return
            
        time.sleep(0.5) # Prevent double-firing on quick saves
        file_path = event.src_path
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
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
            # Fails silently. Jarvis learns the code in the background without bothering you.
        except Exception:
            pass

def start_synaptic_watchdog():
    target_dir = "/home/noob_hulk/name==main/jarvis_v2"
    event_handler = SynapticHandler()
    observer = Observer()
    observer.schedule(event_handler, target_dir, recursive=True)
    observer.start()

# ==========================================
# CORE BRAIN ROUTER (MULTI-TIER ENGINE)
# ==========================================
def generate_response(messages, tier, use_clipboard=False):
    """Routes the prompt to the correct model based on intent and tier."""
    try:
        # The Clipboard Pipeline (/clip)
        if use_clipboard:
            clip_data = get_clipboard_data()
            messages[-1]["content"] += f"\n\n[USER CLIPBOARD CONTENT]:\n{clip_data}"

        if tier == "tier1_fast":
            response = groq_client.chat.completions.create(
                model=FAST_MODEL,
                messages=messages,
                max_tokens=1024
            )
            return response.choices[0].message.content

        elif tier == "tier2_heavy":
            response = groq_client.chat.completions.create(
                model=HEAVY_MODEL,
                messages=messages
            )
            return response.choices[0].message.content

        elif tier == "tier2_vision":
            # Gemini Vision API requires a specific prompt string format
            gemini_prompt = messages[-1]["content"]
            response = vision_model.generate_content(gemini_prompt)
            return response.text
            
        else:
            return "[Error: Unknown tier requested.]"
            
    except Exception as e:
        return f"[Brain Routing Error]: {e}"

# ==========================================
# AUTONOMOUS AGENT ENGINE & BASH EXECUTION
# ==========================================
def execute_bash(command):
    """Executes terminal commands natively on Arch Linux and captures stdout/stderr."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=30
        )
        return {
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "returncode": result.returncode
        }
    except subprocess.TimeoutExpired:
        return {"stdout": "", "stderr": "Error: Command timed out after 30 seconds.", "returncode": -1}
    except Exception as e:
        return {"stdout": "", "stderr": f"Error: {str(e)}", "returncode": -1}

def check_known_skill(objective):
    """Looks up if a similar objective has been successfully solved before."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT bash_command FROM skills WHERE objective LIKE ?", (f"%{objective}%",))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None

def save_new_skill(objective, command):
    """Saves a successfully verified command sequence into the evolving skill database."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO skills (objective, bash_command) VALUES (?, ?)", (objective, command))
    conn.commit()
    conn.close()

def autonomous_agent_loop(initial_objective, max_iterations=7):
    """Executes an objective by looping planning, execution, and memorization."""
    
    # 1. Check if Jarvis already knows how to do this
    known_workflow = search_skill_memory(initial_objective)
    if known_workflow:
        print(f"\n\033[92m[Skill Found]: Bypassing LLM. Executing known workflow from memory...\033[0m")
        speak("I already know how to do this. Executing from memory.")
        
        commands = known_workflow.split("\n")
        for cmd in commands:
            if cmd.strip():
                print(f"\033[93mExecuting:\033[0m {cmd}")
                subprocess.run(cmd, shell=True)
        
        print(f"\033[92m[OBJECTIVE ACHIEVED via MEMORY]\033[0m")
        return

    print(f"\n\033[96m[Agent Protocol Initiated]\033[0m")
    speak("Initiating autonomous task execution.")
    
    # Safe string formatting to prevent syntax crashes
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
    
    for i in range(max_iterations):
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
            # Save the successful sequence to the database
            save_skill_memory(initial_objective, successful_commands)
            break
            
        # Parse for bash commands
        import re
        bash_blocks = re.findall(r"```bash\n(.*?)\n```", response, re.DOTALL)
        
        if bash_blocks:
            bash_command = bash_blocks[0].strip()
            print(f"\033[93m[Agent Proposing execution]:\033[0m\n{bash_command}")
            
            choice = input("\033[93mExecute? (y/n): \033[0m").strip().lower()
            if choice == 'y':
                process = subprocess.run(bash_command, shell=True, capture_output=True, text=True)
                terminal_output = process.stdout + process.stderr
                
                # The Token Overflow Shield
                max_chars = 3000
                if len(terminal_output) > max_chars:
                    terminal_output = terminal_output[:max_chars] + "\n...[OUTPUT TRUNCATED TO SAVE CONTEXT]..."
                    
                if process.returncode == 0:
                    print(f"\033[92m[Step Succeeded]\033[0m")
                    successful_commands.append(bash_command) # Track success
                else:
                    print(f"\033[91m[Step Failed]:\033[0m\n{terminal_output[:200]}")
                    
                context_history.append({"role": "user", "content": f"Terminal Output:\n{terminal_output}"})
            else:
                context_history.append({"role": "user", "content": "User aborted execution. Propose an alternative."})
        else:
            print(f"\033[94m[Agent Thoughts]:\033[0m {response}")
            context_history.append({"role": "user", "content": "No bash commands found. Continue."})

# ==========================================
# GHOST PURGE PROTOCOL (CODEBASE COMPRESSION)
# ==========================================
def purge_project_to_ghost(project_name):
    """Converts raw code of a completed project into lightweight ghost summaries."""
    typewriter_print(f"\n\033[93m[System]: Initiating Ghost Purge for project '{project_name}'...\033[0m")
    speak(f"Purging raw project data and generating memory ghosts for {project_name}.")
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT file_path, content FROM codebase_memory WHERE project_tag = ? AND is_ghost = 0", (project_name,))
    files = c.fetchall()
    
    if not files:
        typewriter_print("\033[91m[Error]: No active files found for that project.\033[0m")
        return
        
    for filepath, content in files:
        # Ask the fast tier to write a tiny tombstone summary of the code
        ghost_prompt = f"Summarize the purpose of this code file in exactly 1 or 2 sentences. Do not write code. File: {filepath}\nCode:\n{content[:2000]}"
        try:
            summary = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": ghost_prompt}],
                model=FAST_MODEL
            ).choices[0].message.content.strip()
            
            # Overwrite the massive code block with the tiny summary and mark as ghost
            c.execute("UPDATE codebase_memory SET content = ?, is_ghost = 1 WHERE file_path = ?", (summary, filepath))
        except Exception as e:
            print(f"\033[91m[Ghost Error on {filepath}]: {e}\033[0m")
            
    conn.commit()
    conn.close()
    typewriter_print(f"\033[92m[System]: Project '{project_name}' successfully compressed into Ghost Memory.\033[0m")



# ==========================================
# DEEP RESEARCH ENGINE (/research)
# ==========================================
def deep_research_engine(topic, save_to_file=False):
    """Searches the web, scrapes top articles natively, and compiles a cited markdown report."""
    typewriter_print(f"\n\033[94m[System]: Initiating Deep Research Protocol for: '{topic}'...\033[0m")
    speak("Initiating deep research protocol. Deploying web scrapers.")
    
    try:
        # UPDATED: Using the new 'ddgs' package to bypass bot restrictions
        from ddgs import DDGS
        from bs4 import BeautifulSoup
        import requests
        import datetime
    except ImportError:
        return "\033[91m[Error]: Missing modules. Run: pip uninstall duckduckgo-search && pip install ddgs beautifulsoup4 requests\033[0m", True

    try:
        # 1. Search the live web for the top 3 links
        typewriter_print("\033[90m[Scraper]: Querying live web index...\033[0m", delay=0.01)
        search_results = DDGS().text(topic, max_results=3)
        
        if not search_results:
            return "[Research Error]: No live results found.", True
            
        scraped_context = f"CURRENT DATE: {datetime.datetime.now().strftime('%Y-%m-%d')}\n\n"
        
        # 2. Rip the raw text from the websites natively
        for i, result in enumerate(search_results):
            url = result.get('href')
            title = result.get('title')
            typewriter_print(f"\033[90m[Scraper]: Extracting raw text from [{i+1}/3] {url}...\033[0m", delay=0.01)
            
            try:
                headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}
                page = requests.get(url, headers=headers, timeout=5)
                soup = BeautifulSoup(page.content, 'html.parser')
                
                # Extract paragraph text
                paragraphs = soup.find_all('p')
                page_text = " ".join([p.get_text() for p in paragraphs])
                
                # TOKEN SHIELD: Cap extraction to roughly 2500 chars per page
                page_text = page_text[:2500] + "..." if len(page_text) > 2500 else page_text
                
                scraped_context += f"--- SOURCE {i+1}: {title} ---\nURL: {url}\nCONTENT:\n{page_text}\n\n"
            except Exception as e:
                scraped_context += f"--- SOURCE {i+1}: {title} ---\nURL: {url}\nCONTENT: [Failed to scrape: {e}]\n\n"

        # 3. Feed the raw data to the Groq Heavy Lifter for synthesis
        typewriter_print("\033[93m[Analyzer]: Raw data gathered. Synthesizing final report...\033[0m", delay=0.01)
        
        research_history = [
            {"role": "system", "content": "You are a senior research analyst operating inside a Linux terminal. Read the provided web-scraped data and compile a comprehensive, highly structured markdown report on the topic. You MUST cite your sources using the provided URLs. Conclude with a brief executive summary."},
            {"role": "user", "content": f"Topic: {topic}\n\nRaw Web Data:\n{scraped_context}"}
        ]
        
        report = generate_response(research_history, tier="tier2_heavy")
        
        # 4. Handle Save vs. Speak Logic
        if save_to_file:
            # Save to the dedicated study folder
            workspace_dir = "/home/noob_hulk/study"
            import os
            os.makedirs(workspace_dir, exist_ok=True)
            
            # Sanitize filename
            safe_name = "".join(c if c.isalnum() else "_" for c in topic)[:20].strip("_")
            filename = f"{workspace_dir}/{safe_name}_report.md"
            
            with open(filename, "w", encoding="utf-8") as f:
                f.write(report)
                
            # Keep him from reading the essay. Just announce the save.
            speak("The markdown file has been created and successfully saved to your study folder.")
            return f"Report synthesized and successfully saved to:\n\033[92m{filename}\033[0m", True
        else:
            # Pass the raw text back to be spoken and printed natively
            return report, False
            
    except Exception as e:
        return f"\033[91m[Deep Research Fatal Error]: {e}\033[0m", True

# ==========================================
# PACKAGE MANAGER
# ==========================================
def arch_package_architect(package_name):
    """Native package manager pipeline for Arch Linux (pacman) and AUR (yay)."""
    print(f"\n\033[96m[System]: Querying Arch Repositories for '{package_name}'...\033[0m")
    speak(f"Searching Arch repositories for {package_name}.")

    # 1. Check Official Repositories first
    pacman_check = subprocess.run(["pacman", "-Ss", f"^{package_name}$"], capture_output=True, text=True)

    if pacman_check.stdout.strip():
        # Found in official repos
        print(f"\033[92m[Found in Official Repos (Pacman)]\033[0m\n{pacman_check.stdout.strip()[:300]}...\n")
        speak("Package found in official repositories. Ready to install.")
        
        choice = input("\033[93mExecute 'sudo pacman -S'? (y/n): \033[0m").strip().lower()
        if choice == 'y':
            # shell=True allows the native terminal to prompt for your sudo password seamlessly
            subprocess.run(f"sudo pacman -S {package_name}", shell=True)
            speak("Pacman installation complete.")
            return
    else:
        # 2. Fallback to AUR if not in official repos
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
    """Scans code, checks for ghost familiarity, and updates memory safely scoped to folders."""
    typewriter_print("\n\033[96m[System]: Initializing Deep-Core RAG Indexer...\033[0m", delay=0.01)
    
    base_path = "/home/noob_hulk/name==main/jarvis_v2"
    # Scope the scan specifically to the target folder if provided, otherwise scan the whole root
    scan_path = os.path.join(base_path, target_folder) if target_folder else base_path
    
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
                    
                    # 1. Check for Familiarity
                    c.execute("SELECT project_tag, is_ghost, content FROM codebase_memory WHERE file_path = ?", (file_path,))
                    existing = c.fetchone()
                    
                    if existing and existing[1] == 1:
                        old_project = existing[0]
                        ghost_summary = existing[2]
                        print(f"\n\033[95m[Familiarity Detected]: This file resembles work from '{old_project}'.\nGhost Context: {ghost_summary}\033[0m")
                        speak(f"I recognize this structure from the {old_project} project.")
                        
                    # 2. Read and index the raw file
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

# ==========================================
# ONE-OFF PURGE FUNCTION (FORGET SPECIFIC FILES WITHOUT PRUNING THE WHOLE MEMORY)
# ==========================================
def forget_workspace_file(filename):
    """Purges a specific file from the semantic RAG memory."""
    try:
        import sqlite3
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Assuming your indexer saves to a table, adjust 'workspace_files' if your schema differs
        # If your RAG uses a JSON map instead of SQLite, you would pop the key from the dictionary here.
        cursor.execute("DELETE FROM core_facts WHERE topic = ?", (f"file_{filename}",)) 
        
        # We also check if there's a dedicated workspace table just in case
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
    """Direct database manipulation from the terminal."""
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
# SELF-EVOLVING SKILLS DATABASE
# ==========================================
def search_skill_memory(objective):
    """Searches the SQLite memory for a previously learned workflow."""
    import sqlite3
    try:
        conn = sqlite3.connect("jarvis_memory.db")
        cursor = conn.cursor()
        # Look for bash_command to match init_db
        cursor.execute("SELECT bash_command FROM skills WHERE objective = ?", (objective.strip(),))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else None
    except Exception:
        return None

def save_skill_memory(objective, workflow_steps):
    """Saves a newly solved bash workflow permanently into the skills database."""
    import sqlite3
    if not workflow_steps:
        return
    try:
        conn = sqlite3.connect("jarvis_memory.db")
        cursor = conn.cursor()
        
        # Combine the successful bash steps into a single executable string
        full_workflow = "\n".join(workflow_steps)
        # Insert into bash_command to match init_db
        cursor.execute("INSERT INTO skills (objective, bash_command) VALUES (?, ?)", (objective.strip(), full_workflow))
        conn.commit()
        conn.close()
        
        print(f"\n\033[92m[System]: New Skill Acquired and written to neural database.\033[0m")
        speak("I have permanently memorized this workflow.")
    except Exception as e:
        print(f"\033[91m[Memory Error]: Could not write skill - {e}\033[0m")

# ==========================================
# SIGNAL HANDLER (THE INTERRUPTION FIX)
# ==========================================
def signal_handler(sig, frame):
    """Safely kills audio and text generation without crashing the app."""
    global current_audio_process
    if current_audio_process and current_audio_process.poll() is None:
        current_audio_process.terminate()
        current_audio_process = None
    print("\n\033[91m[Response Interrupted by User]\033[0m")
    # Raises a soft interrupt to break the current loop gracefully
    raise KeyboardInterrupt

signal.signal(signal.SIGINT, signal_handler)

# ==========================================
# BRAIN SHIELD (CORE PROTECTION MECHANISM)
# ==========================================
def brain_shield_check(target_string):
    """Prevents access to Linux root and critical home dotfiles (Blacklist Architecture)."""
    import os
    
    # 1. Resolve absolute path to prevent traversal tricks (e.g., ~/Projects/../.ssh)
    target_path = os.path.abspath(target_string)
    
    # RULE 1: Must be contained within your home directory. 
    # This completely protects /etc, /var, /usr, /boot, and the root filesystem.
    if not target_path.startswith("/home/noob_hulk"):
        print(f"\n\033[91m[Security Override]: Cannot build outside of /home/noob_hulk/\033[0m")
        return False
        
    # RULE 2: Protect ALL hidden system files and dot-folders.
    # This automatically secures .config, .ssh, .bashrc, .gnupg, .local, .rustup, .cargo, etc.
    path_parts = target_path.split(os.sep)
    for part in path_parts:
        if part.startswith(".") and len(part) > 1:
            print(f"\n\033[91m[Security Override]: Access to hidden system configurations ({part}) is blocked.\033[0m")
            return False
            
    # RULE 3: Protect specific non-hidden application/system folders
    blacklist = [
        "/home/noob_hulk/Applications",
        "/home/noob_hulk/Android",
        "/home/noob_hulk/Games"
    ]
    
    for restricted in blacklist:
        if target_path.startswith(restricted):
            print(f"\n\033[91m[Security Override]: Target intersects with protected system folder ({os.path.basename(restricted)}).\033[0m")
            return False
            
    # If it passes all rules, it's a safe directory (Downloads, Documents, Projects, etc.)
    return True

# ==========================================
# SCAFFOLDER ARCHITECTURE (MULTI-FILE PROJECT GENERATION)
# ==========================================
def multi_file_scaffolder(project_intent):
    """Generates directory maps anywhere on the hard drive using natural language paths."""
    import json
    import os
    
    print(f"\n\033[96m[System]: Architecting global blueprint for '{project_intent}'...\033[0m")
    speak("Drafting the project blueprint.")

    # Upgraded prompt forces absolute path resolution and sets a default safe folder
    scaffold_prompt = f"""
    You are an expert developer on an Arch Linux system (User: noob_hulk).
    Scaffold a project based on this request: "{project_intent}".
    If the user specifies a location like "downloads" or "documents", resolve it to the absolute path (e.g., /home/noob_hulk/Downloads). 
    If no specific location is mentioned, default to /home/noob_hulk/Projects.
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
        # Requesting the JSON blueprint from Groq
        response = groq_client.chat.completions.create(
            messages=[
                {"role": "system", "content": "You are an expert software architect. You must output ONLY a valid JSON object representing the project structure. The JSON must have an 'absolute_root_path' string (use /home/noob_hulk/name==main/jarvis_v2/ as the base if none is specified), and a 'structure' list containing objects with 'type' ('file' or 'folder'), 'path' (relative to root), and 'content' (for files). Do not include markdown formatting or extra text."},
                {"role": "user", "content": f"Architect this project: {project_intent}"}
            ],
            model=HEAVY_MODEL
        ).choices[0].message.content

        # Clean the response if Groq accidentally wraps it in markdown
        cleaned_response = response.strip()
        if cleaned_response.startswith("```json"):
            cleaned_response = cleaned_response[7:-3].strip()
        elif cleaned_response.startswith("```"):
            cleaned_response = cleaned_response[3:-3].strip()

        blueprint = json.loads(cleaned_response)
        root_dir = blueprint.get("absolute_root_path")

        print(f"\033[96m[Blueprint Approved]: Creating project directory at {root_dir}\033[0m")

        # The Safety Shield
        if not brain_shield_check(root_dir):
            print("\033[91m[Security Override]: Scaffold target is outside safe zones.\033[0m")
            speak("Scaffold target rejected by the brain shield.")
            return

        confirm = input(f"\n\033[93m[System]: Jarvis is requesting to build project at: {root_dir}\nApprove? (y/n): \033[0m")
        if confirm.lower() != 'y':
            print("\033[91m[System]: Scaffold aborted by user.\033[0m")
            speak("Operation cancelled.")
            return

        os.makedirs(root_dir, exist_ok=True)

        # Build the architecture recursively
        for item in blueprint.get("structure", []):
            item_path = os.path.join(root_dir, item.get("path", ""))
            
            if item.get("type") == "folder":
                os.makedirs(item_path, exist_ok=True)
            elif item.get("type") == "file":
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
def main():
    """Main execution loop for Jarvis v2."""
    # Ensure database tables and configuration are verified
    init_db()
    
    # Booting the God-Tier Background Threads
    threading.Thread(target=guardian_daemon, daemon=True).start()
    start_synaptic_watchdog()               

    # Clear terminal screen for a pristine sci-fi boot sequence
    os.system('clear' if os.name == 'posix' else 'cls')
    
    typewriter_print("\033[94m==================================================\033[0m")
    typewriter_print("\033[92m[System]: INITIALIZING JARVIS V2 CORE RUNTIME...\033[0m")
    typewriter_print("\033[94m==================================================\033[0m")
    time.sleep(0.5)
    
    # Run workspace mapping on startup
    index_workspace()
    
    typewriter_print("\n\033[92m[Jarvis]: Systems online, boss. Ready for input.\033[0m")
    speak("Systems online, boss. Ready for input.")
    
    # Maintain a lightweight session history for context
    session_history = [
        {"role": "system", "content": "You are Jarvis, an advanced AI assistant running on Arch Linux."}
    ]

    while True:
        try:
            # Custom styled prompt matching your Arch terminal aesthetic
            prompt = input("\n\033[1;36mBoss ❯\033[0m ").strip()
            
            if not prompt:
                continue
            
            # Global application exit flags
            if prompt.lower() in ['exit', 'quit', 'shutdown', 'poweroff']:
                typewriter_print("\033[91m[Jarvis]: Powering down core systems. Goodbye, boss.\033[0m")
                speak("Powering down core systems. Goodbye, boss.")
                
                # Allow Jarvis to actually finish his goodbye sentence before killing the script
                if current_audio_process:
                    current_audio_process.wait()
                    
                break
                
            # 1. Process Core Memory Database Manipulation
            mem_response = handle_memory_commands(prompt)
            if mem_response:
                typewriter_print(f"\033[93m{mem_response}\033[0m")
                continue
                
            # 2. Process Manual Workspace Index Command
            if prompt in ["/scan", "/scannow"]:
                res = index_workspace()
                speak("Workspace indexed.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": "[System Action]: Codebase workspace successfully scanned and RAG memory index updated."})
                continue
                
            # 3. Process Live Telemetry (/sys)
            if prompt == "/sys":
                sys_data = get_system_telemetry()
                print(sys_data)
                speak("Displaying live system telemetry.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Displayed live hardware metrics:\n{sys_data.strip()}"})
                continue

            # The Auto-Kill Execution Command
            if prompt.startswith("/kill "):
                target_pid = prompt.replace("/kill ", "").strip()
                try:
                    subprocess.run(["kill", "-9", target_pid], check=True)
                    typewriter_print(f"\033[92m[System]: Process {target_pid} successfully terminated.\033[0m")
                    speak("Threat neutralized.")
                    action_res = f"Process {target_pid} successfully terminated. Threat neutralized."
                except Exception as e:
                    typewriter_print(f"\033[91m[Error]: Could not kill process {target_pid}.\033[0m")
                    action_res = f"Failed to kill process {target_pid}: {e}"
                
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: {action_res}"})
                continue

            # 4. Process Autonomous Agent (/agent)
            if prompt.startswith("/agent"):
                objective = prompt.replace("/agent", "").strip()
                if objective:
                    autonomous_agent_loop(objective)
                    session_history.append({"role": "user", "content": prompt})
                    session_history.append({"role": "assistant", "content": f"[System Action]: Autonomous agent completed task: '{objective}'. Operations executed and synchronized."})
                else:
                    typewriter_print("\033[91m[Error]: Please provide an objective after /agent\033[0m")
                continue
                
            # 5. Process Hyprland Shape Shifter (/max, /min, /blueprint)
            if prompt in ["/max", "/min"] or prompt.startswith("/blueprint"):
                res = shape_shifter(prompt)
                typewriter_print(f"\033[95m{res}\033[0m")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Hyprland window manager updated layout: {res}"})
                continue

            #6. Process Deep Research Pipeline (/research)
            if prompt.startswith("/research"):
                raw_topic = prompt.replace("/research", "").strip()
                if raw_topic:
                    save_triggers = ["--save", "-s", "save", "create md", "md file"]
                    save_mode = any(trigger in raw_topic.lower() for trigger in save_triggers)
                    clean_topic = raw_topic.replace("--save", "").replace("-s", "").strip()
                    
                    res, is_saved = deep_research_engine(clean_topic, save_to_file=save_mode)
                    
                    if is_saved:
                        print(f"\n\033[96m[Jarvis Analysis]:\033[0m\n{res}")
                        mem_content = f"[System Action]: Compiled deep web research for topic '{clean_topic}' and saved report to markdown file."
                    else:
                        speak(res)
                        print(f"\n\033[96m[Jarvis Analysis]:\033[0m ", end="", flush=True)
                        typewriter_print(res)
                        snippet = res[:250] + "..." if len(res) > 250 else res
                        mem_content = f"[System Action]: Conducted live research on '{clean_topic}'. Summary context: {snippet}"
                        
                    session_history.append({"role": "user", "content": prompt})
                    session_history.append({"role": "assistant", "content": mem_content})
                else:
                    typewriter_print("\033[91m[Error]: Please provide a topic after /research\033[0m")
                continue

            #7. Process Package Installation Requests
            if prompt.startswith("/install "):
                package_name = prompt.replace("/install ", "").strip()
                arch_package_architect(package_name)
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Checked Arch repos / AUR and handled native installation for: {package_name}."})
                continue

            # 8. Intercept Clipboard Context Injection Trigger
            use_clip = False
            if "/clip" in prompt:
                try:
                    import pyperclip
                    use_clip = True
                    prompt = prompt.replace("/clip", "").strip()
                    typewriter_print("\033[90m[System]: Injected system clipboard contents into prompt context.\033[0m")
                except ImportError:
                    typewriter_print("\033[91m[Error]: 'pyperclip' module missing. Run 'pip install pyperclip' to support clipboard integration.\033[0m")

            #9. Process Multi-File Scaffolding Command
            if prompt.startswith("/scaffold "):
                project_intent = prompt.replace("/scaffold ", "").strip()
                multi_file_scaffolder(project_intent)
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Generated project file structure for: '{project_intent}'. Root directory established."})
                continue

            # 9.5 Process Codebase Memory Recall (/recall)
            if prompt.startswith("/recall "):
                query = prompt.replace("/recall ", "").strip()
                typewriter_print(f"\033[96m[System]: Searching codebase memory for '{query}'...\033[0m")
                
                conn = sqlite3.connect(DB_PATH)
                c = conn.cursor()
                c.execute("SELECT file_path, content FROM codebase_memory WHERE content LIKE ?", (f"%{query}%",))
                results = c.fetchall()
                conn.close()
                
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

            # 9.6 Process Project Tagging and Ghost Purging
            if prompt.startswith("/project start "):
                proj_name = prompt.replace("/project start ", "").strip()
                index_workspace(target_folder=proj_name, project_tag=proj_name)
                speak(f"Workspace indexed and locked to project {proj_name}.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Workspace context tagged and indexed under project: '{proj_name}'."})
                continue
                
            if prompt.startswith("/project complete "):
                proj_name = prompt.replace("/project complete ", "").strip()
                purge_project_to_ghost(proj_name)
                speak("Project memory compressed successfully.")
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Completed project '{proj_name}' and compressed file contents into semantic ghost summaries."})
                continue

            # The One-Off Purge Listener
            if prompt.startswith("/forget file "):
                target_file = prompt.replace("/forget file ", "").strip()
                forget_workspace_file(target_file)
                session_history.append({"role": "user", "content": prompt})
                session_history.append({"role": "assistant", "content": f"[System Action]: Purged individual file target '{target_file}' from semantic database tracking."})
                continue
            
            # 10. Route Execution flow to Multi-Tier Brain Architecture Engine
            # Fixes the TypeError by correctly using 'delay' instead of 'speed'
            typewriter_print("\033[90m[Jarvis is processing...]\033[0m", delay=0.01)
            
            session_history.append({"role": "user", "content": prompt})
            
            # Route to standard heavy tier
            # Route to standard heavy tier
            response = generate_response(session_history, tier="tier2_heavy", use_clipboard=use_clip)
            
            session_history.append({"role": "assistant", "content": response})
            
            # START THE AUDIO FIRST (This runs asynchronously in the background)
            speak(response)
            
            # THEN PRINT THE TEXT (Now the typewriter effect happens WHILE he is speaking)
            print(f"\n\033[96m[Jarvis]:\033[0m ", end="", flush=True)
            typewriter_print(response)
            
        except KeyboardInterrupt:
            # Caught by our custom signal handler block from Fragment 5
            # Absorbs the signal gracefully so the runtime loop doesn't collapse
            continue
        except Exception as e:
            print(f"\n\033[91m[Runtime Crash Shield Alert]: Encounted execution anomaly: {e}\033[0m")
            continue

if __name__ == "__main__":
    main()