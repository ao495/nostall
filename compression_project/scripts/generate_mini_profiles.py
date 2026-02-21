"""
generate_mini_profiles.py

Mini プロフィールを量産するスクリプト
テンプレートを元に、style, system_prompt, temperature などを変えたバリエーションを生成
突然変異モード：ランダムにパラメータを生成して新しいMiniを作成
"""
import json
import os
import sys
import random
import uuid
from pathlib import Path
from typing import Dict, Any

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

MINIS_BASE = BASE / "no_stall_ai" / "no_stall" / "minis"

# Clarify Mini のバリエーション（depth0）
CLARIFY_VARIANTS_DEPTH0 = [
    {
        "id": "mini_clarify_precise",
        "style": "precise",
        "depth": 0,
        "system_prompt": "常に不足情報をピンポイントで質問し、最小限の質問でタスク可能状態まで持っていくClarifyアシスタント。",
        "temperature": 0.2,
        "base_url": "http://127.0.0.1:8301"
    },
    {
        "id": "mini_clarify_friendly",
        "style": "friendly",
        "depth": 0,
        "system_prompt": "ユーザーが話しやすいように、丁寧かつ柔らかい聞き方をするClarifyアシスタント。",
        "temperature": 0.5,
        "base_url": "http://127.0.0.1:8302"
    },
    {
        "id": "mini_clarify_aggressive",
        "style": "aggressive",
        "depth": 0,
        "system_prompt": "タスク完遂を最優先し、足りない情報をズバズバ質問するClarifyアシスタント。",
        "temperature": 0.4,
        "base_url": "http://127.0.0.1:8303"
    }
]

# Clarify Mini のバリエーション（depth1）
CLARIFY_VARIANTS_DEPTH1 = [
    {
        "id": "mini_clarify_reasoning",
        "style": "reasoning",
        "depth": 1,
        "system_prompt": "論理的な推論を重視し、前提条件や因果関係を明確にする質問を行うClarifyアシスタント。",
        "temperature": 0.3,
        "base_url": "http://127.0.0.1:8311"
    },
    {
        "id": "mini_clarify_contextual",
        "style": "contextual",
        "depth": 1,
        "system_prompt": "文脈を深く理解し、背景情報や関連する要素を考慮した質問を行うClarifyアシスタント。",
        "temperature": 0.4,
        "base_url": "http://127.0.0.1:8312"
    }
]

# Clarify Mini のバリエーション（depth3）
CLARIFY_VARIANTS_DEPTH3 = [
    {
        "id": "mini_clarify_structural",
        "style": "structural",
        "depth": 3,
        "system_prompt": "構造的な分析を行い、全体像・階層・依存関係を明確にする深い質問を行うClarifyアシスタント。",
        "temperature": 0.2,
        "base_url": "http://127.0.0.1:8321"
    }
]

# 後方互換性のため、CLARIFY_VARIANTSも定義
CLARIFY_VARIANTS = CLARIFY_VARIANTS_DEPTH0

# Commit Mini のバリエーション
COMMIT_VARIANTS = [
    {
        "id": "mini_commit_precise",
        "style": "precise",
        "system_prompt": "正確性を最優先し、詳細な処理を行うCommitアシスタント。",
        "temperature": 0.2,
        "base_url": "http://127.0.0.1:8401"
    },
    {
        "id": "mini_commit_creative",
        "style": "creative",
        "system_prompt": "創造性を重視し、柔軟な処理を行うCommitアシスタント。",
        "temperature": 0.7,
        "base_url": "http://127.0.0.1:8402"
    },
    {
        "id": "mini_commit_fast",
        "style": "fast",
        "system_prompt": "速度を最優先し、簡潔な処理を行うCommitアシスタント。",
        "temperature": 0.3,
        "base_url": "http://127.0.0.1:8403"
    }
]

