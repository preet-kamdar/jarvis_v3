import asyncio
import sys
import warnings

warnings.filterwarnings("ignore", category=ResourceWarning)

from core.config import init_db
from core.router import generate_response
from memory.agent_memory import fetch_recent_history

async def ainput(prompt: str = "") -> str:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, input, prompt)

async def typewriter_output(text: str, delay: float = 0.005):
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        await asyncio.sleep(delay)
    print()

def handle_memory_commands(prompt):
    import sqlite3
    from core.config import DB_PATH
    if prompt.startswith("remember:"):
        parts = prompt.replace("remember:", "").split("-")
        if len(parts) == 2:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("INSERT INTO core_facts (topic, fact) VALUES (?, ?)", (parts[0].strip(), parts[1].strip()))
            conn.commit()
            conn.close()
            return f"[Memory Matrix]: Fact anchored for topic '{parts[0].strip()}'."
    elif prompt.startswith("forget:"):
        topic = prompt.replace("forget:", "").strip()
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM core_facts WHERE topic = ?", (topic,))
        conn.commit()
        conn.close()
        return f"[Memory Matrix]: Topic node '{topic}' erased."
    elif prompt == "prune chat":
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("DELETE FROM chat_logs")
        conn.commit()
        conn.close()
        return "[Memory Matrix]: Conversational history pruned cleanly."
    return None

async def main():
    print("\033[92m[Boot Sequence]: Re-initializing Master System Engine...\033[0m")
    init_db()
    
    session_history = fetch_recent_history(limit=14)
    print("\033[92m[System]: Functional parity locked. Awaiting orders, boss.\033[0m\n")

    while True:
        try:
            from core.router import SYSTEM_SHUTDOWN_FLAG
            if SYSTEM_SHUTDOWN_FLAG:
                print("\033[93m[System]: Structural shutdown signal intercepted. Exiting.\033[0m")
                break
                
            user_input = await ainput("\033[1;36mBoss ❯\033[0m ")
            user_input = user_input.strip()
            if not user_input:
                continue

            if user_input.lower() in ['exit', 'quit', 'shutdown']:
                break

            # Fast Memory Commands Intercept Protocol
            mem_override = handle_memory_commands(user_input)
            if mem_override:
                print(f"\033[93m{mem_override}\033[0m")
                continue

            session_history.append({"role": "user", "content": user_input})
            
            response = await generate_response(session_history, user_input, tier="heavy")
            session_history.append({"role": "assistant", "content": response})

            print("\n\033[92m[Jarvis]:\033[0m ", end="")
            await typewriter_output(response)
            print()

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"\033[91m[Runtime Loop Error]: Intercepted: {e}\033[0m")
            continue

if __name__ == "__main__":
    asyncio.run(main())