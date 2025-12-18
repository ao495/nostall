#!/usr/bin/env python3
"""
product_page_generator.py - NoStall 商品ページ生成テンプレ

使い方:
    # JSONから生成（推奨）
    python product_page_generator.py --input product_info.json
    
    # 対話式入力
    python product_page_generator.py
    
    # プレビュー（ファイル出力なし）
    python product_page_generator.py --input product_info.json --dry-run
    
入力:
    - product_info.json（JSON駆動が主）
    - または対話式入力（補助）
    
出力:
    - READMEスニペット
    - Gumroad説明文
    - docs用Markdown
"""
import json
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional


# テンプレート定義
README_TEMPLATE = """# {cli_name}

**{value_proposition}**

> **{cli_name} は、決定を奪わない**

{problem_context}

## 使い方（3行）

```bash
{usage_step1}

{usage_step2}

{usage_step3}
```

## 判断パターン（助言）

{cli_name}は以下の判断を返します。これらは**助言**であり、最終決定はユーザーが行います。

{decisions_list}

## 特徴

{features_list}

## 価格

{price}

## FAQ

{faq_list}

## ライセンス

{license_info}
"""

GUMROAD_TEMPLATE = """{value_proposition}

{problem_context}

## 使い方（3行）

```bash
{usage_step1}

{usage_step2}

{usage_step3}
```

## 判断パターン

{decisions_simple_list}

すべての判断は「助言」であり、最終決定権は常にユーザーにあります。

## 特徴

{features_list}

## 購入後にできること

{purchase_benefits}

## 価格

{price}

## 対象ユーザー

{target_users}

## FAQ

{faq_list}

## 返金ポリシー

初月は返金対応いたします（問い合わせください）。

---

**This tool is designed to fail safely. If something is wrong, it stops instead of charging or continuing.**
"""

DOCS_TEMPLATE = """# {cli_name} - {short_description}

## 概要

{problem_context}

## 解決する問題

{problem_description}

## やらないこと

{what_it_does_not_do}

## 設計思想

{design_philosophy}

## 技術仕様

{technical_specs}

## 関連リンク

- [GitHub Repository]({github_url})
- [Gumroad]({gumroad_url})
"""


def generate_readme_snippet(product_info: Dict) -> str:
    """READMEスニペット生成"""
    decisions_list = "\n".join([
        f"- **{d['name']}**: {d['description']} → **あなたが判断**: {d['user_action']}"
        for d in product_info.get("decisions", [])
    ])
    
    features_list = "\n".join([
        f"- ✅ **{f['title']}**: {f['description']}"
        for f in product_info.get("features", [])
    ])
    
    faq_list = "\n".join([
        f"**Q: {q['question']}**\nA: {q['answer']}\n"
        for q in product_info.get("faq", [])
    ])
    
    return README_TEMPLATE.format(
        cli_name=product_info["cli_name"],
        value_proposition=product_info["value_proposition"],
        problem_context=product_info["problem_context"],
        usage_step1=product_info["usage"][0],
        usage_step2=product_info["usage"][1],
        usage_step3=product_info["usage"][2],
        decisions_list=decisions_list,
        features_list=features_list,
        price=product_info.get("price", "要相談"),
        faq_list=faq_list,
        license_info=product_info.get("license_info", "要確認")
    )


def generate_gumroad_description(product_info: Dict) -> str:
    """Gumroad説明文生成"""
    decisions_simple_list = "\n".join([
        f"- **{d['name']}**: {d['description']}"
        for d in product_info.get("decisions", [])
    ])
    
    features_list = "\n".join([
        f"- ✅ **{f['title']}**: {f['description']}"
        for f in product_info.get("features", [])
    ])
    
    # 購入後ベネフィット
    purchase_benefits = product_info.get("purchase_benefits", [
        "すぐにCLIに組み込める",
        "再配布OK（条件付き）",
        "自分の商品として販売可能"
    ])
    purchase_benefits_text = "\n".join([
        f"- {benefit}"
        for benefit in purchase_benefits if isinstance(benefit, str)
    ]) or "\n".join([
        f"- {b['item']}" if isinstance(b, dict) else f"- {b}"
        for b in purchase_benefits
    ])
    
    target_users = "\n".join([
        f"- {user}"
        for user in product_info.get("target_users", [])
    ])
    
    faq_list = "\n".join([
        f"**Q: {q['question']}**\nA: {q['answer']}\n"
        for q in product_info.get("faq", [])
    ])
    
    return GUMROAD_TEMPLATE.format(
        value_proposition=product_info["value_proposition"],
        problem_context=product_info["problem_context"],
        usage_step1=product_info["usage"][0],
        usage_step2=product_info["usage"][1],
        usage_step3=product_info["usage"][2],
        decisions_simple_list=decisions_simple_list,
        features_list=features_list,
        purchase_benefits=purchase_benefits_text,
        price=product_info.get("price", "要相談"),
        target_users=target_users,
        faq_list=faq_list
    )


