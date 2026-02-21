import concurrent.futures
import json
import socket
import sys
import urllib.request

ROOT = "127.0.0.1"
START_PORT = 5000
END_PORT = 5010
TIMEOUT = 0.5

def probe(port):
    score = 0
    signature = None
    try:
        with urllib.request.urlopen(f"http://{ROOT}:{port}/api/driver_os/latest", timeout=TIMEOUT) as response:
            if response.status == 200:
                score = 1.0
                signature = "/api/driver_os/latest"
    except Exception:
        pass
    try:
        with urllib.request.urlopen(f"http://{ROOT}:{port}/api/trace_open/status", timeout=TIMEOUT) as response:
            if response.status == 200:
                score += 0.5
                signature = "/api/trace_open/status"
    except Exception:
        pass
    try:
        with socket.create_connection((ROOT, port), timeout=TIMEOUT):
            if score < 0.1:
                score = 0.2
                signature = "open port"
    except Exception:
        pass
    return {"port": port, "score": score, "signature": signature}

def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        futures = {executor.submit(probe, port): port for port in range(START_PORT, END_PORT + 1)}
        results = []
        for fut in concurrent.futures.as_completed(futures):
            result = fut.result()
            if result["score"] > 0:
                results.append(result)
    results.sort(key=lambda item: item["score"], reverse=True)
    best = results[0] if results else None
    output = {"scanned": len(range(START_PORT, END_PORT + 1)), "results": results, "best": best}
    print(json.dumps(output, indent=2))

if __name__ == "__main__":
    main()
