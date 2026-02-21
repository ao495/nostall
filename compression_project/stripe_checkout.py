"""
Stripe Checkout Session Generator with Test/Prod Mode Support

This script allows you to create Stripe checkout sessions in either test or
production mode by loading environment variables from config/.env.test or
config/.env.prod files.
"""

import os
import argparse
import stripe
from dotenv import dotenv_values


def load_env(mode: str = "test") -> dict:
    """
    Load environment variables from config/.env.{mode} file.

    Args:
        mode: Either "test" or "prod"

    Returns:
        Dictionary of environment variables

    Raises:
        FileNotFoundError: If the env file doesn't exist
        ValueError: If STRIPE_SECRET_KEY is missing
    """
    env_file = os.path.join("config", f".env.{mode}")

    if not os.path.exists(env_file):
        raise FileNotFoundError(f"{env_file} が見つかりません。")

    env = dotenv_values(env_file)

    if "STRIPE_SECRET_KEY" not in env or not env["STRIPE_SECRET_KEY"]:
        raise ValueError(f"{env_file} に STRIPE_SECRET_KEY が設定されていません。")

    stripe.api_key = env["STRIPE_SECRET_KEY"]
    print(f"[StripeCheckout] ✅ Loaded {mode.upper()} mode from {env_file}")

    return env


def get_plans(env: dict) -> dict:
    """
    Extract price IDs from environment variables.

    Args:
        env: Dictionary of environment variables

    Returns:
        Dictionary mapping plan names to price IDs
    """
    plans = {}
    for key, value in env.items():
        if key.startswith("PRICE_ID_") and value:
            plan_name = key.replace("PRICE_ID_", "").replace("_", " ").title()
            plans[plan_name] = value
    return plans


def create_checkout_session(price_id: str, success_url: str = None, cancel_url: str = None) -> stripe.checkout.Session:
    """
    Create a Stripe checkout session.

    Args:
        price_id: Stripe price ID
        success_url: URL to redirect after successful payment
        cancel_url: URL to redirect after cancelled payment

    Returns:
        Stripe checkout session object
    """
    if success_url is None:
        success_url = "https://example.com/success"
    if cancel_url is None:
        cancel_url = "https://example.com/cancel"

    return stripe.checkout.Session.create(
        payment_method_types=["card"],
        line_items=[{"price": price_id, "quantity": 1}],
        mode="subscription",
        success_url=success_url,
        cancel_url=cancel_url,
    )


def main():
    """Main entry point for the Stripe checkout script."""
    parser = argparse.ArgumentParser(
        description="Create Stripe checkout sessions in test or production mode"
    )
    parser.add_argument(
        "--mode",
        choices=["test", "prod"],
        default="test",
        help="Mode to use: test (default) or prod"
    )
    args = parser.parse_args()

    try:
        # Load environment variables
        env = load_env(args.mode)

        # Get available plans
        plans = get_plans(env)

        if not plans:
            print("⚠️ プランが見つかりません。PRICE_ID_* で始まる環境変数を確認してください。")
            return

        # Display available plans
        print("\n💳 Stripe Checkout - 利用可能なプラン\n")
        plan_list = list(plans.items())
        for i, (name, price_id) in enumerate(plan_list, 1):
            print(f"[{i}] {name} → {price_id}")

        # Get user selection
        try:
            choice_input = input("\n➡ 購入したいプラン番号を入力してください: ").strip()
            choice = int(choice_input)

            if choice < 1 or choice > len(plan_list):
                print(f"⚠️ 無効な選択です。1-{len(plan_list)} の範囲で入力してください。")
                return

            selected_plan_name, selected_price_id = plan_list[choice - 1]

            print(f"\n[StripeCheckout] 選択されたプラン: {selected_plan_name}")
            print(f"[StripeCheckout] Price ID: {selected_price_id}")

            # Create checkout session
            session = create_checkout_session(selected_price_id)

            print("\n✅ Checkoutセッションが作成されました！")
            print(f"💳 Checkout URL:")
            print(session.url)

        except ValueError:
            print("⚠️ 無効な入力です。数値を入力してください。")
        except KeyboardInterrupt:
            print("\n\n⚠️ 処理がキャンセルされました。")
        except Exception as e:
            print(f"⚠️ エラーが発生しました: {e}")

    except FileNotFoundError as e:
        print(f"⚠️ {e}")
        print(f"💡 ヒント: config/.env.{args.mode} ファイルが存在することを確認してください。")
    except ValueError as e:
        print(f"⚠️ {e}")
    except Exception as e:
        print(f"⚠️ 予期しないエラーが発生しました: {e}")


if __name__ == "__main__":
    main()