def calculate_sellability_score(product_info: Dict) -> Dict:
    """
    売れる可能性を数値化（超ミニ判定）
    
    Returns:
        {
            "score": 0-4,
            "max_score": 4,
            "checks": {
                "pain_clear": bool,
                "target_specific": bool,
                "price_low": bool,
                "one_liner_short": bool
            },
            "recommendation": str
        }
    """
    checks = {}
    score = 0
    
    # 1. 痛みが明確か（problem_contextがある）
    checks["pain_clear"] = bool(product_info.get("problem_context") or product_info.get("problem"))
    if checks["pain_clear"]:
        score += 1
    
    # 2. ターゲットが具体的か（target_usersがある）
    checks["target_specific"] = bool(product_info.get("target_users") and len(product_info.get("target_users", [])) > 0)
    if checks["target_specific"]:
        score += 1
    
    # 3. 低価格か（¥1000以下 or 月額500円以下）
    price_str = str(product_info.get("price", "")).lower()
    checks["price_low"] = (
        "¥" in price_str and any(int(x) <= 1000 for x in price_str.replace("¥", "").split() if x.isdigit()) or
        "円" in price_str and any(int(x) <= 1000 for x in price_str.replace("円", "").split() if x.isdigit()) or
        "300" in price_str or "500" in price_str or "free" in price_str
    )
    if checks["price_low"]:
        score += 1
    
    # 4. 一文説明が短いか（80文字以内）
    one_liner = product_info.get("one_liner") or product_info.get("value_proposition", "")
    checks["one_liner_short"] = len(one_liner) <= 80
    if checks["one_liner_short"]:
        score += 1
    
    # 推奨判定
    if score >= 4:
        recommendation = "即出品OK"
    elif score >= 3:
        recommendation = "出品可能（要微調整）"
    elif score >= 2:
        recommendation = "要改善"
    else:
        recommendation = "大幅改善が必要"
    
    return {
        "score": score,
        "max_score": 4,
        "checks": checks,
        "recommendation": recommendation
    }


def generate_docs_markdown(product_info: Dict) -> str:
    """docs用Markdown生成"""
    return DOCS_TEMPLATE.format(
        cli_name=product_info["cli_name"],
        short_description=product_info.get("short_description", ""),
        problem_context=product_info["problem_context"],
        problem_description=product_info.get("problem_description", product_info["problem_context"]),
        what_it_does_not_do="\n".join([
            f"- {item}"
            for item in product_info.get("what_it_does_not_do", [])
        ]),
        design_philosophy=product_info.get("design_philosophy", "決定を奪わない、助言のみ"),
        technical_specs=product_info.get("technical_specs", "要記入"),
        github_url=product_info.get("github_url", "#"),
        gumroad_url=product_info.get("gumroad_url", "#")
    )


def load_product_info(json_path: Optional[Path]) -> Optional[Dict]:
    """JSONファイルから商品情報を読み込む"""
    if json_path is None or not json_path.exists():
        return None
    
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"[ERROR] JSONファイル読み込みエラー: {e}", file=sys.stderr)
        return None


