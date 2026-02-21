# process_utils.py

import subprocess
import socket
import psutil
import time


def is_port_free(port: int) -> bool:
    """Check if a port is free."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def kill_port(port: int):
    """Force-kill whatever process is holding a port."""
    for conn in psutil.net_connections():
        if conn.laddr.port == port:
            try:
                p = psutil.Process(conn.pid)
                print(f"[PortKill] Killing PID {conn.pid} on port {port}")
                p.kill()
                time.sleep(0.5)
            except Exception as e:
                print(f"[PortKill] Error killing: {e}")


def run_powershell(script_path: str):
    """Run a PowerShell script in background."""
    return subprocess.Popen(
        ["powershell", "-ExecutionPolicy", "Bypass", script_path],
        shell=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )













