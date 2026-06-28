import os
import sys
import json
import socket
import time
import subprocess
import psutil
from core.config import WORKSPACE_DIR, DB_PATH, FAST_MODEL, groq_client

USER_HOME = os.path.expanduser("~")

def send_hyprland_command(cmd_string):
    signature = os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
    if not signature:
        return "[Error: Not running inside a Hyprland session]"
    xdg_runtime = os.getenv("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    new_path = f"{xdg_runtime}/hypr/{signature}/.socket.sock"
    legacy_path = f"/tmp/hypr/{signature}/.socket.sock"
    sock_path = new_path if os.path.exists(new_path) else legacy_path
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.connect(sock_path)
            s.sendall(cmd_string.encode('utf-8'))
            return s.recv(4096).decode('utf-8').strip()
    except Exception as e:
        return f"[Socket Error]: {e}"

def get_system_telemetry():
    try:
        ram = psutil.virtual_memory()
        load1, load5, load15 = os.getloadavg()
        try:
            gpu_info = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                encoding='utf-8'
            ).strip().split(', ')
            gpu_str = f"GPU VRAM: {gpu_info[0]}MB / {gpu_info[1]}MB | Temp: {gpu_info[2]}°C"
        except Exception:
            gpu_str = "GPU: [NVIDIA drivers unavailable]"
        return f"RAM: {ram.used/(1024*1024):.0f}MB / {ram.total/(1024*1024):.0f}MB | CPU Load: {load1:.2f} | {gpu_str}"
    except Exception as e:
        return f"[Telemetry Failure]: {e}"

def shape_shifter(command):
    if command == "/max":
        return send_hyprland_command("dispatch fullscreen 1")
    elif command == "/min":
        try:
            win_info = subprocess.check_output(["hyprctl", "activewindow", "-j"], encoding='utf-8')
            win_data = json.loads(win_info)
            if win_data.get("fullscreen"):
                send_hyprland_command("dispatch fullscreen 1")
                time.sleep(0.1)
            if not win_data.get("floating"):
                send_hyprland_command("dispatch togglefloating")
                time.sleep(0.1)
            coord_str = "exact 1450 930"
            send_hyprland_command("dispatch resizeactive exact 450 130")
            send_hyprland_command(f"dispatch moveactive {coord_str}")
            return "[Hyprland]: Minimized Window to corner overlay space."
        except Exception:
            return "[Hyprland]: Structural math geometry tracking failed."
    return f"[Hyprland]: Action '{command}' executed."

def brain_shield_check(target_string):
    target_path = os.path.abspath(target_string)
    if not target_path.startswith(USER_HOME):
        return False
    hyprdots_whitelist = [
        os.path.join(USER_HOME, ".config", "hypr"), os.path.join(USER_HOME, ".config", "waybar"),
        os.path.join(USER_HOME, ".config", "kitty")
    ]
    if any(target_path.startswith(allowed) for allowed in hyprdots_whitelist):
        return True
    return not any(part.startswith(".") and len(part) > 1 for part in target_path.split(os.sep))

def smart_launcher(app_command, workspace=None):
    if workspace:
        send_hyprland_command(f"dispatch workspace {workspace}")
        time.sleep(0.15)
    ram = psutil.virtual_memory()
    if ram.percent > 85.0:
        return "[Resource Intercept Block]: Memory bottleneck present. Clear stack vectors first."
    subprocess.Popen(app_command, shell=True, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"[Success]: Launched process '{app_command}'."

def terminate_application(app_name, workspace=None):
    try:
        allowed_pids = None
        if workspace:
            clients = json.loads(subprocess.check_output(["hyprctl", "clients", "-j"], encoding='utf-8'))
            allowed_pids = [c["pid"] for c in clients if str(c.get("workspace", {}).get("id")) == str(workspace)]
        protected = [os.getpid(), os.getppid()]
        killed = 0
        for proc in psutil.process_iter(['pid', 'name']):
            if app_name.lower() in proc.info['name'].lower() and proc.info['pid'] not in protected:
                if allowed_pids and proc.info['pid'] not in allowed_pids:
                    continue
                proc.terminate()
                killed += 1
        return f"[Terminator]: Severed {killed} operational threads matching '{app_name}'."
    except Exception as e:
        return f"[Terminator Error]: Execution faulted: {e}"

def list_workspace_files():
    if not os.path.exists(WORKSPACE_DIR): return "[Error]: Target folder dead."
    files = [f for f in os.listdir(WORKSPACE_DIR) if os.path.isfile(os.path.join(WORKSPACE_DIR, f))]
    return "Files: " + ", ".join(files) if files else "[Workspace empty]"

def read_workspace_file(file_name):
    try:
        with open(os.path.join(WORKSPACE_DIR, os.path.basename(file_name)), "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"[FS Error]: {e}"