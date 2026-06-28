import os
import sqlite3
import warnings
import groq
from google import genai

warnings.filterwarnings("ignore", category=ResourceWarning)

SYSTEM_SHUTDOWN_FLAG = False

# ==========================================
# GLOBAL CONFIGURATION & DYNAMIC PATHS
# ==========================================
USER_HOME = os.path.expanduser("~")

# Dynamically gets the exact root folder
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSPACE_DIR = os.path.join(USER_HOME, "Projects")
DB_PATH = os.path.join(BASE_DIR, "jarvis_memory.db")
PIPER_PATH = os.path.join(BASE_DIR, "piper", "piper")
VOICE_PATH = os.path.join(BASE_DIR, "voices", "en_US-joe-medium.onnx")

# API Setup
gemini_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))
#vision_model = genai.GenerativeModel('gemini-2.5-flash')

groq_client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY"))
FAST_MODEL = "llama-3.1-8b-instant"
HEAVY_MODEL = "llama-3.3-70b-versatile"

def init_db():
    """Initializes standard local SQLite tables."""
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
    """Pipes conversational turns into local storage."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO chat_logs (role, content) VALUES (?, ?)", (role, content))
    conn.commit()
    conn.close()