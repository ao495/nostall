"""
stripe_auto_loader.py

Stripeの料金プランを自動取得し、.env と plans.json を同期するスクリプト
"""
# -*- coding: utf-8 -*-
import sys
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

import os
import json
import stripe
import datetime
from dotenv import dotenv_values, set_key
from pathlib import Path


# =============================
# 🧩 設定
# =============================

CONFIG_DIR = "config"
PLANS = ["FREE", "PRO", "ENTERPRISE"]


# =============================
# 🚀 メイン処理
# =============================

def load_and_sync_plans(mode="test"):
    """
    Stripeから最新プランを取得して .env / plans.json に反映

    Args:
        mode: "test" or "prod"
    """
    env_path = os.path.join(CONFIG_DIR, f".env.{mode}")
    json_path = os.path.join(CONFIG_DIR, f"plans_{mode}.json")

    if not os.path.exists(env_path):
        print(f"[Stripe Loader] ❌ {env_path} が見つかりません。")
        return

    # ===== .env 読み込み =====
    env = dotenv_values(env_path)
    stripe.api_key = env.get("STRIPE_SECRET_KEY")

    if not stripe.api_key:
        print(f"[Stripe Loader] ⚠️ STRIPE_SECRET_KEY が設定されていません。")
        return

    print(f"[Stripe Loader] 🔑 Using {mode.upper()} mode with key: {stripe.api_key[:20]}...")

    # ===== バックアップ作成 =====
    backup_path = env_path + ".bak"
    try:
        with open(env_path, "r", encoding="utf-8") as src, open(backup_path, "w", encoding="utf-8") as dst:
            dst.write(src.read())
        print(f"[Stripe Loader] 🧾 Backup created → {backup_path}")
    except Exception as e:
        print(f"[Stripe Loader] ⚠️ Backup failed: {e}")

    try:
        # ===== Stripeから取得 =====
        print("[Stripe Loader] 📡 Fetching products and prices from Stripe...")
        products = stripe.Product.list(active=True, limit=20)
        prices = stripe.Price.list(active=True, limit=20)

        # 全ての価格を取得（ページネーション対応）
        all_prices = list(prices.auto_paging_iter())
        all_products = list(products.auto_paging_iter())

        print(f"[Stripe Loader] 📦 Found {len(all_products)} products, {len(all_prices)} prices")

    except stripe.error.StripeError as e:
        print(f"[Stripe Loader] ❌ Stripe APIエラー: {e}")
        return
    except Exception as e:
        print(f"[Stripe Loader] ❌ 予期しないエラー: {e}")
        return

    # ===== プラン抽出 =====
    plans = []
    product_dict = {p.id: p for p in all_products}

    for price in all_prices:
        # サブスクリプションモードのみを対象
        if price.type != "recurring":
            continue

        product = product_dict.get(price.product)
        if not product:
            continue

        plan_data = {
            "plan_name": product.name,
            "price_id": price.id,
            "amount": (price.unit_amount or 0) / 100,
            "currency": price.currency.upper(),
            "interval": price.recurring.interval if price.recurring else None,
            "mode": mode,
            "updated_at": datetime.datetime.now().isoformat()
        }
        plans.append(plan_data)

    if not plans:
        print("[Stripe Loader] ⚠️ 有効なサブスクリプションプランが見つかりません。")
        return

    # プラン名でソート（FREE, PRO, ENTERPRISE の順に並べる）
    def get_plan_sort_key(plan):
        name = plan["plan_name"].upper()
        for i, target in enumerate(PLANS):
            if target in name:
                return i
        return 999

    plans.sort(key=get_plan_sort_key)

    print(f"[Stripe Loader] 📋 Found {len(plans)} subscription plans:")
    for i, plan in enumerate(plans, 1):
        print(f"  [{i}] {plan['plan_name']} - ${plan['amount']:.2f}/{plan.get('interval', 'month')} - {plan['price_id']}")

    # ===== .envを更新 =====
    try:
        # CONFIG_DIR が存在することを確認
        Path(CONFIG_DIR).mkdir(parents=True, exist_ok=True)

        for i, plan_name in enumerate(PLANS):
            if i < len(plans):
                price_id = plans[i]["price_id"]
                set_key(env_path, f"PRICE_ID_{plan_name}", price_id)
                print(f"[Stripe Loader] ✅ Updated PRICE_ID_{plan_name} = {price_id}")
            else:
                # プランが不足している場合はコメントアウトまたは削除
                print(f"[Stripe Loader] ⚠️ {plan_name} プランが見つかりませんでした。")

    except Exception as e:
        print(f"[Stripe Loader] ⚠️ .env 更新エラー: {e}")

    # ===== plans.json に保存 =====
    try:
        # 最新のデータのみを保存（履歴は別ファイルに保存する場合は変更）
        output_data = {
            "mode": mode,
            "updated_at": datetime.datetime.now().isoformat(),
            "plans": plans
        }

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

        print(f"[Stripe Loader] ✅ JSON saved → {json_path}")

    except Exception as e:
        print(f"[Stripe Loader] ⚠️ JSON 保存エラー: {e}")

    print(f"\n[Stripe Loader] ✅ {len(plans)}件のプランを同期しました ({mode.upper()})")
    print(f"  - .env 更新 → {env_path}")
    print(f"  - JSON 保存 → {json_path}")


# =============================
# 🖥 CLI実行
# =============================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Stripeプランを.envおよびplans.jsonに同期します。"
    )
    parser.add_argument(
        "--mode",
        choices=["test", "prod"],
        default="test",
        help="使用するモードを指定 (test/prod, デフォルト: test)"
    )
    args = parser.parse_args()

    load_and_sync_plans(mode=args.mode)

