import socket
import json

def send_silent_message(phone_number: str, text: str) -> str:
    """
    Fires a JSON payload directly into the Golang UNIX socket.
    Zero network overhead.
    """
    socket_path = "/tmp/jarvis_whatsapp.sock"
    clean_number = "".join(filter(str.isdigit, str(phone_number)))
    
    payload = json.dumps({"number": clean_number, "message": text}).encode('utf-8')
    
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(5.0)
            client.connect(socket_path)
            client.sendall(payload)
            
            # Await confirmation from Go
            response = client.recv(1024).decode('utf-8')
            
            if "sent" in response:
                return f"[Success]: IPC socket transmission to {clean_number} complete."
            else:
                return "[Error]: Go daemon rejected the payload."
                
    except FileNotFoundError:
        return "[Error]: UNIX socket missing. Is the Go daemon running?"
    except Exception as e:
        return f"[Error]: Socket exception -> {str(e)}"