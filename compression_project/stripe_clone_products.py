import stripe
import time
from dotenv import dotenv_values

# --- 本番とテストのキーを読み込み ---
prod_env = dotenv_values("config/.env.prod")
test_env = dotenv_values("config/.env.test")

prod_key = prod_env.get("STRIPE_SECRET_KEY")
test_key = test_env.get("STRIPE_SECRET_KEY")

if not (prod_key and test_key):
    raise ValueError("❌ Both STRIPE_SECRET_KEY values must exist in .env.prod and .env.test")

print("[Clone] 🔑 Using PROD → TEST cloning mode...")
stripe.api_key = prod_key

# --- 本番の商品を取得 ---
products = stripe.Product.list(active=True, limit=20)
print(f"[Clone] 📦 Found {len(products.data)} products in PROD")

stripe.api_key = test_key
for prod in products.data:
    print(f"\n[Clone] 🧩 Cloning: {prod.name}")

    # 新しい商品をテスト環境に作成
    new_prod = stripe.Product.create(
        name=prod.name,
        description=prod.description or "",
        active=True,
        metadata={"cloned_from": prod.id}
    )
    print(f"[Clone] ✅ Created TEST product: {new_prod.id}")

    # 本番の価格情報を取得して複製
    stripe.api_key = prod_key
    prices = stripe.Price.list(product=prod.id, active=True)

    stripe.api_key = test_key
    for price in prices.data:
        new_price = stripe.Price.create(
            product=new_prod.id,
            unit_amount=price.unit_amount,
            currency=price.currency,
            recurring=price.recurring or None,
            nickname=price.nickname or None,
        )
        print(f"[Clone] 💰 Created TEST price: {new_price.id}")

    time.sleep(0.5)

print("\n[Clone] 🎉 All products and prices cloned successfully!")
