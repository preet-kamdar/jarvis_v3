import os
import asyncio
import subprocess
import json
from tools.whatsapp_agent import send_silent_message

# ==========================================
# HARDWARE KEYMAPPER (Native OS Injections)
# ==========================================
KEY_MAP = {
    "enter": "28", "space": "57", "ctrl": "29", "alt": "56", "shift": "42",
    "n": "49", "s": "31", "q": "16", "f": "33", "c": "46", "v": "47", "tab": "15",
    "slash": "53", "/": "53", "escape": "1"
}

def find_active_window_by_token(substring: str) -> dict:
    if not substring: return None
    try:
        output = subprocess.check_output(["hyprctl", "clients", "-j"], encoding="utf-8")
        clients = json.loads(output)
        for client in clients:
            if substring.lower() in str(client.get("title") or "").lower() or substring.lower() in str(client.get("class") or "").lower():
                return client
    except Exception: pass
    return None

class Automator:
    def __init__(self):
        pass

    # ==========================================
    # PATHWAY A: THE BACKGROUND API ENGINE
    # ==========================================
    def dispatch_whatsapp(self, phone_number: str, message: str) -> str:
        """Triggers the silent WhatsApp daemon client."""
        return send_silent_message(phone_number, message)

    # ==========================================
    # PATHWAY B: THE KERNEL ENGINE (NATIVE OS)
    # ==========================================
    async def os_automator(self, window_token: str, actions: list, workspace: str = None):
        active_window_address = None
        for _ in range(20):
            client = find_active_window_by_token(window_token)
            if client:
                active_window_address = client["address"]
                if workspace:
                    subprocess.run(f"hyprctl dispatch movetoworkspacesilent {workspace},address:{active_window_address}", shell=True, stdout=subprocess.DEVNULL)
                    subprocess.run(f"hyprctl dispatch workspace {workspace}", shell=True, stdout=subprocess.DEVNULL)
                subprocess.run(f"hyprctl dispatch focuswindow address:{active_window_address}", shell=True, stdout=subprocess.DEVNULL)
                break
            await asyncio.sleep(0.2)
            
        if not active_window_address:
            return f"[Kernel Engine]: Failed to locate window class matching '{window_token}'"

        for action in actions:
            a_type = action.get("type")
            if a_type == "sleep":
                await asyncio.sleep(action.get("duration", 1.0))
            elif a_type == "type":
                text = action.get("text", "")
                subprocess.run(f"hyprctl dispatch focuswindow address:{active_window_address}", shell=True, stdout=subprocess.DEVNULL)
                subprocess.run(['ydotool', 'type', str(text)])
                await asyncio.sleep(0.25)
            elif a_type == "hotkey":
                keys = action.get("keys", "")
                keys_list = str(keys).split("+")
                down_strokes, up_strokes = [], []
                for key in keys_list:
                    code = KEY_MAP.get(key.strip().lower())
                    if code:
                        down_strokes.append(f"{code}:1")
                        up_strokes.insert(0, f"{code}:0")
                if down_strokes and up_strokes:
                    full_sequence = " ".join(down_strokes + up_strokes)
                    subprocess.run(f"hyprctl dispatch focuswindow address:{active_window_address}", shell=True, stdout=subprocess.DEVNULL)
                    subprocess.run(f"ydotool key {full_sequence}", shell=True)
                    await asyncio.sleep(0.25)
        
        return "[Success]: Native Kernel OS automation sequence executed."

    async def trigger_routine(self, routine_name: str):
        if not routine_name: return "[Error]: No routine specified."
        routine = routine_name.lower().strip()
        if routine == "work_mode":
            subprocess.Popen("hyprctl dispatch workspace 1 && kitty", shell=True)
            subprocess.Popen("hyprctl dispatch workspace 2 && zen-browser", shell=True)
            subprocess.Popen("hyprctl dispatch workspace 3 && obsidian", shell=True)
            return "[Success]: Work mode deployed natively."
        return "[Error]: Routine not recognized."

# ==========================================
# PATHWAY C: THE SYSTEM CLI ENGINE
# ==========================================
def system_automator(actions: list) -> str:
    """Executes a list of terminal commands sequentially, handling directory state."""
    results = []
    
    for action in actions:
        try:
            # Intercept 'cd' to change Python's working directory globally
            if action.strip().startswith("cd "):
                target_dir = action.strip()[3:].strip()
                os.chdir(os.path.expanduser(target_dir))
                results.append(f"[Success]: Changed working directory to {target_dir}")
                continue
                
            process = subprocess.run(action, shell=True, check=True, capture_output=True, text=True)
            results.append(f"[Success]: {action}\nOutput: {process.stdout.strip()}")
            
        except subprocess.CalledProcessError as e:
            error_msg = f"[Failed]: {action}\nError: {e.stderr.strip()}"
            results.append(error_msg)
            return "\n".join(results) + f"\n\n[Halted] Automation stopped on: {action}"
        except FileNotFoundError:
            results.append(f"[Failed]: Directory not found -> {action}")
            return "\n".join(results) + "\n\n[Halted]"

    return "\n".join(results)