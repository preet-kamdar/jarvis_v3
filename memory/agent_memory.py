import sqlite3
import re
from core.config import DB_PATH

# 1. LIGHTWEIGHT KEYWORD INTERCEPTOR (For Identity Profile Data)
def get_contextual_facts(user_prompt: str) -> str:
    """O(1) exact keyword lookup for system path constants and parameters."""
    words = re.findall(r'\b\w+\b', user_prompt.lower())
    if not words:
        return ""

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    placeholders = ",".join(["?"] * len(words))
    
    c.execute(f"SELECT topic, fact FROM core_facts WHERE topic IN ({placeholders})", words)
    rows = c.fetchall()
    conn.close()
    
    if not rows:
        return ""
        
    context = ["\n[IDENTITY PROFILE VARIABLES]:"]
    for topic, fact in rows:
        context.append(f"- {topic.upper()}: {fact}")
    return "\n".join(context)


# 2. SEMANTIC VECTOR RETRIEVAL (For Heavy Workspace Projects/Code)
def get_semantic_workspace_context(user_prompt: str, project_tag: str = "life_dashboard") -> str:
    """
    Executes a local SIMD-accelerated vector search using sqlite-vec.
    Only called when the user prompt explicitly targets large code/file trees.
    """
    import google.generativeai as genai  # Reusing your configurations
    
    # Generate the vector embedding using a single local call or low-overhead API
    # Since we use Gemini for vision, we can use its fast embed-content model natively
    try:
        embedding_response = genai.embed_content(
            model="models/text-embedding-004",
            content=user_prompt,
            task_type="retrieval_query"
        )
        query_vector = embedding_response['embedding']
    except Exception:
        return "" # Silently fail back to keyword match if offline

    conn = sqlite3.connect(DB_PATH)
    # Enable sqlite-vec extension dynamically
    conn.enable_load_extension(True)
    conn.load_extension("sqlite-vec") # Requires 'sqlite-vec' package compiled on your system
    
    c = conn.cursor()
    
    # Local SIMD Cosine Distance calculation on the BLOB table we initialized
    c.execute("""
        SELECT file_path, file_content, vec_distance_cosine(embedding, ?) as distance
        FROM semantic_workspace_memory
        WHERE distance < 0.35
        ORDER BY distance ASC
        LIMIT 3
    """, (str(query_vector),))
    
    chunks = c.fetchall()
    conn.close()
    
    if not chunks:
        return ""
        
    context = ["\n[SEMANTIC WORKSPACE SNIPPETS RETRIEVED]:"]
    for path, content, dist in chunks:
        context.append(f"--- File: {path} ---\n{content}\n")
    return "\n".join(context)

# ==========================================
# 3. STANDARD CHAT LOG RETRIEVAL
# ==========================================
def fetch_recent_history(limit: int = 14) -> list:
    """
    Pulls the rolling context window from disk into RAM.
    Returns it as a list of dictionaries formatted strictly for the API.
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        # Fetch descending to get the most recent, then reverse for chronological API order
        c.execute("SELECT role, content FROM chat_logs ORDER BY id DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        
        return [{"role": row[0], "content": row[1]} for row in reversed(rows)]
    except sqlite3.Error as e:
        print(f"\033[91m[Memory Daemon Error]: Failed to read history: {e}\033[0m")
        return []