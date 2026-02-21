"""
launch_all.py
NoStall Mini Launcher - 全Miniを一括起動（Windows非表示ウィンドウ対応版）

使い方:
    python -m no_stall.launch_all
    または
    python no_stall/launch_all.py
"""
import os
import sys
import subprocess
import platform
import json
import time
from pathlib import Path

# プロジェクトルートをパスに追加
# launch_all.py の場所: no_stall_ai/no_stall/launch_all.py
# プロジェクトルート: no_stall_ai/
BASE = Path(__file__).resolve().parents[1]  # no_stall_ai
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# Windows環境でのUTF-8エンコーディング設定
if sys.platform == "win32":
    os.environ["PYTHONIOENCODING"] = "utf-8"
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')

PROCESSES = []

# Mini一覧（commander_config.jsonから取得、なければデフォルト）
DEFAULT_MINIS = [
    ("ClarifyMini", "no_stall.minis.clarify_mini.service", 8301),
    ("FixMini", "no_stall.minis.fix_mini.service", 8302),
    ("CheckMini", "no_stall.minis.check_mini.service", 8303),
    ("GenerateMini", "no_stall.minis.generate_mini.service", 8304),
    ("GitHubMini", "no_stall.minis.github_mini.service", 8412),
    ("PortWatchMini", "no_stall.minis.port_watch_mini.service", 8490),
    ("AggregatorMini", "no_stall.minis.aggregator_mini.service", 8320),
    ("ErrorDetectMini", "no_stall.minis.error_detect_mini.service", 8312),
    ("SelfAuditMini", "no_stall.minis.self_audit_mini.service", 8311),
    ("ReasoningLogMini", "no_stall.minis.reasoning_log_mini.service", 8310),
    ("RecoveryAnalyzerMini", "no_stall.minis.recovery_analyzer_mini.service", 8330),
    # RecoveryMini はフォルダが存在しないため一時的にコメントアウト
    # ("RecoveryMini", "no_stall.minis.recovery_mini.service", 8405),
    ("MetaAutohealOptimizerMini", "no_stall.minis.meta_autoheal_optimizer.service", 8314),
]


def load_mini_config():
    """commander_config.jsonからMini設定を読み込む"""
    # commander_config.json は configs/ ディレクトリにある
    config_path = BASE / "configs" / "commander_config.json"
    if not config_path.exists():
        return None
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        return config
    except Exception as e:
        print(f"[WARN] Failed to load commander_config.json: {e}")
        return None


def get_mini_list():
    """起動するMiniのリストを取得"""
    config = load_mini_config()
    if not config:
        # デフォルト設定を使用
        print("[WARN] commander_config.json not found, using defaults")
        return DEFAULT_MINIS
    
    minis = []
    
    # "minis" 辞書がある場合はそれを使用（推奨）
    if "minis" in config and isinstance(config["minis"], dict):
        for mini_key, mini_config in config["minis"].items():
            if not isinstance(mini_config, dict):
                continue
            
            port = mini_config.get("port")
            if not port:
                continue
            
            # module フィールドがあればそれを使用、なければ推測
            module_path = mini_config.get("module")
            if not module_path:
                # Mini名からモジュールパスを推測
                mini_key_lower = mini_key.lower()
                module_path = f"no_stall.minis.{mini_key_lower}_mini.service"
                
                # 特殊ケース
                if mini_key == "recoveryanalyzer":
                    module_path = "no_stall.minis.recovery_analyzer_mini.service"
                elif mini_key == "metaautohealoptimizer":
                    module_path = "no_stall.minis.meta_autoheal_optimizer.service"
                elif mini_key == "networkwatch":
                    module_path = "no_stall.minis.network_watch_mini.service"
                elif mini_key == "portwatch":
                    module_path = "no_stall.minis.port_watch_mini.service"
                elif mini_key == "github":
                    module_path = "no_stall.minis.github_mini.service"
                elif mini_key == "rulesmanager":
                    module_path = "no_stall.minis.rules_manager_mini"
            
            # name フィールドがあればそれを使用、なければ推測
            mini_name = mini_config.get("name")
            if not mini_name:
                # mini_key から Mini名を推測（例: "clarify" -> "ClarifyMini"）
                mini_name = mini_key.capitalize() + "Mini"
                # 特殊ケース
                if mini_key == "portwatch":
                    mini_name = "PortwatchMini"
                elif mini_key == "errordetect":
                    mini_name = "ErrorDetectMini"
                elif mini_key == "selfaudit":
                    mini_name = "SelfAuditMini"
                elif mini_key == "reasoninglog":
                    mini_name = "ReasoningLogMini"
                elif mini_key == "recoveryanalyzer":
                    mini_name = "RecoveryAnalyzerMini"
                elif mini_key == "rulesmanager":
                    mini_name = "RulesmanagerMini"
                elif mini_key == "networkwatch":
                    mini_name = "NetworkWatchMini"
                elif mini_key == "metaautohealoptimizer":
                    mini_name = "MetaAutohealOptimizerMini"
            
            minis.append((mini_name, module_path, port))
    else:
        # 後方互換性: トップレベルのMini名（"ClarifyMini"形式）を処理
        for mini_name, mini_config in config.items():
            if mini_name in ["Commander", "Hub", "zero_token_minis", "minis"]:
                continue
            
            if not isinstance(mini_config, dict):
                continue
            
            port = mini_config.get("port")
            if not port:
                continue
            
            # Mini名からモジュールパスを推測
            mini_key = mini_name.lower().replace("mini", "").replace("_", "")
            module_path = f"no_stall.minis.{mini_key}_mini.service"
            
            # 特殊ケース
            if mini_name == "RecoveryanalyzerMini":
                module_path = "no_stall.minis.recovery_analyzer_mini.service"
            elif mini_name == "MetaAutohealOptimizerMini":
                module_path = "no_stall.minis.meta_autoheal_optimizer.service"
            elif mini_name == "NetworkWatchMini":
                module_path = "no_stall.minis.network_watch_mini.service"
            elif mini_name == "PortwatchMini":
                module_path = "no_stall.minis.port_watch_mini.service"
            elif mini_name == "GithubMini":
                module_path = "no_stall.minis.github_mini.service"
            elif mini_name == "RulesmanagerMini":
                module_path = "no_stall.minis.rules_manager_mini"
            
            minis.append((mini_name, module_path, port))
    
    if not minis:
        print("[WARN] No minis found in config, using defaults")
        return DEFAULT_MINIS
    
    print(f"[INFO] Loaded {len(minis)} minis from commander_config.json")
    return minis


