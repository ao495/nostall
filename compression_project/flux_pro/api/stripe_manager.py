import os
from dotenv import load_dotenv
import stripe

# 環境変数を読み込む
load_dotenv()
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")


def test_connection():
    """Stripe APIへの接続確認"""
    try:
        balance = stripe.Balance.retrieve()
        print("✅ Stripe API接続OK")
        print(balance)
    except Exception as e:
        print("❌ エラー:", e)


def get_subscription_status(customer_id: str):
    """顧客IDを指定してサブスクリプション状態を取得"""
    try:
        subs = stripe.Subscription.list(customer=customer_id, limit=1)
        if not subs.data:
            return {"active": False, "plan": None, "current_period_end": None}

        sub = subs.data[0]
        plan_name = (
            sub["items"]["data"][0]["price"].get("nickname")
            if sub["items"]["data"] else "Unknown"
        )

        current_period_end = sub.get("current_period_end", None)
        status = sub.get("status", "unknown")

        return {
            "active": status in ("active", "trialing"),
            "plan": plan_name,
            "current_period_end": current_period_end,
            "status": status,
        }
    except Exception as e:
        return {"active": False, "error": str(e)}


if __name__ == "__main__":
    # テスト実行
    test_connection()
    print(get_subscription_status("cus_TNUiOCp6fRWiYD"))
