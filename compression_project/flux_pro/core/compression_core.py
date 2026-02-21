# === compression_core.py ===
import argparse
import json
from pathlib import Path
from importlib import import_module
from flux_pro.core.recovery_manager import RecoveryManager
from datetime import datetime


# --------------------------------------------------------------------
# 基本設定
# --------------------------------------------------------------------
def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        data = f.read()
    # YAMLもJSONも両対応
    try:
        import yaml
        return yaml.safe_load(data)
    except Exception:
        return json.loads(data)

def detect_rule_module(mode_name: str):
    """モード名からルールモジュールを動的ロード"""
    try:
        return import_module(f"flux_pro.rules.{mode_name}")
    except ModuleNotFoundError:
        print(f"[警告] モード '{mode_name}' に対応するルールモジュールが見つかりません。standard.pyを使用します。")
        return import_module("flux_pro.rules.standard")

# --------------------------------------------------------------------
# 圧縮本体
# --------------------------------------------------------------------
def compress_text(text: str, rule_module) -> str:
    """モード別ルールに基づく簡易圧縮処理"""
    rules = getattr(rule_module, "RULES", [])
    compressed = text
    for src, dst in rules:
        compressed = compressed.replace(src, dst)
    return compressed.strip()

# --------------------------------------------------------------------
# CLI実行部（NoStall統合）
# --------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Flux Pro Compression CLI (with NoStall integration)")
    parser.add_argument("--config", required=True, help="設定ファイル（.yml または .json）")
    parser.add_argument("--input", required=True, help="入力テキストファイル")
    args = parser.parse_args()

    cfg = load_config(args.config)
    mode_name = cfg.get("mode", "standard")
    print(f"[設定読込] モード: {mode_name}")

    # ルールモジュール
    rule_module = detect_rule_module(mode_name)

    # RecoveryManager 起動（最大3回リトライ）
    recovery = RecoveryManager(retry_limit=3, cooldown_sec=1.0)

    # 入力ファイル読み込み
    text = Path(args.input).read_text(encoding="utf-8")

    # 圧縮処理（NoStall経由で実行）
    def run_compression(payload, rule_module=rule_module):
        return compress_text(payload, rule_module)

    compressed = recovery.retry_send(run_compression, text)

    print("\n--- 圧縮結果 ---\n")
    print(compressed)

    # ログ出力
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    output_log = logs_dir / "run_log.jsonl"
    with open(output_log, "a", encoding="utf-8") as f:
        entry = {"mode": mode_name, "compressed_length": len(compressed), "input_length": len(text), "timestamp": datetime.utcnow().isoformat() + "Z"}
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"[ログ保存] {output_log} に記録しました。")

if __name__ == "__main__":
    main()
