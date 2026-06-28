import os
import sounddevice as sd
import numpy as np
import time
import subprocess
import json
import queue
from collections import deque
from vosk import Model, KaldiRecognizer

# --- Native Hardware Audio Settings ---
BLOCKSIZE = 4096       
RATE = 48000           

# --- Stage 1: Transient Clap Thresholds ---
CLAP_SPIKE = 800      
ABSOLUTE_MIN = 1000    

# --- Stage 2: Voice Recognition Config ---
WAKE_WORDS = ["jarvis", "journalists", "javis", "friday", "alright", "are right", "one day"]
VOICE_TIMEOUT = 7.0    

MODEL_PATH = "/home/noob_hulk/name==main/jarvis_v2/model"
if not os.path.exists(MODEL_PATH):
    print(f"❌ Error: Vosk model not found at {MODEL_PATH}")
    exit(1)

print("🧠 Loading Vosk Language Model...")
model = Model(MODEL_PATH)
recognizer = KaldiRecognizer(model, RATE) 

history = deque(maxlen=20)
audio_queue = queue.Queue()

def audio_callback(indata, frames, time_info, status):
    if status:
        pass 
    mono_channel = indata[:, 0]
    audio_queue.put(mono_channel.copy())

def trigger_jarvis():
    print("\n\033[92m[VERIFIED] Wake word confirmed. Deploying Jarvis...\033[0m")
    subprocess.run(["grim", "/home/noob_hulk/.cache/jarvis_vision.png"])
    subprocess.run(["notify-send", "-u", "critical", "Jarvis", "Listening..."])
    
    # FIX: Removed the crash wrapper ('exec bash') so the terminal actually closes when Python finishes.
    anti_vanish_cmd = "[float; noblur] kitty -o background_opacity=0.45 bash -i -c 'python /home/noob_hulk/name==main/jarvis_v2/synapse.py'"
    subprocess.run(["hyprctl", "dispatch", "exec", anti_vanish_cmd])

print("⏳ Calibrating room noise...")

def create_audio_stream():
    try:
        return sd.InputStream(samplerate=RATE, channels=1, dtype='int16', blocksize=BLOCKSIZE, callback=audio_callback)
    except Exception:
        return sd.InputStream(samplerate=RATE, channels=2, dtype='int16', blocksize=BLOCKSIZE, callback=audio_callback)

try:
    with create_audio_stream():
        for _ in range(20):
            mono_data = audio_queue.get()
            data_float = mono_data.astype(np.float32) - np.mean(mono_data.astype(np.float32))
            history.append(int(np.sqrt(np.mean(data_float**2))))

        print("\033[96m👂 Pristine Ears Online (Pipewire Native). Waiting for a clap...\033[0m")
        
        listening_for_voice = False
        voice_start_time = 0

        while True:
            mono_data = audio_queue.get()
            
            # --- THE DEAFNESS CHECK (WITH FIX) ---
            if os.path.exists("/tmp/jarvis_active.lock"):
                # FIX: The Self-Healing mechanism. If the lockfile exists but Python is dead (Win+Q), delete the lock.
                if subprocess.run(["pgrep", "-f", "synapse.py"], stdout=subprocess.DEVNULL).returncode != 0:
                    print("\033[93m[System] Detected force-close. Clearing stuck lockfile.\033[0m")
                    os.remove("/tmp/jarvis_active.lock")
                continue
                
            mono_bytes = mono_data.tobytes()
            data_float = mono_data.astype(np.float32) - np.mean(mono_data.astype(np.float32))
            rms = int(np.sqrt(np.mean(data_float**2)))
            ambient_noise = sum(history) / max(len(history), 1)

            if not listening_for_voice:
                if rms > (ambient_noise + CLAP_SPIKE) and rms > ABSOLUTE_MIN:
                    print("\n\033[93m[*] Transient detected! Opening voice gate for 7 seconds...\033[0m")
                    listening_for_voice = True
                    voice_start_time = time.time()
                    recognizer.Reset() 
                history.append(rms)
            else:
                if time.time() - voice_start_time > VOICE_TIMEOUT:
                    print("\033[90m[-] Voice timeout. Returning to sleep.\033[0m")
                    listening_for_voice = False
                    with audio_queue.mutex:
                        audio_queue.queue.clear()
                    for _ in range(20): history.append(int(ambient_noise))
                    continue
                
                if recognizer.AcceptWaveform(mono_bytes):
                    result = json.loads(recognizer.Result())
                    text = result.get("text", "")
                    
                    if any(word in text for word in WAKE_WORDS):
                        trigger_jarvis()
                        listening_for_voice = False
                        time.sleep(3) 
                        with audio_queue.mutex:
                            audio_queue.queue.clear()
                        for _ in range(20): history.append(int(ambient_noise))
                    elif text:
                        print(f"    (Heard: '{text}')")
                else:
                    partial = json.loads(recognizer.PartialResult())
                    if any(word in partial.get("partial", "") for word in WAKE_WORDS):
                        trigger_jarvis()
                        listening_for_voice = False
                        time.sleep(3)
                        with audio_queue.mutex:
                            audio_queue.queue.clear()
                        for _ in range(20): history.append(int(ambient_noise))

except KeyboardInterrupt:
    print("\nShutting down ears...")
except Exception as e:
    print(f"\n[Microphone Error]: {e}\n(Check if your physical mic switch is turned off!)")