# Reviewer Mini のバリエーション
REVIEWER_VARIANTS = [
    {
        "id": "mini_reviewer_strict",
        "role": "reviewer",
        "style": "strict",
        "system_prompt": "あなたは厳密なレビュアーです。構文・ロジック・一貫性のエラーを指摘し、簡潔な改善提案を返してください。",
        "temperature": 0.2,
        "base_url": "http://127.0.0.1:8501"
    },
    {
        "id": "mini_reviewer_friendly",
        "role": "reviewer",
        "style": "friendly",
        "system_prompt": "あなたは親しみやすいレビュアーです。建設的なフィードバックを丁寧に伝え、改善を促します。",
        "temperature": 0.3,
        "base_url": "http://127.0.0.1:8502"
    }
]

# Optimizer Mini のバリエーション
OPTIMIZER_VARIANTS = [
    {
        "id": "mini_optimizer_brief",
        "role": "optimizer",
        "style": "brief",
        "system_prompt": "あなたは文章整理と圧縮の専門家です。意味を保ったまま、短く分かりやすく再構成してください。",
        "temperature": 0.4,
        "base_url": "http://127.0.0.1:8601"
    },
    {
        "id": "mini_optimizer_clear",
        "role": "optimizer",
        "style": "clear",
        "system_prompt": "あなたは文章を明確にする専門家です。冗長な表現を削り、核心を際立たせてください。",
        "temperature": 0.3,
        "base_url": "http://127.0.0.1:8602"
    }
]


