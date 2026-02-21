"""
mini_manager.py

Mini Manager - 大量Miniの登録・起動・停止の自動化
minis/ ディレクトリをスキャンして、自動で Mini を認識・起動・管理
"""
import os
import json
import subprocess
import sys
import time
import signal
import random
import uuid
from pathlib import Path
from typing import Dict, Optional, Any, List

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

BASE_DIR = Path(__file__).resolve().parent
MINIS_DIR = BASE_DIR / "minis"

DEFAULT_PORT_START = 8300
HUB_URL = "http://127.0.0.1:8100"


class MiniManager:
    """Mini Manager - 大量Miniの登録・起動・停止の自動化"""
    
    def __init__(self):
        self.minis: Dict[str, Dict[str, Any]] = {}
        self.processes: Dict[str, subprocess.Popen] = {}
        self._scan_minis()
    
    def _scan_minis(self):
        """minis/ 配下の profile.json をすべて読む"""
        if not MINIS_DIR.exists():
            print(f"[WARNING] Minis directory not found: {MINIS_DIR}")
            return
        
        for name in os.listdir(MINIS_DIR):
            mini_path = MINIS_DIR / name
            
            # ディレクトリのみを対象
            if not mini_path.is_dir():
                continue
            
            profile_path = mini_path / "profile.json"
            
            if profile_path.exists():
                try:
                    with open(profile_path, "r", encoding="utf-8") as f:
                        profile = json.load(f)
                    
                    self.minis[name] = {
                        "name": name,
                        "path": mini_path,
                        "profile": profile,
                        "port": None,
                    }
                except Exception as e:
                    print(f"[WARNING] Failed to load profile for {name}: {e}")
    
    def assign_ports(self, start: int = DEFAULT_PORT_START):
        """ポートを自動割り当て"""
        port = start
        for name in sorted(self.minis.keys()):
            self.minis[name]["port"] = port
            port += 1
    
    def _get_mini_module(self, profile: Dict[str, Any]) -> str:
        """Mini のモジュールパスを取得"""
        # profile.json に module フィールドがあればそれを使用
        if "module" in profile:
            return profile["module"]
        
        # role または mini_type に基づいて決定
        role = profile.get("role")
        mini_type = profile.get("mini_type", "")
        
        # role が指定されている場合は role を優先
        if role == "reviewer":
            return "no_stall_ai.no_stall.mini_services.mini_reviewer_001:app"
        elif role == "optimizer":
            return "no_stall_ai.no_stall.mini_services.mini_optimizer_001:app"
        
        # mini_type に基づいて決定
        if mini_type == "clarify":
            return "no_stall_ai.no_stall.mini_services.mini_clarify_001:app"
        elif mini_type == "commit":
            return "no_stall_ai.no_stall.mini_services.mini_commit_001:app"
        elif mini_type == "reviewer":
            return "no_stall_ai.no_stall.mini_services.mini_reviewer_001:app"
        elif mini_type == "optimizer":
            return "no_stall_ai.no_stall.mini_services.mini_optimizer_001:app"
        elif mini_type == "inspector":
            return "no_stall_ai.no_stall.mini_services.mini_inspector_001:app"
        
        # デフォルト
        return "no_stall_ai.no_stall.mini_services.mini_clarify_001:app"
    
    def start_all(self):
        """全Miniを起動"""
        print("[MiniManager] Starting all minis…")
        self.assign_ports()
        
        if not self.minis:
            print("[WARNING] No minis found in minis/ directory")
            return False
        
        for name, info in sorted(self.minis.items()):
            port = info["port"]
            profile = info["profile"]
            mini_id = profile.get("mini_id", name)
            mini_type = profile.get("mini_type", "")
            
            # モジュールパスを取得
            module = self._get_mini_module(profile)
            
            # 環境変数を設定
            env = os.environ.copy()
            env["MINI_ID"] = mini_id
            env["MINI_PORT"] = str(port)
            env["NOSTALL_URL"] = HUB_URL
            
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                module,
                "--host", "127.0.0.1",
                "--port", str(port),
            ]
            
            print(f"[Start] {name} ({mini_id}) → port {port}")
            
            try:
                # Windowsの場合、新しいコンソールウィンドウで起動
                creation_flags = 0
                if sys.platform == "win32":
                    creation_flags = subprocess.CREATE_NEW_CONSOLE
                
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(BASE),
                    env=env,
                    creationflags=creation_flags
                )
                
                self.processes[name] = proc
                time.sleep(0.2)  # 起動間隔
            except Exception as e:
                print(f"[ERROR] Failed to start {name}: {e}")
        
        print(f"[MiniManager] All minis started ({len(self.processes)}/{len(self.minis)})")
        return True
    
    def stop_single(self, mini_name: str) -> bool:
        """
        単一のMiniを停止
        
        Parameters
        ----------
        mini_name : str
            Mini名（ディレクトリ名）
        
        Returns
        -------
        bool
            成功した場合True
        """
        if mini_name not in self.processes:
            print(f"[WARNING] Mini '{mini_name}' is not running")
            return False
        
        proc = self.processes[mini_name]
        print(f"[Stop] {mini_name}")
        
        try:
            if sys.platform == "win32":
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
            else:
                proc.send_signal(signal.SIGTERM)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
            
            del self.processes[mini_name]
            print(f"[OK] Mini '{mini_name}' stopped")
            return True
        except Exception as e:
            print(f"[ERROR] Failed to stop {mini_name}: {e}")
            return False
    
    def stop_all(self):
        """全Miniを停止"""
        print("[MiniManager] Stopping all minis…")
        
        if not self.processes:
            print("[INFO] No running processes found")
            return
        
        for name, proc in list(self.processes.items()):
            print(f"[Stop] {name}")
            try:
                if sys.platform == "win32":
                    proc.terminate()
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                else:
                    proc.send_signal(signal.SIGTERM)
                    try:
                        proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
            except Exception as e:
                print(f"[WARNING] Failed to stop {name}: {e}")
        
        self.processes.clear()
        print("[MiniManager] All minis stopped")
    
    def restart(self):
        """全Miniを再起動"""
        print("[MiniManager] Restarting all minis…")
        self.stop_all()
        time.sleep(1)
        self.start_all()
    
    def status(self):
        """ステータスを表示"""
        print("=" * 80)
        print("=== Mini Status ===")
        print("=" * 80)
        
        if not self.minis:
            print("  (No minis found)")
            return
        
        for name, info in sorted(self.minis.items()):
            port = info.get("port", "-")
            profile = info["profile"]
            mini_id = profile.get("mini_id", name)
            
            # プロセス状態を確認
            alive = False
            pid = None
            if name in self.processes:
                proc = self.processes[name]
                if proc.poll() is None:
                    alive = True
                    pid = proc.pid
            
            status_str = f"alive={alive}"
            if pid:
                status_str += f" (PID: {pid})"
            
            print(f"{name:30}  port={str(port):<5}  {status_str}")
        
        print("=" * 80)
        print(f"Total: {len(self.minis)} minis")
        print(f"Running: {len(self.processes)} processes")
    
    def mutate_clarify_mini(self, count: int = 1) -> List[str]:
        """
        STEP2: depth-aware突然変異モード
        depth付きClarify Miniを自動生成
        
        Parameters
        ----------
        count : int
            生成するMiniの数（デフォルト: 1）
        
        Returns
        -------
        List[str]
            生成されたMini名のリスト
        """
        created_minis = []
        
        # depth別の性格定義
        depth_traits = {
            0: {
                "styles": ["precise", "fast", "friendly"],
                "system_prompts": [
                    "常に不足情報をピンポイントで質問し、最小限の質問でタスク可能状態まで持っていくClarifyアシスタント。",
                    "瞬発的に誤飲を排除し、最短で明確化を完了するClarifyアシスタント。",
                    "親しみやすい口調で、ユーザーが答えやすい質問を生成するClarifyアシスタント。"
                ],
                "temperatures": [0.1, 0.2, 0.3],
                "max_tokens": [256, 512]
            },
            1: {
                "styles": ["reasoning", "contextual", "cautious"],
                "system_prompts": [
                    "論理的な推論を重視し、前提条件や因果関係を明確にする質問を行うClarifyアシスタント。",
                    "文脈を深く理解し、抜け漏れや誤飲を確実に拾うClarifyアシスタント。",
                    "慎重に前提条件を確認し、目的不明・主語不明を徹底的に排除するClarifyアシスタント。"
                ],
                "temperatures": [0.2, 0.3, 0.4],
                "max_tokens": [512, 768, 1024]
            },
            3: {
                "styles": ["structural", "analytical", "multi_view"],
                "system_prompts": [
                    "全体の構造化を担当し、多視点化・構造化・衝突検知を行うClarifyアシスタント。",
                    "アーキテクチャ全体を分析し、整合性と一貫性を確保するClarifyアシスタント。",
                    "複数の視点から問題を分析し、潜在的な衝突や矛盾を検出するClarifyアシスタント。"
                ],
                "temperatures": [0.3, 0.4, 0.5],
                "max_tokens": [1024, 1536, 2048]
            }
        }
        
        for _ in range(count):
            # depthをランダム選択
            depth = random.choice([0, 1, 3])
            traits = depth_traits[depth]
            
            # 性格をランダム選択
            style = random.choice(traits["styles"])
            system_prompt = random.choice(traits["system_prompts"])
            temperature = random.choice(traits["temperatures"])
            max_tokens = random.choice(traits["max_tokens"])
            
            # Mini IDを生成
            mini_id = f"mini_clarify_{style}_{depth}_{uuid.uuid4().hex[:8]}"
            mini_name = mini_id
            
            # ディレクトリを作成
            mini_dir = MINIS_DIR / mini_name
            mini_dir.mkdir(parents=True, exist_ok=True)
            
            # profile.jsonを作成
            profile = {
                "mini_type": "clarify",
                "role": "clarify",
                "depth": depth,
                "base_url": f"http://127.0.0.1:{DEFAULT_PORT_START + len(self.minis)}",
                "system_prompt": system_prompt,
                "style": style,
                "tags": [
                    "clarify",
                    "generic",
                    style,
                    f"depth{depth}",
                    "mutated"
                ],
                "parameters": {
                    "temperature": temperature,
                    "max_tokens": max_tokens
                },
                "mini_id": mini_id,
                "module": "no_stall_ai.no_stall.mini_services.mini_clarify_001:app"
            }
            
            profile_path = mini_dir / "profile.json"
            with open(profile_path, "w", encoding="utf-8") as f:
                json.dump(profile, f, indent=2, ensure_ascii=False)
            
            # Mini Managerに登録
            self.minis[mini_name] = {
                "name": mini_name,
                "path": mini_dir,
                "profile": profile,
                "port": None,
            }
            
            created_minis.append(mini_name)
            print(f"[Mutate] Created clarify mini: {mini_name} (depth={depth}, style={style})")
        
        return created_minis


def main():
    """メイン処理"""
    import argparse
    
    parser = argparse.ArgumentParser(description="NoStall Mini Manager")
    parser.add_argument(
        "command",
        choices=["start", "stop", "stop-single", "restart", "status", "mutate"],
        help="Command to execute"
    )
    parser.add_argument(
        "--name",
        type=str,
        help="Mini name (required for stop-single)"
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="Number of minis to create (for mutate command)"
    )
    
    args = parser.parse_args()
    
    mm = MiniManager()
    
    if args.command == "start":
        mm.start_all()
    elif args.command == "stop":
        mm.stop_all()
    elif args.command == "stop-single":
        if not args.name:
            print("[ERROR] --name is required for stop-single command")
            sys.exit(1)
        mm.stop_single(args.name)
    elif args.command == "restart":
        mm.restart()
    elif args.command == "status":
        mm.status()
    elif args.command == "mutate":
        created = mm.mutate_clarify_mini(count=args.count)
        print(f"\n[Mutate] Created {len(created)} clarify mini(s): {', '.join(created)}")


if __name__ == "__main__":
    main()

