"""
run_github_optimize.py
GitHub リポジトリ最適化スクリプト（第三形態対応）

既存リポジトリのREADME、構造を分析・最適化する
"""
from __future__ import annotations

import argparse
import json
import sys
import requests
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

COMMANDER_URL = "http://127.0.0.1:8200"
SUGGESTIONS_DIR = BASE / "suggestions"
SUGGESTIONS_DIR.mkdir(exist_ok=True)


def run_github_optimize(
    repo: str,
    mode: str = "dry",
    target: str = "readme",
    output_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    GitHub リポジトリ最適化を実行
    
    Parameters
    ----------
    repo : str
        リポジトリ名（owner/repo 形式）
    mode : str
        モード（"dry": 提案のみ, "apply": 実際に適用）
    target : str
        最適化対象（"readme", "structure", "all"）
    output_dir : Optional[Path]
        出力ディレクトリ（デフォルト: suggestions/）
    
    Returns
    -------
    Dict[str, Any]
        実行結果
    """
    output_dir = output_dir or SUGGESTIONS_DIR
    
    print("=" * 60)
    print("GitHub リポジトリ最適化（第三形態対応）")
    print("=" * 60)
    print(f"リポジトリ: {repo}")
    print(f"モード: {mode} ({'提案のみ' if mode == 'dry' else '実際に適用'})")
    print(f"対象: {target}")
    print(f"出力先: {output_dir}")
    print("=" * 60)
    print()
    
    # ZeroToken Loop リクエストを構築
    request = {
        "op": "analyze",
        "intent": "github_optimize_repo_structure",
        "args": {
            "repo_full": repo,
            "optimize_readme": target in ("readme", "all"),
            "optimize_structure": target in ("structure", "all"),
            "add_missing_files": target in ("structure", "all"),
            "improve_documentation": target in ("readme", "all"),
            "dry_run": mode == "dry",
            "output_dir": str(output_dir),
        },
        "mode": "zero_token",
    }
    
    print("[1/4] ZeroToken Loop を実行中...")
    try:
        response = requests.post(
            f"{COMMANDER_URL}/zero_token/loop",
            json=request,
            params={"max_iterations": 15},
            timeout=300,
        )
        response.raise_for_status()
        result = response.json()
        
        # デバッグ情報を出力（最初の実行時のみ）
        if result.get("status") == "ok":
            history = result.get("history", [])
            print(f"[DEBUG] History length: {len(history)}")
            if history:
                print(f"[DEBUG] First step: {json.dumps(history[0] if len(history) > 0 else {}, indent=2, ensure_ascii=False)[:200]}")
        
        if result.get("status") != "ok":
            error_msg = result.get("message") or result.get("detail") or "Unknown error"
            print(f"[ERROR] エラー: {error_msg}")
            return {"status": "error", "message": error_msg}
        
        loop_id = result.get("loop_id")
        print(f"[OK] Loop 実行完了 (loop_id: {loop_id})")
        print()
        
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] Commander への接続エラー: {e}")
        return {"status": "error", "message": str(e)}
    
    # 結果を解析
    print("[2/4] 結果を解析中...")
    history = result.get("history", [])
    
    # 改善案を抽出
    improvements = {
        "readme": None,
        "structure": None,
        "missing_files": [],
        "patches": [],
    }
    
    for step in history:
        step_data = step.get("data")
        if step_data is None:
            continue
        if not isinstance(step_data, dict):
            continue
        if "readme_improvement" in step_data:
            improvements["readme"] = step_data["readme_improvement"]
        if "structure_diagnosis" in step_data:
            improvements["structure"] = step_data["structure_diagnosis"]
        if "missing_files" in step_data:
            missing = step_data["missing_files"]
            if isinstance(missing, list):
                improvements["missing_files"].extend(missing)
        if "patch" in step_data:
            improvements["patches"].append(step_data["patch"])
    
    # レポートを生成
    print("[3/4] レポートを生成中...")
    report = generate_report(repo, improvements, mode, output_dir)
    
    # レポートを保存
    print("[4/4] レポートを保存中...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = output_dir / f"optimization_report_{timestamp}.md"
    report_file.write_text(report, encoding="utf-8")
    
    print()
    print("=" * 60)
    print("[OK] 最適化完了")
    print("=" * 60)
    print(f"レポート: {report_file}")
    print()
    
    if mode == "dry":
        print("[INFO] DRY RUN モード: 提案のみ生成されました")
        print("   実際に適用する場合は --mode apply を指定してください")
        print()
    
    return {
        "status": "ok",
        "loop_id": loop_id,
        "report_file": str(report_file),
        "improvements": improvements,
    }


def generate_report(
    repo: str,
    improvements: Dict[str, Any],
    mode: str,
    output_dir: Path,
) -> str:
    """
    最適化レポートを生成
    
    Parameters
    ----------
    repo : str
        リポジトリ名
    improvements : Dict[str, Any]
        改善案データ
    mode : str
        モード
    output_dir : Path
        出力ディレクトリ
    
    Returns
    -------
    str
        Markdown形式のレポート
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    report = f"""# GitHub リポジトリ最適化レポート

**生成日時**: {timestamp}  
**リポジトリ**: {repo}  
**モード**: {mode} ({'提案のみ' if mode == 'dry' else '実際に適用'})

---

## 📊 サマリー

このレポートは、NoStall OS 第三形態（GFlowNet + ZeroToken v2 + Pattern Registry）を使用して、
リポジトリの最適化案を生成しました。

"""
    
    # README改善案
    if improvements.get("readme"):
        report += """## 📝 README改善案

"""
        readme_improvement = improvements["readme"]
        if isinstance(readme_improvement, dict):
            report += f"""### 現在の状態

{readme_improvement.get('current_analysis', '分析中...')}

### 改善提案

{readme_improvement.get('suggestions', '提案を生成中...')}

### 改善後のREADME案

```markdown
{readme_improvement.get('improved_readme', '生成中...')}
```

"""
        else:
            report += f"{readme_improvement}\n\n"
    
    # ディレクトリ構造診断
    if improvements.get("structure"):
        report += """## 📁 ディレクトリ構造診断

"""
        structure_diagnosis = improvements["structure"]
        if isinstance(structure_diagnosis, dict):
            report += f"""### 現在の構造

{structure_diagnosis.get('current_structure', '分析中...')}

### 問題点

{structure_diagnosis.get('issues', '問題を検出中...')}

### 改善提案

{structure_diagnosis.get('suggestions', '提案を生成中...')}

"""
        else:
            report += f"{structure_diagnosis}\n\n"
    
    # 不足ファイル
    if improvements.get("missing_files"):
        report += """## 📄 不足ファイル

以下のファイルが不足している可能性があります：

"""
        for file_info in improvements["missing_files"]:
            if isinstance(file_info, dict):
                report += f"- **{file_info.get('path', 'unknown')}**: {file_info.get('description', '')}\n"
            else:
                report += f"- {file_info}\n"
        report += "\n"
    
    # パッチ案
    if improvements.get("patches"):
        report += """## 🔧 改善パッチ案

"""
        patches_dir = output_dir / "patches"
        patches_dir.mkdir(exist_ok=True)
        
        for i, patch in enumerate(improvements["patches"]):
            patch_file = patches_dir / f"patch_{i+1}.patch"
            if isinstance(patch, dict):
                patch_content = patch.get("content", "")
                patch_file.write_text(patch_content, encoding="utf-8")
                report += f"""### パッチ {i+1}: {patch.get('description', '改善パッチ')}

**ファイル**: `{patches_dir.name}/{patch_file.name}`

```diff
{patch_content}
```

"""
            else:
                patch_file.write_text(str(patch), encoding="utf-8")
                report += f"""### パッチ {i+1}

**ファイル**: `{patches_dir.name}/{patch_file.name}`

```diff
{patch}
```

"""
    
    # 次のステップ
    report += """## 🚀 次のステップ

"""
    if mode == "dry":
        report += """1. このレポートを確認
2. 改善案をレビュー
3. 適用する場合は `--mode apply` で再実行

"""
    else:
        report += """1. 変更内容を確認
2. 必要に応じて手動で調整
3. コミット・プッシュ

"""
    
    report += f"""
---

*このレポートは NoStall OS 第三形態によって自動生成されました。*
"""
    
    return report


def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(
        description="GitHub リポジトリ最適化（第三形態対応）"
    )
    parser.add_argument(
        "--repo",
        type=str,
        required=True,
        help="リポジトリ名（owner/repo 形式）",
    )
    parser.add_argument(
        "--mode",
        type=str,
        default="dry",
        choices=["dry", "apply"],
        help="モード（dry: 提案のみ, apply: 実際に適用）",
    )
    parser.add_argument(
        "--target",
        type=str,
        default="readme",
        choices=["readme", "structure", "all"],
        help="最適化対象",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=None,
        help="出力ディレクトリ（デフォルト: suggestions/）",
    )
    
    args = parser.parse_args()
    
    output_dir = Path(args.output_dir) if args.output_dir else None
    
    result = run_github_optimize(
        repo=args.repo,
        mode=args.mode,
        target=args.target,
        output_dir=output_dir,
    )
    
    if result.get("status") != "ok":
        sys.exit(1)


if __name__ == "__main__":
    main()