def generate_all(product_info: Dict, output_dir: Optional[Path] = None, dry_run: bool = False):
    """全テンプレート生成"""
    # sellabilityスコア計算
    sellability = calculate_sellability_score(product_info)
    
    # 生成内容を取得
    readme_content = generate_readme_snippet(product_info)
    gumroad_content = generate_gumroad_description(product_info)
    docs_content = generate_docs_markdown(product_info)
    
    if dry_run:
        # プレビューモード：標準出力に表示
        print("=" * 70)
        print("SELLABILITY SCORE")
        print("=" * 70)
        print(f"Score: {sellability['score']}/{sellability['max_score']}")
        print(f"Recommendation: {sellability['recommendation']}")
        print("\nChecks:")
        for check, passed in sellability['checks'].items():
            status = "[OK]" if passed else "[NG]"
            print(f"  {status} {check}: {passed}")
        print("\n" + "=" * 70)
        print("README SNIPPET")
        print("=" * 70)
        print(readme_content)
        print("\n" + "=" * 70)
        print("GUMROAD DESCRIPTION")
        print("=" * 70)
        print(gumroad_content)
        print("\n" + "=" * 70)
        print("DOCS MARKDOWN")
        print("=" * 70)
        print(docs_content)
        return
    
    # 通常モード：ファイル出力
    if output_dir is None:
        output_dir = Path("generated_pages")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # sellabilityスコアをJSONで保存
    sellability_path = output_dir / "sellability_score.json"
    sellability_path.write_text(json.dumps(sellability, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SCORE] Sellability Score: {sellability['score']}/{sellability['max_score']} - {sellability['recommendation']}")
    print(f"   詳細: {sellability_path}")
    
    # READMEスニペット
    readme_path = output_dir / "README_SNIPPET.md"
    readme_path.write_text(readme_content, encoding="utf-8")
    print(f"[OK] READMEスニペット生成: {readme_path}")
    
    # Gumroad説明文
    gumroad_path = output_dir / "GUMROAD_DESCRIPTION.md"
    gumroad_path.write_text(gumroad_content, encoding="utf-8")
    print(f"[OK] Gumroad説明文生成: {gumroad_path}")
    
    # docs用Markdown
    cli_name_safe = product_info.get("cli_name", "unknown").lower().replace(" ", "_")
    docs_path = output_dir / f"docs_{cli_name_safe}.md"
    docs_path.write_text(docs_content, encoding="utf-8")
    print(f"[OK] docs用Markdown生成: {docs_path}")


def main():
    """メイン（JSON駆動 or 対話式入力）"""
    parser = argparse.ArgumentParser(description="NoStall 商品ページ生成テンプレ")
    parser.add_argument("--input", "-i", type=str, help="入力JSONファイルパス")
    parser.add_argument("--dry-run", action="store_true", help="プレビューモード（ファイル出力なし）")
    parser.add_argument("--output", "-o", type=str, help="出力ディレクトリ（デフォルト: generated_pages）")
    args = parser.parse_args()
    
    # JSONファイルから読み込み（優先）
    product_info = None
    if args.input:
        json_path = Path(args.input)
        product_info = load_product_info(json_path)
        if product_info:
            print(f"[OK] JSONファイルから読み込み: {json_path}")
    
    # JSONがなければ対話式入力
    if not product_info:
        print("=" * 50)
        print("NoStall 商品ページ生成テンプレ（対話式）")
        print("=" * 50)
        print()
        product_info = {}
        
        # 基本情報入力
        product_info["cli_name"] = input("CLI名: ").strip()
        product_info["value_proposition"] = input("価値提案（1行）: ").strip()
        product_info["problem_context"] = input("問題の背景（2-3行）: ").strip()
        
        # 使い方（3行）
        print("\n使い方（3行）:")
        product_info["usage"] = [
            input("  1行目: ").strip(),
            input("  2行目: ").strip(),
            input("  3行目: ").strip()
        ]
        
        # 判断パターン（デフォルト値を使用）
        if input("\n判断パターンを入力しますか？ (y/n): ").strip().lower() == "y":
            decisions = []
            while True:
                name = input("  判断名（空で終了）: ").strip()
                if not name:
                    break
                desc = input("  説明: ").strip()
                action = input("  ユーザーアクション: ").strip()
                decisions.append({"name": name, "description": desc, "user_action": action})
            product_info["decisions"] = decisions
        else:
            # デフォルト（NoStall Judge用）
            product_info["decisions"] = [
                {"name": "observe", "description": "安定している。様子見でOK", "user_action": "何もしない、または手動で再実行"},
                {"name": "retry", "description": "再実行の価値あり", "user_action": "再実行する、または様子を見る"},
                {"name": "switch_tool", "description": "別ツールへの切替を検討", "user_action": "別ツールに切替、または設定を見直す"},
                {"name": "stop", "description": "人間判断が必要", "user_action": "詳細を調査、またはサポートに相談"}
            ]
        
        # やらないこと
        if input("\n「やらないこと」を入力しますか？ (y/n): ").strip().lower() == "y":
            not_do = []
            while True:
                item = input("  項目（空で終了）: ").strip()
                if not item:
                    break
                not_do.append(item)
            product_info["what_it_does_not_do"] = not_do
        else:
            product_info["what_it_does_not_do"] = [
                "実行",
                "修復",
                "生成",
                "会話",
                "暴走"
            ]
        
        # 特徴（デフォルト値）
        product_info["features"] = [
            {"title": "既存のワークフローを変更しない", "description": "追加するだけ"},
            {"title": "完全オフライン対応", "description": "初回のみオンラインでライセンス取得"},
            {"title": "決定を奪わない", "description": "助言のみ"},
            {"title": "標準ライブラリのみ", "description": "依存なし"}
        ]
        
        product_info["price"] = input("\n価格: ").strip() or "月額 300-500円（個人向け）"
        
        # FAQ（デフォルト値）
        product_info["faq"] = [
            {"question": "オフラインで使えますか？", "answer": "はい、完全オフラインで動作します。"},
            {"question": "既存のCI/CDを変更する必要がありますか？", "answer": "いいえ。追加するだけでOKです。"},
            {"question": "判断を無視できますか？", "answer": "はい。すべての判断はユーザーが最終決定します。"}
        ]
    
    # 必須フィールドのチェック
    required_fields = ["cli_name", "value_proposition", "problem_context", "usage"]
    missing_fields = [f for f in required_fields if f not in product_info or not product_info[f]]
    if missing_fields:
        print(f"[ERROR] 必須フィールドが不足しています: {missing_fields}", file=sys.stderr)
        sys.exit(1)
    
    # 出力ディレクトリ決定
    output_dir = Path(args.output) if args.output else None
    
    # 生成実行
    generate_all(product_info, output_dir, dry_run=args.dry_run)
    
    if not args.dry_run:
        print("\n" + "=" * 50)
        print("生成完了！")
        if output_dir:
            print(f"出力先: {output_dir}")
        else:
            print("出力先: generated_pages/")
        print("=" * 50)


if __name__ == "__main__":
    main()

