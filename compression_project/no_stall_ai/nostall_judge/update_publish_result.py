#!/usr/bin/env python3
"""
update_publish_result.py - 販売結果をsellability_score.jsonに追記

使い方:
    # 初期化（公開時）
    python update_publish_result.py --init --platform gumroad --price 300
    
    # 結果更新（7日後など）
    python update_publish_result.py --days 7 --views 42 --sales 0 --notes "README導線は控えめ" --notes "価格は低いが用途が限定的かもしれない"
"""
import json
import argparse
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Optional


def load_sellability_score(score_file: Path) -> dict:
    """sellability_score.jsonを読み込む"""
    if not score_file.exists():
        return {}
    
    try:
        with open(score_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def save_sellability_score(score_file: Path, data: dict):
    """sellability_score.jsonを保存"""
    score_file.parent.mkdir(parents=True, exist_ok=True)
    with open(score_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def init_publish_result(score_file: Path, platform: str, price_yen: int):
    """公開結果を初期化"""
    data = load_sellability_score(score_file)
    
    data["publish_result"] = {
        "status": "pending",
        "platform": platform,
        "price_yen": price_yen,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "days_observed": 0,
        "views": 0,
        "sales": 0,
        "notes": []
    }
    
    save_sellability_score(score_file, data)
    print(f"[OK] Publish result initialized: {score_file}")
    print(f"     Platform: {platform}, Price: ¥{price_yen}")


def update_publish_result(
    score_file: Path,
    days: Optional[int] = None,
    views: Optional[int] = None,
    sales: Optional[int] = None,
    notes: Optional[List[str]] = None,
    status: Optional[str] = None
):
    """公開結果を更新"""
    data = load_sellability_score(score_file)
    
    if "publish_result" not in data:
        print("[ERROR] Publish result not initialized. Use --init first.", file=sys.stderr)
        return False
    
    publish_result = data["publish_result"]
    
    if days is not None:
        publish_result["days_observed"] = days
    
    if views is not None:
        publish_result["views"] = views
    
    if sales is not None:
        publish_result["sales"] = sales
    
    if notes:
        if "notes" not in publish_result:
            publish_result["notes"] = []
        publish_result["notes"].extend(notes)
    
    if status:
        publish_result["status"] = status
    elif days and days >= 7:
        # 7日経過で自動的にnot_sold判定（明示的にstatusが指定されていない場合）
        if sales == 0 or sales is None:
            publish_result["status"] = "not_sold"
        else:
            publish_result["status"] = "sold"
    
    publish_result["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    save_sellability_score(score_file, data)
    print(f"[OK] Publish result updated: {score_file}")
    print(f"     Status: {publish_result['status']}, Days: {publish_result['days_observed']}, Sales: {publish_result['sales']}")
    return True


def main():
    parser = argparse.ArgumentParser(description="販売結果をsellability_score.jsonに追記")
    parser.add_argument("--score-file", type=str, default="generated_pages/sellability_score.json", help="sellability_score.jsonのパス")
    parser.add_argument("--init", action="store_true", help="初期化（公開時）")
    parser.add_argument("--platform", type=str, default="gumroad", help="プラットフォーム名")
    parser.add_argument("--price", type=int, default=300, help="価格（円）")
    parser.add_argument("--days", type=int, help="観測日数")
    parser.add_argument("--views", type=int, help="閲覧数")
    parser.add_argument("--sales", type=int, help="販売数")
    parser.add_argument("--notes", action="append", help="メモ（複数指定可）")
    parser.add_argument("--status", type=str, choices=["pending", "sold", "not_sold"], help="ステータス")
    
    args = parser.parse_args()
    
    score_file = Path(args.score_file)
    
    if args.init:
        init_publish_result(score_file, args.platform, args.price)
    else:
        update_publish_result(
            score_file,
            days=args.days,
            views=args.views,
            sales=args.sales,
            notes=args.notes,
            status=args.status
        )


if __name__ == "__main__":
    main()

