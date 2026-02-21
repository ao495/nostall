"""Smart launcher for NoStall local development.

Usage:
    python nostall_launcher.py serve
    python nostall_launcher.py serve --mode split
    python nostall_launcher.py check
"""

from __future__ import annotations

import argparse
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import requests


ROOT = Path(__file__).resolve().parent


@dataclass
class ProbeResult:
    ok: bool
    detail: str


def _is_port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def _health_probe(base_url: str, timeout_sec: float = 2.5) -> ProbeResult:
    for path in ("/api/health", "/health"):
        try:
            resp = requests.get(f"{base_url}{path}", timeout=timeout_sec)
            if resp.ok:
                return ProbeResult(True, f"health ok via {path}")
        except Exception:
            continue
    return ProbeResult(False, "health probe failed")


def _chat_probe(base_url: str, timeout_sec: int = 20) -> ProbeResult:
    payload = {
        "model": "qwen2.5-coder:1.5b-instruct",
        "messages": [{"role": "user", "content": "ping に 1語で返答してください。"}],
        "stream": False,
        "timeout_seconds": timeout_sec,
    }
    try:
        resp = requests.post(
            f"{base_url}/v1/chat/completions",
            json=payload,
            timeout=timeout_sec + 5,
        )
        if not resp.ok:
            detail = f"chat probe http {resp.status_code}"
            try:
                payload = resp.json()
                if isinstance(payload, dict):
                    err = payload.get("error")
                    if isinstance(err, dict):
                        detail += f" ({err.get('message', 'error')})"
                    elif err:
                        detail += f" ({err})"
            except Exception:
                pass
            return ProbeResult(False, detail)
        data = resp.json()
        choices = data.get("choices") if isinstance(data, dict) else None
        if isinstance(choices, list) and choices:
            return ProbeResult(True, "chat ok")
        return ProbeResult(False, "chat response format invalid")
    except Exception as exc:
        return ProbeResult(False, f"chat probe failed: {exc}")


def _wait_until(
    fn,
    timeout_sec: float,
    interval_sec: float = 0.8,
) -> ProbeResult:
    start = time.time()
    last = ProbeResult(False, "not started")
    while time.time() - start < timeout_sec:
        last = fn()
        if last.ok:
            return last
        time.sleep(interval_sec)
    return last


def _start_process(command: list[str], cwd: Path) -> subprocess.Popen:
    return subprocess.Popen(command, cwd=str(cwd))


def _terminate_processes(processes: Iterable[subprocess.Popen]) -> None:
    for proc in processes:
        if proc.poll() is not None:
            continue
        proc.terminate()
    for proc in processes:
        if proc.poll() is not None:
            continue
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="NoStall smart launcher")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Start NoStall services")
    serve.add_argument(
        "--mode",
        choices=("auto", "integrated", "split"),
        default="auto",
        help="Launch mode. auto resolves to integrated.",
    )
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--wait-timeout", type=int, default=45)
    serve.add_argument("--probe-timeout", type=int, default=20)
    serve.add_argument(
        "--reuse-existing",
        action="store_true",
        default=True,
        help="Reuse already-running service when probes pass.",
    )
    serve.add_argument(
        "--no-reuse-existing",
        action="store_false",
        dest="reuse_existing",
        help="Fail if port is occupied.",
    )

    check = sub.add_parser("check", help="Probe currently running NoStall endpoints")
    check.add_argument("--host", default="127.0.0.1")
    check.add_argument("--port", type=int, default=8000)
    check.add_argument("--verbose", action="store_true")
    return parser


def _serve(args: argparse.Namespace) -> int:
    mode = "integrated" if args.mode == "auto" else args.mode
    base_url = f"http://{args.host}:{args.port}"

    if _is_port_open(args.host, args.port):
        health = _health_probe(base_url)
        chat = _chat_probe(base_url, timeout_sec=args.probe_timeout)
        if args.reuse_existing and health.ok and chat.ok:
            print("[nostall] Existing service is healthy; reusing it.")
            print(f"[nostall] URL: {base_url}/v1")
            print("[nostall] Continue model apiBase should be this URL.")
            return 0
        print("[nostall] Port is already in use.")
        print(f"[nostall] Health: {health.detail}")
        print(f"[nostall] Chat:   {chat.detail}")
        print("[nostall] Stop existing process or run with different --port.")
        return 1

    processes: list[subprocess.Popen] = []
    py = sys.executable
    try:
        if mode == "integrated":
            print("[nostall] Starting integrated mode: api_server.py")
            processes.append(_start_process([py, "api_server.py"], ROOT))
        else:
            print("[nostall] Starting split mode: nostall_local_engine.py + nostall_api_server.py")
            processes.append(_start_process([py, "nostall_local_engine.py"], ROOT))
            time.sleep(1.0)
            processes.append(_start_process([py, "nostall_api_server.py"], ROOT))

        print("[nostall] Waiting for health endpoint...")
        health = _wait_until(lambda: _health_probe(base_url), timeout_sec=args.wait_timeout)
        if not health.ok:
            print(f"[nostall] Health check failed: {health.detail}")
            return 2
        print(f"[nostall] {health.detail}")

        print("[nostall] Waiting for chat endpoint...")
        chat = _wait_until(
            lambda: _chat_probe(base_url, timeout_sec=args.probe_timeout),
            timeout_sec=args.wait_timeout,
        )
        if not chat.ok:
            print(f"[nostall] Chat probe failed: {chat.detail}")
            return 3
        print(f"[nostall] {chat.detail}")
        print(f"[nostall] Ready: {base_url}/v1")
        print("[nostall] Press Ctrl+C to stop.")

        def _handle_sigint(_signum, _frame):
            raise KeyboardInterrupt

        signal.signal(signal.SIGINT, _handle_sigint)
        signal.signal(signal.SIGTERM, _handle_sigint)

        while True:
            for proc in processes:
                if proc.poll() is not None:
                    print(f"[nostall] process exited unexpectedly (pid={proc.pid}, code={proc.returncode})")
                    return 4
            time.sleep(1.0)
    except KeyboardInterrupt:
        print("\n[nostall] Stopping services...")
        return 0
    finally:
        _terminate_processes(processes)


def _check(args: argparse.Namespace) -> int:
    base_url = f"http://{args.host}:{args.port}"
    if args.verbose:
        print(f"[nostall] probing {base_url}")
    health = _health_probe(base_url)
    if args.verbose:
        print(f"[nostall] health detail: {health.detail}")
    chat = _chat_probe(base_url, timeout_sec=15)
    if args.verbose:
        print(f"[nostall] chat detail: {chat.detail}")
    print(f"[nostall] health: {health.ok} ({health.detail})")
    print(f"[nostall] chat:   {chat.ok} ({chat.detail})")
    return 0 if (health.ok and chat.ok) else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _serve(args)
    if args.command == "check":
        return _check(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
