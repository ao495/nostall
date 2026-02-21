# health_checker.py

import time
import requests


def wait_until_healthy(port: int, timeout=20):
    """Wait until an HTTP service on a port responds."""
    url = f"http://127.0.0.1:{port}/"
    start = time.time()

    while time.time() - start < timeout:
        try:
            r = requests.get(url, timeout=1)
            if r.status_code < 500:
                print(f"[HealthCheck] Port {port} is healthy.")
                return True
        except Exception:
            pass
        time.sleep(0.5)

    print(f"[HealthCheck] ❌ Timeout waiting for port {port}")
    return False













