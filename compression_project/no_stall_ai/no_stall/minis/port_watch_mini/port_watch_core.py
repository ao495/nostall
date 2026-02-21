from __future__ import annotations

import os
import platform
import re
import subprocess
import sys
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Any, Set

import psutil

# Evolution Logger のインポート
try:
    from ...utils.evolution_logger import log_event
    EVOLUTION_LOGGER_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.utils.evolution_logger import log_event
        EVOLUTION_LOGGER_AVAILABLE = True
    except ImportError:
        EVOLUTION_LOGGER_AVAILABLE = False


@dataclass
class PortInfo:
    pid: Optional[int]
    port: int
    laddr: str
    status: str
    proc_name: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class PortWatchCore:
    """
    ポート監視 & 解放用の小型コア（Windows完全対応版 v2.1）。

    主な機能:
    - 現在 LISTEN 中のポート一覧取得
    - 指定ポートを使用しているプロセスの kill
    - before/after スナップショット付きの scan_and_clean
    - FIN_WAIT_2 / CLOSE_WAIT の自動クリーンアップ（v2.1 新機能）

    Windows 対応:
    - kind="all" を強制使用（kind="" は無効）
    - psutil 失敗時は netstat フォールバック
    - LISTEN 検出の堅牢化
    - FIN_WAIT_2 / CLOSE_WAIT ペアの自動検出とクリーンアップ
    """

    def __init__(self) -> None:
        self.platform = platform.system().lower()
        self.is_windows = sys.platform.startswith("win")

    # ---------- 内部ユーティリティ ----------

    def _safe_kind(self) -> str:
        """
        psutil.net_connections() の kind 引数を安全に返す。
        Windows では必ず "all" を返す（kind="" は無効）。
        """
        if self.is_windows:
            return "all"
        return "inet"

    def _is_listen_status(self, status: Any) -> bool:
        """
        LISTEN 状態かどうかを判定（psutil.CONN_LISTEN と文字列の両方に対応）。
        """
        if status is None:
            return False
        # psutil.CONN_LISTEN 定数との比較
        if hasattr(psutil, "CONN_LISTEN") and status == psutil.CONN_LISTEN:
            return True
        # 文字列としての比較（大文字小文字を無視）
        status_str = str(status).upper()
        return status_str == "LISTEN" or status_str == "LISTENING"

    def _is_fin_wait_status(self, status: Any) -> bool:
        """
        FIN_WAIT_2 / CLOSE_WAIT / TIME_WAIT 状態かどうかを判定。
        """
        if status is None:
            return False
        status_str = str(status).upper()
        return status_str in ("FIN_WAIT_2", "CLOSE_WAIT", "TIME_WAIT", "FIN_WAIT2")

    def _iter_listen_connections(self) -> List[psutil._common.sconn]:
        """
        LISTEN 状態の接続を列挙（Windows でも必ず動くようにする）。
        psutil が失敗した場合は空リストを返す（フォールバックは呼び出し側で処理）。
        """
        try:
            kind = self._safe_kind()
            conns = psutil.net_connections(kind=kind)
            listen_conns = [
                c for c in conns
                if self._is_listen_status(c.status) and c.laddr
            ]
            return listen_conns
        except Exception:
            # psutil が失敗した場合は空リストを返す
            # Windows では _windows_fallback_scan で補完される
            return []

    def _windows_fallback_scan(self, target_ports: Set[int]) -> Dict[int, Set[int]]:
        """
        Windows で psutil が拾えない場合のフォールバック。
        netstat -ano を使ってポート→PID のマッピングを取得。
        正規表現で確実に PID を抽出する。
        """
        port_map: Dict[int, Set[int]] = {p: set() for p in target_ports}
        try:
            for port in target_ports:
                cmd = f'netstat -ano | findstr :{port}'
                cp = subprocess.run(
                    cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    check=False,
                )
                if cp.returncode == 0 and cp.stdout:
                    # Windows netstat 出力例: "  TCP    127.0.0.1:8412     0.0.0.0:0      LISTENING     27156"
                    # ポート番号を含む行から、最後の数字（PID）を正規表現で抽出
                    for line in cp.stdout.strip().splitlines():
                        # ポート番号を含む行かチェック
                        if f':{port}' in line:
                            # 行の最後の数字（PID）を抽出
                            # 例: "  TCP    127.0.0.1:8412     0.0.0.0:0      LISTENING     27156"
                            # 最後の数字を探す
                            pid_matches = re.findall(r'\b(\d+)\s*$', line.strip())
                            if pid_matches:
                                pid_str = pid_matches[-1]  # 最後の数字
                                if pid_str.isdigit():
                                    port_map[port].add(int(pid_str))
        except Exception:
            pass
        return port_map

    def list_ports(
        self,
        ports: Optional[List[int]] = None,
        only_listen: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        現在使用中のポート一覧を返す。
        ports を指定した場合、そのポートだけをフィルタ。
        """
        result: List[PortInfo] = []
        
        try:
            if only_listen:
                conns = self._iter_listen_connections()
            else:
                # 全接続を取得（LISTEN 以外も含む）
                kind = self._safe_kind()
                conns = psutil.net_connections(kind=kind)
        except Exception:
            conns = []

        target_ports: Optional[Set[int]] = set(ports) if ports else None

        for c in conns:
            if not c.laddr:
                continue
            port = c.laddr.port
            if target_ports is not None and port not in target_ports:
                continue

            pid = c.pid
            name = None
            if pid is not None:
                try:
                    name = psutil.Process(pid).name()
                except Exception:
                    name = None

            info = PortInfo(
                pid=pid,
                port=port,
                laddr=f"{c.laddr.ip}:{port}",
                status=str(c.status) if c.status else "UNKNOWN",
                proc_name=name,
            )
            result.append(info)

        # port & pid でソートして見やすく
        result.sort(key=lambda x: (x.port, x.pid or -1))
        return [r.to_dict() for r in result]

    def kill_by_ports(
        self,
        ports: List[int],
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        指定ポートを使用しているプロセスを kill する。
        dry_run=True のときは kill せずに対象一覧だけ返す。
        """
        conns = self._iter_listen_connections()
        target_ports: Set[int] = set(ports)

        pids: Set[int] = set()
        port_map: Dict[int, Set[int]] = {p: set() for p in target_ports}

        for c in conns:
            if not c.laddr:
                continue
            port = c.laddr.port
            if port not in target_ports:
                continue
            if c.pid is None:
                continue
            pids.add(c.pid)
            port_map[port].add(c.pid)

        # Windows で psutil が拾えなかった場合、netstat フォールバックを使う
        if self.is_windows and not pids:
            fallback_map = self._windows_fallback_scan(target_ports)
            for port, pids_for_port in fallback_map.items():
                if pids_for_port:
                    port_map[port].update(pids_for_port)
                    pids.update(pids_for_port)

        actions: Dict[str, Any] = {
            "targets": {
                str(port): sorted(list(pids_for_port))
                for port, pids_for_port in port_map.items()
                if pids_for_port
            },
            "killed": {},
            "errors": {},
            "dry_run": dry_run,
        }

        if dry_run or not pids:
            return actions

        for pid in sorted(pids):
            try:
                if self.is_windows:
                    # Windows: taskkill を使う
                    cp = subprocess.run(
                        ["taskkill", "/F", "/PID", str(pid)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if cp.returncode == 0:
                        actions["killed"][str(pid)] = "taskkill /F succeeded"
                    else:
                        actions["errors"][str(pid)] = cp.stderr.strip() or cp.stdout.strip()
                else:
                    # Unix 系
                    os.kill(pid, 9)
                    actions["killed"][str(pid)] = "os.kill(SIGKILL) succeeded"
            except Exception as e:
                actions["errors"][str(pid)] = repr(e)

        return actions

    def scan_and_clean(
        self,
        ports: Optional[List[int]] = None,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """
        before/after のスナップショット付きでポート掃除。
        """
        ports = ports or []
        before = self.list_ports(ports=ports or None, only_listen=True)

        if ports:
            kill_result = self.kill_by_ports(ports=ports, dry_run=dry_run)
        else:
            # ポート未指定なら何もしない（将来的にはポリシー検出とかに使える）
            kill_result = {
                "targets": {},
                "killed": {},
                "errors": {},
                "dry_run": dry_run,
            }

        after = self.list_ports(ports=ports or None, only_listen=True)

        return {
            "before": before,
            "action": kill_result,
            "after": after,
        }

    # ---------- FIN_WAIT_2 / CLOSE_WAIT 自動クリーンアップ（v2.1 新機能） ----------

    def _detect_fin_wait_connections(
        self, target_ports: Optional[Set[int]] = None
    ) -> Dict[str, List[psutil._common.sconn]]:
        """
        FIN_WAIT_2 / CLOSE_WAIT 状態の接続を検出。
        
        Returns:
            {
                "fin_wait_2": [接続リスト],
                "close_wait": [接続リスト],
                "time_wait": [接続リスト]
            }
        """
        result: Dict[str, List[psutil._common.sconn]] = {
            "fin_wait_2": [],
            "close_wait": [],
            "time_wait": [],
        }
        
        try:
            kind = self._safe_kind()
            conns = psutil.net_connections(kind=kind)
            
            for c in conns:
                if not c.laddr:
                    continue
                
                # ポートフィルタ
                if target_ports is not None and c.laddr.port not in target_ports:
                    continue
                
                status_str = str(c.status).upper() if c.status else ""
                
                if "FIN_WAIT_2" in status_str or "FIN_WAIT2" in status_str:
                    result["fin_wait_2"].append(c)
                elif "CLOSE_WAIT" in status_str:
                    result["close_wait"].append(c)
                elif "TIME_WAIT" in status_str:
                    result["time_wait"].append(c)
                    
        except Exception:
            pass
        
        return result

    def _find_connection_pairs(
        self, fin_wait_2_list: List[psutil._common.sconn], 
        close_wait_list: List[psutil._common.sconn]
    ) -> List[Dict[str, Any]]:
        """
        同じポートで FIN_WAIT_2 と CLOSE_WAIT のペアを検出。
        
        Returns:
            [{"fin_wait_2": conn, "close_wait": conn, "port": int}, ...]
        """
        pairs = []
        
        # ポートごとにグループ化
        fin_wait_by_port: Dict[int, List[psutil._common.sconn]] = {}
        for conn in fin_wait_2_list:
            port = conn.laddr.port
            if port not in fin_wait_by_port:
                fin_wait_by_port[port] = []
            fin_wait_by_port[port].append(conn)
        
        close_wait_by_port: Dict[int, List[psutil._common.sconn]] = {}
        for conn in close_wait_list:
            port = conn.laddr.port
            if port not in close_wait_by_port:
                close_wait_by_port[port] = []
            close_wait_by_port[port].append(conn)
        
        # 同じポートでペアを検出
        for port in set(fin_wait_by_port.keys()) & set(close_wait_by_port.keys()):
            for fin_conn in fin_wait_by_port[port]:
                for close_conn in close_wait_by_port[port]:
                    pairs.append({
                        "port": port,
                        "fin_wait_2": fin_conn,
                        "close_wait": close_conn,
                    })
        
        return pairs

    def _kill_pid_safe(self, pid: int) -> Dict[str, Any]:
        """
        安全にPIDをkill（Windows / Unix 対応）。
        
        Returns:
            {"success": bool, "message": str, "error": Optional[str]}
        """
        try:
            if self.is_windows:
                cp = subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if cp.returncode == 0:
                    return {"success": True, "message": f"taskkill /F succeeded (PID {pid})"}
                else:
                    error_msg = cp.stderr.strip() or cp.stdout.strip()
                    return {"success": False, "message": f"taskkill failed", "error": error_msg}
            else:
                os.kill(pid, 9)
                return {"success": True, "message": f"os.kill(SIGKILL) succeeded (PID {pid})"}
        except ProcessLookupError:
            return {"success": True, "message": f"Process {pid} already terminated"}
        except Exception as e:
            return {"success": False, "message": f"Kill failed", "error": repr(e)}

    def cleanup_fin_wait_states(
        self,
        ports: Optional[List[int]] = None,
        dry_run: bool = False,
        auto_retry: bool = True,
    ) -> Dict[str, Any]:
        """
        FIN_WAIT_2 / CLOSE_WAIT 状態を自動クリーンアップ（v2.1 新機能）。
        
        Windows の決め技:
        1. CLOSE_WAIT を先に kill
        2. FIN_WAIT_2 の残骸をチェック
        3. TIME_WAIT の PID が 0 → 解放待ち
        4. 再試行してポートを即起動
        
        Parameters:
            ports: 対象ポート（None の場合は全ポート）
            dry_run: True の場合は kill せずに対象一覧だけ返す
            auto_retry: True の場合は自動リトライ（将来の拡張用）
        
        Returns:
            {
                "detected": {
                    "fin_wait_2": [...],
                    "close_wait": [...],
                    "time_wait": [...],
                    "pairs": [...]
                },
                "actions": {
                    "killed": {...},
                    "errors": {...}
                },
                "logs": [...]
            }
        """
        target_ports: Optional[Set[int]] = set(ports) if ports else None
        
        # 検出
        detected = self._detect_fin_wait_connections(target_ports)
        pairs = self._find_connection_pairs(detected["fin_wait_2"], detected["close_wait"])
        
        logs: List[str] = []
        actions: Dict[str, Any] = {
            "killed": {},
            "errors": {},
        }
        
        # ログ出力
        if detected["fin_wait_2"]:
            for conn in detected["fin_wait_2"]:
                port = conn.laddr.port
                pid = conn.pid
                log_msg = f"[PortWatch] FIN_WAIT_2 detected on port {port} (pid {pid})"
                logs.append(log_msg)
        
        if detected["close_wait"]:
            for conn in detected["close_wait"]:
                port = conn.laddr.port
                pid = conn.pid
                log_msg = f"[PortWatch] CLOSE_WAIT detected on port {port} (pid {pid})"
                logs.append(log_msg)
        
        if pairs:
            for pair in pairs:
                port = pair["port"]
                fin_pid = pair["fin_wait_2"].pid
                close_pid = pair["close_wait"].pid
                log_msg = f"[PortWatch] Connection pair found on port {port} (FIN_WAIT_2: pid {fin_pid}, CLOSE_WAIT: pid {close_pid})"
                logs.append(log_msg)
        
        if dry_run:
            return {
                "detected": {
                    "fin_wait_2": [{"port": c.laddr.port, "pid": c.pid} for c in detected["fin_wait_2"]],
                    "close_wait": [{"port": c.laddr.port, "pid": c.pid} for c in detected["close_wait"]],
                    "time_wait": [{"port": c.laddr.port, "pid": c.pid} for c in detected["time_wait"]],
                    "pairs": pairs,
                },
                "actions": actions,
                "logs": logs,
                "dry_run": True,
            }
        
        # 安全な kill sequence: CLOSE_WAIT を先に kill
        killed_pids: Set[int] = set()
        
        # 1. CLOSE_WAIT を先に kill
        for conn in detected["close_wait"]:
            if conn.pid is None:
                continue
            if conn.pid in killed_pids:
                continue
            
            result = self._kill_pid_safe(conn.pid)
            if result["success"]:
                actions["killed"][str(conn.pid)] = result["message"]
                killed_pids.add(conn.pid)
                logs.append(f"[PortWatch] CLOSE_WAIT partner (pid {conn.pid}) killed")
            else:
                actions["errors"][str(conn.pid)] = result.get("error", "Unknown error")
                logs.append(f"[PortWatch] Failed to kill CLOSE_WAIT (pid {conn.pid}): {result.get('error', 'Unknown')}")
        
        # 2. FIN_WAIT_2 の残骸をチェックして kill
        for conn in detected["fin_wait_2"]:
            if conn.pid is None:
                continue
            if conn.pid in killed_pids:
                continue
            
            # パートナーが既に死んでいる場合、FIN_WAIT_2 も kill
            is_paired = any(
                p["fin_wait_2"].pid == conn.pid or p["close_wait"].pid == conn.pid
                for p in pairs
            )
            
            if is_paired:
                result = self._kill_pid_safe(conn.pid)
                if result["success"]:
                    actions["killed"][str(conn.pid)] = result["message"]
                    killed_pids.add(conn.pid)
                    logs.append(f"[PortWatch] FIN_WAIT_2 (pid {conn.pid}) killed after partner cleanup")
                else:
                    actions["errors"][str(conn.pid)] = result.get("error", "Unknown error")
        
        # 3. TIME_WAIT は OS が自動解放するため、ログだけ記録
        if detected["time_wait"]:
            for conn in detected["time_wait"]:
                port = conn.laddr.port
                logs.append(f"[PortWatch] TIME_WAIT on port {port} (OS will auto-release)")
        
        # 4. ポート解放確認
        freed_ports: List[int] = []
        if target_ports:
            for port in target_ports:
                current_conns = self.list_ports(ports=[port], only_listen=False)
                if not current_conns:
                    freed_ports.append(port)
                    logs.append(f"[PortWatch] Port {port} now free, ready for restart")
        
        result = {
            "detected": {
                "fin_wait_2": [{"port": c.laddr.port, "pid": c.pid} for c in detected["fin_wait_2"]],
                "close_wait": [{"port": c.laddr.port, "pid": c.pid} for c in detected["close_wait"]],
                "time_wait": [{"port": c.laddr.port, "pid": c.pid} for c in detected["time_wait"]],
                "pairs": [{"port": p["port"], "fin_pid": p["fin_wait_2"].pid, "close_pid": p["close_wait"].pid} for p in pairs],
            },
            "actions": actions,
            "freed_ports": freed_ports,
            "logs": logs,
            "dry_run": False,
        }
        
        # 進化ログに記録（1回の呼び出しにつき1イベント）
        if EVOLUTION_LOGGER_AVAILABLE:
            try:
                log_event(
                    event_type="fin_wait_cleanup",
                    src="PortWatchCore",
                    meta={
                        "ports": ports or [],
                        "detected_count": {
                            "fin_wait_2": len(detected["fin_wait_2"]),
                            "close_wait": len(detected["close_wait"]),
                            "time_wait": len(detected["time_wait"]),
                            "pairs": len(pairs),
                        },
                        "killed_count": len(actions["killed"]),
                        "error_count": len(actions["errors"]),
                        "freed_ports": freed_ports,
                        "dry_run": dry_run,
                    }
                )
            except Exception as e:
                # ログ記録失敗は警告のみ（処理は続行）
                pass
        
        return result
