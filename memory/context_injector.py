import json
import os

IDENTITY_PATH = os.path.join(os.path.dirname(__file__), "identity.json")

def load_identity_matrix():
    """Reads the deterministic JSON data store."""
    try:
        with open(IDENTITY_PATH, "r") as file:
            return json.load(file)
    except FileNotFoundError:
        print("[System Error]: memory/identity.json not found.")
        return {}

def build_system_prompt():
    """
    Constructs the dynamic system prompt in O(1) time.
    Injects hardware specs, contact maps, and rules directly into the LLM context.
    """
    matrix = load_identity_matrix()
    
    # Extract data securely
    sys_specs = matrix.get("system", {})
    contacts = matrix.get("contacts", {})
    rules = matrix.get("rules", [])
    
    # Compile the prompt
    prompt = f"""You are Jarvis, a highly advanced autonomous proxy agent running on {sys_specs.get('os')} with an {sys_specs.get('gpu')}.
    
=== CORE IDENTITY RULES ===
{chr(10).join(f"- {rule}" for rule in rules)}

=== CONTACT MAPPING MATRIX ===
When asked to message these individuals, you must adopt the exact specified persona and tone:
{chr(10).join(f"- {name.capitalize()}: {desc}" for name, desc in contacts.items())}

=== SYSTEM CAPABILITIES ===
You possess universal UI automation capabilities. If the user commands you to enable a routine or mode, output the 'trigger_routine' tool.
"""
    return prompt

# Testing execution
if __name__ == "__main__":
    print(build_system_prompt())