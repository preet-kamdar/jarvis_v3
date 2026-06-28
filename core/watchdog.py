import os
import time
import sqlite3
import threading
import google.generativeai as genai
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from core.config import DB_PATH, WORKSPACE_DIR

# Hardcoded filters to prevent vector DB bloat and API spam
IGNORE_DIRS = {".git", "node_modules", "__pycache__", "venv", ".env", "build", "linux", "windows", "web"}
TRACKED_EXTENSIONS = {".py", ".js", ".ts", ".html", ".css", ".md", ".json", ".dart", ".cpp"}

class SynapticWatchdog(FileSystemEventHandler):
    def __init__(self):
        super().__init__()

    def is_valid_file(self, file_path):
        """O(1) check to drop heavy/irrelevant files before processing."""
        if any(part in IGNORE_DIRS for part in file_path.split(os.sep)):
            return False
        ext = os.path.splitext(file_path)[1]
        return ext in TRACKED_EXTENSIONS

    def on_modified(self, event):
        if not event.is_directory and self.is_valid_file(event.src_path):
            self.process_file_change(event.src_path)

    def on_created(self, event):
        if not event.is_directory and self.is_valid_file(event.src_path):
            self.process_file_change(event.src_path)

    def process_file_change(self, file_path):
        """
        Spawns a daemon thread for I/O and API tasks.
        Ensures the local filesystem observer doesn't block during network calls.
        """
        threading.Thread(target=self._update_memory_matrix, args=(file_path,), daemon=True).start()

    def _update_memory_matrix(self, file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Skip empty files
            if not content.strip():
                return

            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            
            project_tag = os.path.basename(os.path.dirname(file_path))
            current_time = time.time()

            # 1. Update Exact State Memory
            c.execute('''
                INSERT INTO codebase_memory (file_path, content, last_modified, project_tag) 
                VALUES (?, ?, ?, ?) 
                ON CONFLICT(file_path) DO UPDATE SET 
                content=excluded.content, last_modified=excluded.last_modified
            ''', (file_path, content, current_time, project_tag))

            # 2. Update Semantic Vector Memory
            try:
                embedding_response = genai.embed_content(
                    model="models/text-embedding-004",
                    content=content,
                    task_type="retrieval_document"
                )
                vector = embedding_response['embedding']
                
                c.execute('''
                    INSERT INTO semantic_workspace_memory (file_path, file_content, embedding, last_updated)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(file_path) DO UPDATE SET
                    file_content=excluded.file_content, embedding=excluded.embedding, last_updated=excluded.last_updated
                ''', (file_path, content, str(vector), str(current_time)))
            except Exception as api_err:
                print(f"\033[91m[Watchdog Alert]: Vector embedding failed for {file_path}: {api_err}\033[0m")

            conn.commit()
            conn.close()
            print(f"\033[90m[Watchdog]: Indexed structural changes in {os.path.basename(file_path)}.\033[0m")

        except Exception as e:
            # Silently catch read locks or encoding errors during active saves
            pass

def start_watchdog():
    """Bootstraps the background observer daemon."""
    if not os.path.exists(WORKSPACE_DIR):
        print(f"[Watchdog Error]: Workspace directory '{WORKSPACE_DIR}' not mounted.")
        return None
        
    event_handler = SynapticWatchdog()
    observer = Observer()
    observer.schedule(event_handler, WORKSPACE_DIR, recursive=True)
    observer.start()
    print(f"\033[95m[System]: Sensory Watchdog online. Monitoring local workspaces...\033[0m")
    return observer