"""
port_check.py
ポート確認 & 起動待ちモジュール
"""
import socket
import time


def is_port_open(port: int, timeout: float = 0.5) -> bool:
    """ポートが開いているか確認"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def wait_for_ports(services: dict, timeout: int = 30) -> dict:
    """
    サービスが起動するまで待機
    
    Parameters
    ----------
    services : dict
        サービス名とポート番号の辞書
    timeout : int
        タイムアウト秒数
    
    Returns
    -------
    dict
        各サービスの起動結果
    """
    results = {}
    
    for name, port in services.items():
        print(f"[WAIT] Waiting for {name} on port {port}...", end="", flush=True)
        start = time.time()
        
        while time.time() - start < timeout:
            if is_port_open(port):
                elapsed = time.time() - start
                print(f" OK ({elapsed:.1f}s)")
                results[name] = {"status": "ok", "port": port, "elapsed": elapsed}
                break
            time.sleep(0.5)
        else:
            print(" TIMEOUT")
            results[name] = {"status": "timeout", "port": port}
    
    return results

