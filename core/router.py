import asyncio
import json
import re
from core.config import groq_client, FAST_MODEL, HEAVY_MODEL, log_message
from memory.context_injector import build_system_prompt
from tools.automator import Automator

JARVIS_SYSTEM_PROMPT = (
    "You are Jarvis, an advanced AI OS companion natively running on the user's Arch Linux workstation (Hyprland).\n"
    "Respond concisely and professionally using a sharp engineering vocabulary.\n"
    "CRITICAL DIRECTIVES:\n"
    "1. When ordered to perform system actions, execute the single most appropriate tool immediately.\n"
    "2. For WhatsApp messages, ALWAYS use the 'dispatch_whatsapp' tool. Do NOT use os_automator for background messaging.\n"
    "3. For native window/keyboard execution, use 'os_automator'."
)

JARVIS_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "dispatch_whatsapp",
            "description": "Send a WhatsApp message silently via the background IPC UNIX socket.",
            "parameters": {
                "type": "object",
                "properties": {
                    "phone_number": {"type": "string", "description": "The target number with country code (e.g., 919725127660)."},
                    "message": {"type": "string", "description": "The explicit text content to transmit."}
                },
                "required": ["phone_number", "message"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "os_automator",
            "description": "Execute native Linux window focus and keyboard input sequences.",
            "parameters": {
                "type": "object",
                "properties": {
                    "window_token": {"type": "string", "description": "The application class or title substring to lock focus onto."},
                    "workspace": {"type": "string", "description": "Optional destination workspace integer string."},
                    "actions": {
                        "type": "array",
                        "description": "Ordered sequence of mechanical OS keystrokes or sleep steps.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {"type": "string", "enum": ["type", "sleep", "hotkey"]},
                                "text": {"type": "string", "description": "Raw string sequence for input."},
                                "keys": {"type": "string", "description": "Plus-separated virtual codes (e.g., 'ctrl+c')."},
                                "duration": {"type": "number", "description": "Delay execution timeframe."}
                            },
                            "required": ["type"]
                        }
                    }
                },
                "required": ["window_token", "actions"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "trigger_routine",
            "description": "Execute hardcoded system environment macro operations immediately.",
            "parameters": {
                "type": "object",
                "properties": {
                    "routine_name": {"type": "string", "enum": ["work_mode"]}
                },
                "required": ["routine_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "system_automator",
            "description": "Execute system-level shell commands, git operations, and background automation tasks natively on Linux.",
            "parameters": {
                "type": "object",
                "properties": {
                    "actions": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "A list of exact terminal commands to execute in sequence."
                    }
                },
                "required": ["actions"]
            }
        }
    }
]

class JarvisRouter:
    def __init__(self):
        self.automator = Automator()

    async def parse_and_route(self, session_history: list, user_prompt: str) -> str:
        injected_identity = build_system_prompt()
        master_prompt = f"{JARVIS_SYSTEM_PROMPT}\n\n=== LIVE IDENTITY MATRIX VARIABLES ===\n{injected_identity}"
        
        compiled_messages = [{"role": "system", "content": master_prompt}]
        compiled_messages.extend(session_history)
        compiled_messages.append({"role": "user", "content": user_prompt})

        try:
            response_payload = await asyncio.to_thread(
                lambda: groq_client.chat.completions.create(
                    model=FAST_MODEL, 
                    messages=compiled_messages, 
                    tools=JARVIS_TOOLS, 
                    tool_choice="auto", 
                    temperature=0.0
                )
            )
            
            response_message = response_payload.choices[0].message
            tool_calls = getattr(response_message, 'tool_calls', None)
            
            if not tool_calls:
                response_string = response_message.content if response_message.content else ""
                
                # Fallback interceptor for LLM XML hallucinations
                match = re.search(r'<system_automator>\s*(.*?)\s*</system_automator>', response_string, re.DOTALL)
                if match:
                    try:
                        args = json.loads(match.group(1))
                        from tools.automator import system_automator
                        return system_automator(args.get("actions", []))
                    except json.JSONDecodeError:
                        return "[Error]: LLM generated invalid JSON inside the system_automator tag."
                
                return response_string

            for tool_call in tool_calls:
                func_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)
                
                if func_name == "dispatch_whatsapp":
                    return self.automator.dispatch_whatsapp(args["phone_number"], args["message"])
                elif func_name == "os_automator":
                    return await self.automator.os_automator(args["window_token"], args["actions"], args.get("workspace"))
                elif func_name == "trigger_routine":
                    return await self.automator.trigger_routine(args["routine_name"])
                elif func_name == "system_automator":
                    from tools.automator import system_automator
                    return system_automator(args["actions"])  
            return "[Error]: Logic pathway execution failure."

        except Exception as e:
            return f"[Routing Diagnostic Error]: {str(e)}"