def start_mini(mini_name: str, module_path: str, port: int) -> subprocess.Popen:
    """
    Miniを起動（非表示ウィンドウでバックグラウンド起動）
    
    Parameters
    ----------
    mini_name : str
        Mini名
    module_path : str
        モジュールパス（例: "no_stall.minis.clarify_mini.service"）
    port : int
        ポート番号
    
    Returns
    -------
    subprocess.Popen
        起動したプロセス
    """
    # RulesManagerMiniは通常のuvicorn起動で動作する（service.pyがあるため）
    # ただし、module_pathに.serviceが含まれている場合は通常のuvicorn起動を使用
    if "rules_manager_mini.service" in module_path:
        # service.pyがある場合は通常のuvicorn起動
        cmd = [
            sys.executable,
            "-m", "uvicorn",
            f"{module_path}:app",
            "--host", "127.0.0.1",
            "--port", str(port),
            "--log-level", "warning"  # ログを抑制
        ]
    elif "rules_manager" in module_path.lower() and ".service" not in module_path:
        # 旧形式（service.pyがない場合）はMiniBase.run()で起動
        cmd = [
            sys.executable,
            "-m", "no_stall.minis.rules_manager_mini"
        ]
    else:
        # 通常のMiniはuvicorn経由で起動
        cmd = [
            sys.executable,
            "-m", "uvicorn",
            f"{module_path}:app",
            "--host", "127.0.0.1",
            "--port", str(port),
            "--log-level", "warning"  # ログを抑制
        ]
    
    # Windows: 非表示ウィンドウで起動
    creation_flags = 0
    if platform.system() == "Windows":
        creation_flags = subprocess.CREATE_NO_WINDOW
    
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(BASE),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags
        )
        PROCESSES.append((mini_name, proc))
        print(f"  ✓ {mini_name} started (PID: {proc.pid}, port: {port})")
        return proc
    except Exception as e:
        print(f"  ✗ {mini_name} failed: {e}")
        return None


def main():
    """メイン処理"""
    print("=" * 60)
    print("  🎯 NoStall Mini Launcher")
    print("=" * 60)
    print("\n全Miniを起動します...\n")
    
    minis = get_mini_list()
    
    for mini_name, module_path, port in minis:
        start_mini(mini_name, module_path, port)
        time.sleep(0.5)  # 少し待機してから次を起動
    
    print(f"\n✅ {len(PROCESSES)} Mini(s) launched")
    print("\n💡 Miniはバックグラウンドで実行中です")
    print("   BootLoaderがプロセスを監視します\n")
    
    # プロセスを保持（BootLoaderが管理する）
    try:
        while True:
            time.sleep(1)
            # 終了したプロセスをチェック
            for name, proc in PROCESSES[:]:
                if proc.poll() is not None:
                    print(f"[WARN] {name} exited (code: {proc.returncode})")
                    PROCESSES.remove((name, proc))
    except KeyboardInterrupt:
        print("\n[INFO] Shutting down...")
        for name, proc in PROCESSES:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        sys.exit(0)


if __name__ == "__main__":
    main()