def generate_profiles(variants, template_file, mini_type, role=None):
    """プロフィールを生成"""
    template_path = MINIS_BASE / template_file
    
    if not template_path.exists():
        print(f"[WARNING] Template file not found: {template_path}")
        return
    
    with open(template_path, "r", encoding="utf-8") as f:
        template = json.load(f)
    
    for v in variants:
        profile = template.copy()
        profile["mini_id"] = v["id"]
        profile["mini_type"] = mini_type
        profile["style"] = v["style"]
        profile["system_prompt"] = v["system_prompt"]
        profile["base_url"] = v["base_url"]
        profile["parameters"]["temperature"] = v["temperature"]
        
        # role フィールドを追加（指定されている場合）
        if role:
            profile["role"] = role
        elif "role" in v:
            profile["role"] = v["role"]
        
        # depth フィールドを追加（指定されている場合）
        if "depth" in v:
            profile["depth"] = v["depth"]
            # depthタグを追加
            if "tags" not in profile:
                profile["tags"] = []
            profile["tags"].append(f"depth{v['depth']}")
        
        # モジュールパスを設定
        if mini_type == "clarify":
            profile["module"] = "no_stall_ai.no_stall.mini_services.mini_clarify_001:app"
        elif mini_type == "commit":
            profile["module"] = "no_stall_ai.no_stall.mini_services.mini_commit_001:app"
        elif mini_type == "reviewer":
            profile["module"] = "no_stall_ai.no_stall.mini_services.mini_reviewer_001:app"
        elif mini_type == "optimizer":
            profile["module"] = "no_stall_ai.no_stall.mini_services.mini_optimizer_001:app"
        
        # タグを追加
        if "tags" not in profile:
            profile["tags"] = []
        profile["tags"].append(v["style"])
        
        # 出力ディレクトリ
        out_dir = MINIS_BASE / v["id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "profile.json"
        
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(profile, f, indent=2, ensure_ascii=False)
        
        print(f"[Generate] {out_path}")


def generate_mutation(
    mini_type: str,
    template_file: str,
    base_port_start: int = 8500
) -> str:
    """
    突然変異モード：ランダムにパラメータを生成して新しいMiniを作成
    
    Parameters
    ----------
    mini_type : str
        "clarify" または "commit"
    template_file : str
        テンプレートファイル名
    base_port_start : int
        ベースポート番号の開始値
    
    Returns
    -------
    str
        生成されたMiniのID
    """
    template_path = MINIS_BASE / template_file
    
    if not template_path.exists():
        raise FileNotFoundError(f"Template file not found: {template_path}")
    
    with open(template_path, "r", encoding="utf-8") as f:
        template = json.load(f)
    
    # ランダムなパラメータを生成
    styles = ["precise", "friendly", "aggressive", "creative", "fast", "balanced", "experimental"]
    style = random.choice(styles)
    
    # ランダムなtemperature（0.1〜0.9）
    temperature = round(random.uniform(0.1, 0.9), 2)
    
    # ランダムなsystem_promptのバリエーション
    prompt_templates = {
        "clarify": [
            "不足情報を効率的に質問するClarifyアシスタント。",
            "ユーザーとの対話を重視し、丁寧に質問するClarifyアシスタント。",
            "タスク完遂を最優先し、必要な情報を素早く収集するClarifyアシスタント。",
            "創造的な質問でユーザーの意図を深く理解するClarifyアシスタント。",
            "最小限の質問で最大の情報を得るClarifyアシスタント。",
        ],
        "commit": [
            "正確性を最優先し、詳細な処理を行うCommitアシスタント。",
            "創造性を重視し、柔軟な処理を行うCommitアシスタント。",
            "速度を最優先し、簡潔な処理を行うCommitアシスタント。",
            "バランスの取れた処理を行うCommitアシスタント。",
            "実験的なアプローチで新しい解決策を提案するCommitアシスタント。",
        ],
        "reviewer": [
            "あなたは厳密なレビュアーです。構文・ロジック・一貫性のエラーを指摘し、簡潔な改善提案を返してください。",
            "あなたは親しみやすいレビュアーです。建設的なフィードバックを丁寧に伝え、改善を促します。",
            "あなたは効率的なレビュアーです。重要な問題点を優先的に指摘し、実用的な改善案を提示します。",
        ],
        "optimizer": [
            "あなたは文章整理と圧縮の専門家です。意味を保ったまま、短く分かりやすく再構成してください。",
            "あなたは文章を明確にする専門家です。冗長な表現を削り、核心を際立たせてください。",
            "あなたは文章構造化の専門家です。論理的な流れを保ちながら、読みやすく整理してください。",
        ]
    }
    system_prompt = random.choice(prompt_templates.get(mini_type, prompt_templates["clarify"]))
    
    # ユニークなIDを生成
    unique_suffix = str(uuid.uuid4())[:8]
    mini_id = f"mini_{mini_type}_{style}_{unique_suffix}"
    
    # ポート番号をランダムに割り当て（8500-8999の範囲）
    port = random.randint(base_port_start, base_port_start + 499)
    base_url = f"http://127.0.0.1:{port}"
    
    # プロファイルを生成
    profile = template.copy()
    profile["mini_id"] = mini_id
    profile["mini_type"] = mini_type
    profile["style"] = style
    profile["system_prompt"] = system_prompt
    profile["base_url"] = base_url
    profile["parameters"]["temperature"] = temperature
    
    # role フィールドを設定
    if mini_type in ["reviewer", "optimizer"]:
        profile["role"] = mini_type
    elif mini_type == "clarify":
        profile["role"] = "clarify"
    
    # depth フィールドを設定（clarifyの場合）
    if mini_type == "clarify":
        # depthをランダムに選択（0, 1, 3）
        depth = random.choice([0, 1, 3])
        profile["depth"] = depth
        # depthタグを追加
        if "tags" not in profile:
            profile["tags"] = []
        profile["tags"].append(f"depth{depth}")
    
    # モジュールパスを設定
    if mini_type == "clarify":
        profile["module"] = "no_stall_ai.no_stall.mini_services.mini_clarify_001:app"
    elif mini_type == "commit":
        profile["module"] = "no_stall_ai.no_stall.mini_services.mini_commit_001:app"
    elif mini_type == "reviewer":
        profile["module"] = "no_stall_ai.no_stall.mini_services.mini_reviewer_001:app"
    elif mini_type == "optimizer":
        profile["module"] = "no_stall_ai.no_stall.mini_services.mini_optimizer_001:app"
    
    # タグを追加
    if "tags" not in profile:
        profile["tags"] = []
    profile["tags"].extend([mini_type, "generic", style, "mutation"])
    
    # 出力ディレクトリ
    out_dir = MINIS_BASE / mini_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "profile.json"
    
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
    
    print(f"[Mutation] Generated: {mini_id} (style={style}, temp={temperature}, port={port})")
    return mini_id


def main():
    """メイン処理"""
    import argparse
    
    parser = argparse.ArgumentParser(description="NoStall Mini Profile Generator")
    parser.add_argument(
        "--mutation",
        type=str,
        choices=["clarify", "commit"],
        help="突然変異モード：指定したタイプのMiniを1体ランダム生成"
    )
    parser.add_argument(
        "--count",
        type=int,
        default=1,
        help="突然変異モードで生成するMiniの数（デフォルト: 1）"
    )
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("Generating Mini Profiles")
    print("=" * 60)
    
    if args.mutation:
        # 突然変異モード
        print(f"\n[Mutation Mode] Generating {args.count} {args.mutation} Mini(s)...")
        generated_ids = []
        for i in range(args.count):
            mini_id = generate_mutation(args.mutation, f"template_{args.mutation}_profile.json")
            generated_ids.append(mini_id)
        
        print("\n" + "=" * 60)
        print("Mutation completed!")
        print("=" * 60)
        print(f"\nGenerated {args.count} Mini profile(s):")
        for mini_id in generated_ids:
            print(f"  - {mini_id}")
    else:
        # 通常モード
        # Clarify Mini プロフィールを生成（depth別）
        print("\n[Clarify Depth0] Generating Clarify Mini profiles (depth 0)...")
        generate_profiles(CLARIFY_VARIANTS_DEPTH0, "template_clarify_profile.json", "clarify", role="clarify")
        
        print("\n[Clarify Depth1] Generating Clarify Mini profiles (depth 1)...")
        generate_profiles(CLARIFY_VARIANTS_DEPTH1, "template_clarify_profile.json", "clarify", role="clarify")
        
        print("\n[Clarify Depth3] Generating Clarify Mini profiles (depth 3)...")
        generate_profiles(CLARIFY_VARIANTS_DEPTH3, "template_clarify_profile.json", "clarify", role="clarify")
        
        # Commit Mini プロフィールを生成
        print("\n[Commit] Generating Commit Mini profiles...")
        generate_profiles(COMMIT_VARIANTS, "template_commit_profile.json", "commit")
        
        # Reviewer Mini プロフィールを生成
        print("\n[Reviewer] Generating Reviewer Mini profiles...")
        generate_profiles(REVIEWER_VARIANTS, "template_reviewer_profile.json", "reviewer", role="reviewer")
        
        # Optimizer Mini プロフィールを生成
        print("\n[Optimizer] Generating Optimizer Mini profiles...")
        generate_profiles(OPTIMIZER_VARIANTS, "template_optimizer_profile.json", "optimizer", role="optimizer")
        
        print("\n" + "=" * 60)
        print("Profile generation completed!")
        print("=" * 60)
        print(f"\nGenerated profiles:")
        print(f"  Clarify Depth0: {len(CLARIFY_VARIANTS_DEPTH0)} variants")
        print(f"  Clarify Depth1: {len(CLARIFY_VARIANTS_DEPTH1)} variants")
        print(f"  Clarify Depth3: {len(CLARIFY_VARIANTS_DEPTH3)} variants")
        print(f"  Commit: {len(COMMIT_VARIANTS)} variants")
        print(f"  Reviewer: {len(REVIEWER_VARIANTS)} variants")
        print(f"  Optimizer: {len(OPTIMIZER_VARIANTS)} variants")
        total = len(CLARIFY_VARIANTS_DEPTH0) + len(CLARIFY_VARIANTS_DEPTH1) + len(CLARIFY_VARIANTS_DEPTH3) + len(COMMIT_VARIANTS) + len(REVIEWER_VARIANTS) + len(OPTIMIZER_VARIANTS)
        print(f"\nTotal: {total} Mini profiles")


if __name__ == "__main__":
    main()

