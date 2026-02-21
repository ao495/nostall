# flux_pro/agent_app/dashboard_cli.py
"""
Flux Live Monitor (CLI)
- shared_bus.json と auto_cycle_log.csv を読み取り、状態を5秒ごとに更新表示
- summary_metrics.json から成功率/平均時間を集計表示
- キー操作: [r] 手動更新 / [q] 終了

推奨実行:
    cd <project>/flux_pro/agent_app
    python dashboard_cli.py
"""

from __future__ import annotations
import os
import sys
import csv
import json
import time
import platform
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta, timezone

# Rich console imports
from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.text import Text

# ──────────────────────────────────────────────────────────────────────────────
# 端末ユーティリティ（色/クリア）
# ──────────────────────────────────────────────────────────────────────────────

def _enable_windows_ansi():
    # Windows の ANSI シーケンス有効化（失敗しても黙って続行）
    if platform.system().lower().startswith("win"):
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass

_enable_windows_ansi()

# Initialize Rich console
console = Console()

C = {
    "reset": "\033[0m",
    "dim": "\033[2m",
    "bold": "\033[1m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "red": "\033[91m",
    "cyan": "\033[96m",
    "gray": "\033[90m",
    "blue": "\033[94m",
}

def clear():
    os.system("cls" if os.name == "nt" else "clear")

# ──────────────────────────────────────────────────────────────────────────────
# パス解決
# ──────────────────────────────────────────────────────────────────────────────

def project_root() -> Path:
    """
    dashboard_cli.py がある agent_app から 1つ上が flux_pro。
    そこを基準の project root とみなす。
    """
    here = Path(__file__).resolve()
    # agent_app/ であれば親が flux_pro/
    return here.parent.parent if here.parent.name == "agent_app" else here.parent

def pjoin(*parts: str) -> Path:
    return project_root().joinpath(*parts)

# ──────────────────────────────────────────────────────────────────────────────
# 入力読み込み
# ──────────────────────────────────────────────────────────────────────────────

def load_json_list(path: Path) -> List[Dict[str, Any]]:
    try:
        if not path.exists():
            return []
        data = json.loads(path.read_text(encoding="utf-8") or "[]")
        if isinstance(data, list):
            return data
        # オブジェクトだった場合、単一要素として扱う
        return [data]
    except Exception:
        return []

def load_summary_metrics() -> Dict[str, Any]:
    """
    summary_metrics.json は以下いずれかに存在しうる：
      - flux_pro/agent_app/summary_metrics.json（推奨）
      - flux_pro/summary_metrics.json（過去互換）
    最初に見つかったものを返す。
    """
    candidates = [
        pjoin("agent_app", "summary_metrics.json"),
        pjoin("summary_metrics.json"),
    ]
    for c in candidates:
        if c.exists():
            try:
                return json.loads(c.read_text(encoding="utf-8") or "{}")
            except Exception:
                return {}
    return {}

def load_auto_cycle_tail(n: int = 5) -> List[str]:
    """
    reports/auto_cycle_log.csv の末尾 n 行を返す（ヘッダ除く）
    """
    path = pjoin("reports", "auto_cycle_log.csv")
    if not path.exists():
        return []
    try:
        rows = path.read_text(encoding="utf-8").splitlines()
        if not rows:
            return []
        # 先頭行はヘッダ
        body = rows[1:] if rows[0].startswith("timestamp") else rows
        return body[-n:]
    except Exception:
        return []

def latest_bus_entry() -> Dict[str, Any]:
    """
    reports/shared_bus.json の最新エントリ（なければ {}）
    """
    items = load_json_list(pjoin("reports", "shared_bus.json"))
    return items[-1] if items else {}

# ──────────────────────────────────────────────────────────────────────────────
# License Status
# ──────────────────────────────────────────────────────────────────────────────

def get_license_status() -> Dict[str, Any]:
    """
    Get license/subscription status from Stripe.
    Returns a dict with status information.
    """
    try:
        # Import stripe_manager from the api directory
        sys.path.insert(0, str(project_root()))
        from flux_pro.api.stripe_manager import get_subscription_status
        
        # Use a default customer ID or get from env
        customer_id = os.getenv("STRIPE_CUSTOMER_ID", "cus_TNUiOCp6fRWiYD")
        status = get_subscription_status(customer_id)
        return status
    except Exception as e:
        return {"active": False, "error": str(e), "plan": None}

def render_license_panel() -> Panel:
    """
    Render the license status panel using Rich.
    This should be called BEFORE any Live() or console.clear() calls.
    """
    license_info = get_license_status()
    
    if license_info.get("active"):
        status_marker = "✓ ACTIVE"
        status_style = "bold green"
        plan = license_info.get("plan", "Unknown")
        status_detail = f"Plan: {plan}\nStatus: {license_info.get('status', 'active')}"
    else:
        status_marker = "✗ INACTIVE"
        status_style = "bold red"
        error = license_info.get("error", "Unknown error")
        status_detail = f"Error: {error}"
    
    # Create a Text object with styled status
    panel_content = Text()
    panel_content.append(status_marker, style=status_style)
    panel_content.append(f"\n{status_detail}")
    
    return Panel(panel_content, title="License Status", border_style="blue")

# ──────────────────────────────────────────────────────────────────────────────
# 状態判定
# ──────────────────────────────────────────────────────────────────────────────

def parse_iso(ts: str) -> Optional[datetime]:
    try:
        # timezone-aware と naive 両方許容
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None

def system_status(now_utc: datetime, last_entry: Dict[str, Any]) -> Tuple[str, str]:
    """
    ステータス表示用 (label, color)
    ルール:
      - status == "error" → 🔴
      - 最終更新が10分以上前 → 🟡
      - それ以外 → 🟢
    """
    status = (last_entry.get("status") or "").lower()
    ts = last_entry.get("timestamp")
    last_dt = parse_iso(ts) if ts else None

    if status == "error":
        return ("RECOVERING", "red")
    if last_dt is None:
        return ("MONITORING", "yellow")
    if now_utc - last_dt > timedelta(minutes=10):
        return ("MONITORING", "yellow")
    return ("STABLE", "green")

# ──────────────────────────────────────────────────────────────────────────────
# 表示
# ──────────────────────────────────────────────────────────────────────────────

def fmt(val: Any) -> str:
    if isinstance(val, float):
        return f"{val:.2f}"
    return str(val)

def render_dashboard() -> str:
    """
    Render the dashboard content as a string for use in Live() context.
    Note: License panel is rendered separately and printed before Live() context.
    """
    now = datetime.now(timezone.utc)

    # データ取得
    metrics = load_summary_metrics()  # {success_rate, average_elapsed, runs, ...}
    bus_last = latest_bus_entry()
    tail = load_auto_cycle_tail(6)

    success_rate = metrics.get("success_rate")
    avg_elapsed = metrics.get("average_elapsed")
    runs = metrics.get("runs")

    label, color = system_status(now, bus_last)

    lines = []
    lines.append(f"{C['bold']}──────────────────────────────{C['reset']}")
    lines.append(f"{C['bold']}Flux System Dashboard{C['reset']}")
    lines.append(f"{C['bold']}──────────────────────────────{C['reset']}")
    lines.append(f"🕒 Last Update: {C['cyan']}{now.strftime('%Y-%m-%d %H:%M:%S UTC')}{C['reset']}")

    sr_txt = f"{success_rate*100:.0f}%" if isinstance(success_rate, (int, float)) else "—"
    av_txt = f"{avg_elapsed:.2f}s" if isinstance(avg_elapsed, (int, float)) else "—"
    rn_txt = f"{runs}" if runs is not None else "—"

    lines.append(f"📈 Success Rate: {C['bold']}{sr_txt}{C['reset']}   Avg Time: {C['bold']}{av_txt}{C['reset']}   Runs: {C['bold']}{rn_txt}{C['reset']}")
    lines.append(f"{C[color]}● System Status: {label}{C['reset']}")
    lines.append("──────────────────────────────")

    # 共有バス最新
    if bus_last:
        ts = bus_last.get("timestamp", "—")
        phase = bus_last.get("phase", "—")
        status = bus_last.get("status", "—")
        info = {k: v for k, v in bus_last.items() if k not in ("timestamp", "phase", "status")}
        lines.append(f"Last Bus Entry:")
        lines.append(f"  time   : {ts}")
        lines.append(f"  phase  : {phase}")
        lines.append(f"  status : {status}")
        if info:
            lines.append(f"  extra  : {json.dumps(info, ensure_ascii=False)[:120]}")
    else:
        lines.append("Last Bus Entry: (no records)")

    lines.append("──────────────────────────────")
    lines.append("AutoCycle Log (tail):")
    if tail:
        for line in tail:
            lines.append(f"  {C['gray']}{line}{C['reset']}")
    else:
        lines.append("  (no records)")
    lines.append("──────────────────────────────")
    lines.append("Press [r] to refresh, [q] to quit")
    
    return "\n".join(lines)

def render_full_dashboard():
    """
    Render the full dashboard including license panel for use in Live() context.
    This ensures the license panel is always visible at the top.
    Returns a Rich Group renderable.
    """
    from rich.console import Group
    
    license_panel = render_license_panel()
    dashboard_content = render_dashboard()
    
    # Combine license panel and dashboard content using Group
    # This allows Live() to properly render both components
    return Group(license_panel, dashboard_content)

# ──────────────────────────────────────────────────────────────────────────────
# キー入力（非ブロッキング）
# ──────────────────────────────────────────────────────────────────────────────

def get_key_nonblock(timeout: float) -> Optional[str]:
    """
    timeout 秒以内に 1 文字キーを取得（なければ None）
    Windows: msvcrt
    Unix   : select + sys.stdin (簡易)
    """
    if os.name == "nt":
        import msvcrt
        start = time.time()
        while time.time() - start < timeout:
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                return ch.lower()
            time.sleep(0.05)
        return None
    else:
        import select
        r, _, _ = select.select([sys.stdin], [], [], timeout)
        if r:
            ch = sys.stdin.read(1)
            return ch.lower()
        return None

# ──────────────────────────────────────────────────────────────────────────────
# メインループ
# ──────────────────────────────────────────────────────────────────────────────

def main():
    # 実行場所の表示（パス誤りデバッグに役立つ）
    base = project_root()
    reports = pjoin("reports")
    console.print(f"{C['dim']}[debug] project_root={base}{C['reset']}")
    console.print(f"{C['dim']}[debug] reports_dir={reports}{C['reset']}")
    
    # Print license status panel BEFORE any Live() or console.clear() calls
    # Use console.print() outside Live() context
    license_panel = render_license_panel()
    console.print(license_panel)
    
    # Add a short sleep to let the license panel render fully before entering Live()
    time.sleep(0.3)
    
    interval = 5.0  # 秒
    
    # Use Live() context for the dashboard updates
    # Include license panel in Live() context so it stays visible
    with Live(render_full_dashboard(), refresh_per_second=1, console=console) as live:
        while True:
            try:
                # Update the live display (includes license panel at top)
                live.update(render_full_dashboard())
                
                key = get_key_nonblock(interval)
                if key == "q":
                    console.clear()
                    console.print("Bye.")
                    return
                elif key == "r":
                    # 即時再描画
                    live.update(render_full_dashboard())
                    # 次の待機に入る（ちょい待ち）
                    time.sleep(0.2)
            except KeyboardInterrupt:
                console.clear()
                console.print("Interrupted. Bye.")
                return
            except Exception as e:
                console.clear()
                console.print(f"{C['red']}[ERROR]{C['reset']} {e!r}")
                time.sleep(1.5)

if __name__ == "__main__":
    main()
