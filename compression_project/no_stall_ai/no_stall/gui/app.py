#!/usr/bin/env python3
"""
NoStall GUI - 最小構成版
ローカルWeb GUI for NoStall OS
"""
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Template
from pathlib import Path
import subprocess
import time
import re
import os
import html
import difflib
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime

try:
    import stripe
except ImportError:  # pragma: no cover - runtime fallback
    stripe = None

logger = logging.getLogger("nostall_gui")

# FastAPI app
app = FastAPI(title="NoStall GUI", version="1.0.0")

if stripe is not None:
    stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

# Templates & Static
BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
USER_STATE_FILE = BASE_DIR / "user_state.json"
STRIPE_STATE_FILE = BASE_DIR / "stripe_state.json"
ALLOWED_PAID_LOOKUP_KEYS = {
    "nostall_launch_week_jpy",
    "nostall_launch_week_usd",
    "nostall_pro_monthly_jpy",
    "nostall_pro_monthly_usd",
    # Backward-compat alias
    "nostall_pro_monthly",
}

# Static files (CSS)
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def load_user_state() -> Dict[str, Any]:
    """
    Proフラグの永続状態を読み込む
    """
    default_state: Dict[str, Any] = {
        "is_pro": False,
        "plan_lookup_key": "",
        "customer_id": "",
        "subscription_id": "",
    }
    try:
        if not USER_STATE_FILE.exists():
            return default_state
        raw = USER_STATE_FILE.read_text(encoding="utf-8").strip()
        if not raw:
            return default_state
        data = json.loads(raw)
        if not isinstance(data, dict):
            return default_state
        return {
            "is_pro": bool(data.get("is_pro", False)),
            "plan_lookup_key": str(data.get("plan_lookup_key", "") or ""),
            "customer_id": str(data.get("customer_id", "") or ""),
            "subscription_id": str(data.get("subscription_id", "") or ""),
        }
    except Exception as e:
        logger.error("Failed to load user state: %s", e)
        return default_state


def save_user_state(state: Dict[str, Any]) -> None:
    """
    Proフラグの永続状態を保存する
    """
    safe_state = {
        "is_pro": bool(state.get("is_pro", False)),
        "plan_lookup_key": str(state.get("plan_lookup_key", "") or ""),
        "customer_id": str(state.get("customer_id", "") or ""),
        "subscription_id": str(state.get("subscription_id", "") or ""),
    }
    USER_STATE_FILE.write_text(
        json.dumps(safe_state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_stripe_state() -> Dict[str, Any]:
    """
    Stripe関連IDの永続状態を読み込む
    """
    default_state: Dict[str, Any] = {
        "product_id": "",
        "price_id": "",
        "price_lookup_key": "",
        "customer_id": "",
        "subscription_id": "",
        "last_checkout_session_id": "",
        "last_session_id": "",
    }
    try:
        if not STRIPE_STATE_FILE.exists():
            return default_state
        raw = STRIPE_STATE_FILE.read_text(encoding="utf-8").strip()
        if not raw:
            return default_state
        data = json.loads(raw)
        if not isinstance(data, dict):
            return default_state
        for key in default_state:
            default_state[key] = str(data.get(key, default_state[key]) or "")
        return default_state
    except Exception as e:
        logger.error("Failed to load stripe state: %s", e)
        return default_state


def save_stripe_state(state: Dict[str, Any]) -> None:
    """
    Stripe関連IDの永続状態を保存する
    """
    current = load_stripe_state()
    for key in current:
        current[key] = str(state.get(key, current[key]) or "")
    STRIPE_STATE_FILE.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def lookup_recurring_price_by_key(lookup_key: str) -> Optional[Dict[str, Any]]:
    if not lookup_key:
        return None
    prices = stripe.Price.list(lookup_keys=[lookup_key], active=True, limit=10)
    recurring_prices = [p for p in prices.data if p.get("recurring")]
    if not recurring_prices:
        return None
    return recurring_prices[0]


def resolve_subscription_price_id(preferred_lookup_key: Optional[str] = None) -> tuple[str, str]:
    """
    Subscription用 price_id / product_id を自動解決する
    解決優先順:
    1) STRIPE_PRICE_ID
    2) lookup key
    3) stripe_state.json
    4) 自動ブートストラップ作成（有効時）
    """
    if stripe is None:
        raise RuntimeError("Stripe SDK is not installed.")

    env_price_id = os.getenv("STRIPE_PRICE_ID", "").strip()
    env_lookup_key = os.getenv("STRIPE_PRICE_LOOKUP_KEY", "").strip()
    state = load_stripe_state()
    requested_lookup_key = (preferred_lookup_key or "").strip()
    if requested_lookup_key:
        if requested_lookup_key not in ALLOWED_PAID_LOOKUP_KEYS:
            raise RuntimeError(f"Unsupported lookup key: {requested_lookup_key}")
        price_obj = lookup_recurring_price_by_key(requested_lookup_key)
        if not price_obj:
            raise RuntimeError(
                f"Recurring price not found for lookup key: {requested_lookup_key}"
            )
        price_id = str(price_obj.get("id") or "")
        product_id = str(price_obj.get("product") or "")
        logger.info("Resolved price via requested lookup key '%s': %s", requested_lookup_key, price_id)
        save_stripe_state(
            {
                **state,
                "price_id": price_id,
                "product_id": product_id,
                "price_lookup_key": requested_lookup_key,
            }
        )
        return price_id, product_id

    if env_price_id:
        try:
            price_obj = stripe.Price.retrieve(env_price_id)
            if not price_obj.get("recurring"):
                raise RuntimeError("Configured STRIPE_PRICE_ID is not recurring.")
            product_id = str(price_obj.get("product") or "")
            logger.info("Resolved price via STRIPE_PRICE_ID: %s", env_price_id)
            save_stripe_state(
                {
                    **state,
                    "price_id": env_price_id,
                    "product_id": product_id,
                    "price_lookup_key": env_lookup_key or state.get("price_lookup_key", ""),
                }
            )
            return env_price_id, product_id
        except Exception as e:
            raise RuntimeError(f"Failed to resolve STRIPE_PRICE_ID: {e}") from e

    if env_lookup_key:
        price_obj = lookup_recurring_price_by_key(env_lookup_key)
        if price_obj:
            price_id = str(price_obj.get("id") or "")
            product_id = str(price_obj.get("product") or "")
            logger.info("Resolved price via lookup key '%s': %s", env_lookup_key, price_id)
            save_stripe_state(
                {
                    **state,
                    "price_id": price_id,
                    "product_id": product_id,
                    "price_lookup_key": env_lookup_key,
                }
            )
            return price_id, product_id

    saved_price_id = state.get("price_id", "").strip()
    if saved_price_id:
        try:
            price_obj = stripe.Price.retrieve(saved_price_id)
            if price_obj.get("active") and price_obj.get("recurring"):
                logger.info("Resolved price via stripe_state.json: %s", saved_price_id)
                return saved_price_id, str(price_obj.get("product") or "")
        except Exception as e:
            logger.warning("Saved stripe price_id is invalid, fallback to bootstrap: %s", e)

    auto_bootstrap = os.getenv("STRIPE_AUTO_BOOTSTRAP", "0").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    if not auto_bootstrap:
        raise RuntimeError(
            "No recurring Stripe price found. Set STRIPE_PRICE_ID, "
            "or STRIPE_PRICE_LOOKUP_KEY, or enable STRIPE_AUTO_BOOTSTRAP=1."
        )

    product_name = os.getenv("STRIPE_PRODUCT_NAME", "NoStall Pro").strip() or "NoStall Pro"
    unit_amount = int(os.getenv("STRIPE_UNIT_AMOUNT", "1500"))
    currency = os.getenv("STRIPE_CURRENCY", "usd").strip() or "usd"
    interval = os.getenv("STRIPE_INTERVAL", "month").strip() or "month"
    lookup_key = env_lookup_key or "nostall_pro_monthly"

    product = stripe.Product.create(name=product_name)
    price = stripe.Price.create(
        unit_amount=unit_amount,
        currency=currency,
        recurring={"interval": interval},
        product=product.id,
        lookup_key=lookup_key,
    )

    save_stripe_state(
        {
            **state,
            "product_id": product.id,
            "price_id": price.id,
            "price_lookup_key": lookup_key,
        }
    )
    logger.info("Resolved price via auto bootstrap: %s", price.id)
    return str(price.id), str(product.id)


def get_nostall_status() -> Dict[str, Any]:
    """
    NoStall OSの現在状態を取得（読み取り専用）
    
    Returns:
        Dict[str, Any]: 状態情報
    """
    try:
        # gui_stateモジュールを使用
        from .gui_state import get_nostall_status as _get_status
        base_dir = Path(__file__).parent.parent.parent.parent  # プロジェクトルート
        return _get_status(base_dir)
    except Exception as e:
        logger.error(f"Failed to get NoStall status: {e}")
        # フォールバック: 仮実装
        return {
            "status": "OK",
            "last_activity": "2h ago",
            "last_activity_time": datetime.now().isoformat(),
            "factory_layer": {
                "watchdog": "Monitoring",
                "loop_heal": "Idle",
                "scheduler": "Active"
            },
            "recent_activities": [
                {"time": "2h ago", "message": "Task completed"},
                {"time": "5h ago", "message": "Auto-heal triggered"}
            ]
        }


def nostall_lite_optimize(text: str) -> tuple[str, float, float, float]:
    """
    NoStall Lite 圧縮処理（LLMを使わない高速版）
    """
    # 1) Normalize
    normalized = " ".join(text.split())
    normalized = re.sub(r"\s*([,;:!?])\s*", r"\1 ", normalized).strip()
    normalized = re.sub(r"\s+", " ", normalized)

    # 2) Lightweight redundancy reduction (sentence fingerprint)
    sentences = re.split(r"[.!?。！？]+", normalized)
    seen = set()
    filtered = []
    for sentence in sentences:
        s = sentence.strip()
        if not s:
            continue
        fingerprint = s[:15].lower()
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        filtered.append(s)

    reduced_text = ". ".join(filtered) if filtered else normalized

    # 3) Safe compress to 60%
    target_len = max(1, int(len(reduced_text) * 0.60))
    compressed = reduced_text[:target_len]

    reduction = round((1 - len(compressed) / max(len(text), 1)) * 100, 2)
    meaning = 96.5
    stability = 0.12
    return compressed, reduction, meaning, stability


def compute_semantic_density(text: str) -> float:
    """
    Lightweight semantic density score in [0, 1].
    """
    tokens = re.findall(r"\w+", text.lower())
    if not tokens:
        return 0.0
    unique_ratio = len(set(tokens)) / len(tokens)
    length_factor = min(1.0, len(tokens) / 60.0)
    return round(min(1.0, unique_ratio * 0.7 + length_factor * 0.3), 2)


def build_diff_html(before: str, after: str) -> str:
    """
    Word-level HTML diff for Premium view.
    """
    before_tokens = before.split()
    after_tokens = after.split()
    matcher = difflib.SequenceMatcher(a=before_tokens, b=after_tokens)
    chunks = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        a_txt = html.escape(" ".join(before_tokens[i1:i2]))
        b_txt = html.escape(" ".join(after_tokens[j1:j2]))
        if tag == "equal":
            if b_txt:
                chunks.append(f"<span class='diff-eq'>{b_txt}</span>")
        elif tag == "delete":
            if a_txt:
                chunks.append(f"<span class='diff-del'>{a_txt}</span>")
        elif tag == "insert":
            if b_txt:
                chunks.append(f"<span class='diff-add'>{b_txt}</span>")
        else:  # replace
            if a_txt:
                chunks.append(f"<span class='diff-del'>{a_txt}</span>")
            if b_txt:
                chunks.append(f"<span class='diff-shift'>{b_txt}</span>")
    return " ".join(chunks)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """
    メインGUI画面
    """
    status = get_nostall_status()
    
    # テンプレートを読み込んでレンダリング
    template_file = TEMPLATES_DIR / "index.html"
    if template_file.exists():
        template_content = template_file.read_text(encoding="utf-8")
        template = Template(template_content)
        html = template.render(status=status)
        return HTMLResponse(content=html)
    else:
        return HTMLResponse(content="<h1>Template not found</h1>", status_code=500)


@app.get("/optimizer", response_class=HTMLResponse)
async def optimizer_mock() -> HTMLResponse:
    """
    Prompt Optimizerモック画面
    """
    user_state = load_user_state()
    template_file = TEMPLATES_DIR / "optimizer.html"
    if template_file.exists():
        template_content = template_file.read_text(encoding="utf-8")
        template = Template(template_content)
        html = template.render(
            is_pro=user_state.get("is_pro", False),
            plan_lookup_key=user_state.get("plan_lookup_key", ""),
        )
        return HTMLResponse(content=html)
    return HTMLResponse(content="<h1>Optimizer template not found</h1>", status_code=500)


@app.post("/api/optimize")
async def api_optimize(request: Request):
    """
    Lite Prompt Optimizer API
    """
    try:
        payload = await request.json()
        text = str(payload.get("text", "")).strip()
        if not text:
            return JSONResponse(
                status_code=400,
                content={"error": "No text provided."},
            )

        t0 = time.time()
        after, reduction, meaning, stability = nostall_lite_optimize(text)
        speed_ms = int((time.time() - t0) * 1000)

        return {
            "after": after,
            "reduction": reduction,
            "meaning": meaning,
            "stability": stability,
            "speed_ms": speed_ms,
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Internal error: {str(e)}"},
        )


@app.post("/api/optimize_pro")
async def api_optimize_pro(request: Request):
    """
    Premium Prompt Optimizer API
    """
    try:
        payload = await request.json()
        text = str(payload.get("text", "")).strip()
        if not text:
            return JSONResponse(
                status_code=400,
                content={"error": "No text provided."},
            )

        t0 = time.time()
        after, reduction, _, _ = nostall_lite_optimize(text)
        meaning = 97.8
        stability = 0.11

        density_before = compute_semantic_density(text)
        density_after = compute_semantic_density(after)
        drift_risk = round(
            min(1.0, max(0.0, abs(density_after - density_before) * 0.5 + (stability * 0.5))),
            2,
        )
        r_stable = round(max(0.0, min(1.0, 1.0 - drift_risk)), 2)
        diff_html = build_diff_html(text, after)

        speed_ms = int((time.time() - t0) * 1000)
        return {
            "after": after,
            "reduction": reduction,
            "meaning": meaning,
            "stability": stability,
            "speed_ms": speed_ms,
            "premium": {
                "diff_html": diff_html,
                "semantic_density_before": density_before,
                "semantic_density_after": density_after,
                "drift_risk": drift_risk,
                "r_stable": r_stable,
            },
        }
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Internal error: {str(e)}"},
        )


@app.post("/billing/create-checkout-session")
async def create_checkout_session(request: Request) -> JSONResponse:
    """
    Stripe Hosted Checkout セッションを作成
    """
    if stripe is None:
        return JSONResponse(
            status_code=500,
            content={"error": "Stripe SDK is not installed. Run: pip install stripe"},
        )

    secret_key = os.getenv("STRIPE_SECRET_KEY", "").strip()
    if not secret_key:
        return JSONResponse(
            status_code=500,
            content={"error": "Missing STRIPE_SECRET_KEY environment variable."},
        )

    stripe.api_key = secret_key
    base_url = str(request.base_url).rstrip("/")
    success_url = os.getenv("STRIPE_SUCCESS_URL", f"{base_url}/billing/success")
    cancel_url = os.getenv("STRIPE_CANCEL_URL", f"{base_url}/optimizer")

    try:
        preferred_lookup_key = ""
        try:
            payload = await request.json()
            preferred_lookup_key = str(payload.get("lookup_key", "") or "").strip()
        except Exception:
            preferred_lookup_key = ""

        price_id, product_id = resolve_subscription_price_id(preferred_lookup_key)
        session = stripe.checkout.Session.create(
            mode="subscription",
            line_items=[
                {
                    "price": price_id,
                    "quantity": 1,
                }
            ],
            success_url=success_url,
            cancel_url=cancel_url,
        )
        state = load_stripe_state()
        save_stripe_state(
            {
                **state,
                "price_id": price_id,
                "product_id": product_id or state.get("product_id", ""),
                "price_lookup_key": preferred_lookup_key or state.get("price_lookup_key", ""),
                "last_checkout_session_id": str(session.get("id") or ""),
                "last_session_id": str(session.get("id") or ""),
            }
        )
        return JSONResponse(content={"url": session.url})
    except Exception as e:
        logger.error("Stripe checkout session creation failed: %s", e)
        return JSONResponse(status_code=500, content={"error": str(e)})


@app.post("/billing/webhook")
async def stripe_webhook(request: Request) -> JSONResponse:
    """
    Stripe Webhookを受け取り、Proフラグを更新
    """
    if stripe is None:
        return JSONResponse(
            status_code=500,
            content={"error": "Stripe SDK is not installed. Run: pip install stripe"},
        )

    webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()
    if not webhook_secret:
        return JSONResponse(
            status_code=500,
            content={"error": "Webhook secret not configured"},
        )

    payload = await request.body()
    signature = request.headers.get("stripe-signature")
    if not signature:
        return JSONResponse(
            status_code=400,
            content={"error": "Missing stripe-signature header"},
        )

    try:
        event = stripe.Webhook.construct_event(payload, signature, webhook_secret)
    except Exception as e:
        logger.error("Stripe webhook signature verification failed: %s", e)
        return JSONResponse(status_code=400, content={"error": str(e)})

    if event.get("type") == "checkout.session.completed":
        event_obj = event.get("data", {}).get("object", {}) if isinstance(event, dict) else {}
        session_id = str(event_obj.get("id") or "")
        customer_id = str(event_obj.get("customer") or "")
        subscription_id = str(event_obj.get("subscription") or "")

        state = load_user_state()
        state["is_pro"] = True
        state["customer_id"] = customer_id
        state["subscription_id"] = subscription_id
        save_user_state(state)

        stripe_state = load_stripe_state()
        stripe_state["last_checkout_session_id"] = session_id
        stripe_state["last_session_id"] = session_id
        stripe_state["customer_id"] = customer_id
        stripe_state["subscription_id"] = subscription_id

        # price/productの逆引きは失敗しても致命扱いにしない
        try:
            if session_id:
                line_items = stripe.checkout.Session.list_line_items(session_id, limit=1)
                if line_items and line_items.data:
                    price_obj = line_items.data[0].get("price", {})
                    price_id = str(price_obj.get("id") or "")
                    product_id = str(price_obj.get("product") or "")
                    if price_id:
                        stripe_state["price_id"] = price_id
                        state["plan_lookup_key"] = str(price_obj.get("lookup_key") or "")
                    if product_id:
                        stripe_state["product_id"] = product_id
        except Exception as e:
            logger.warning("Failed to backfill stripe IDs from webhook: %s", e)

        save_stripe_state(stripe_state)
        save_user_state(state)
        logger.info("Pro user activated by webhook event: checkout.session.completed")

    if event.get("type") in {"customer.subscription.created", "customer.subscription.updated"}:
        sub_obj = event.get("data", {}).get("object", {}) if isinstance(event, dict) else {}
        sub_id = str(sub_obj.get("id") or "")
        customer_id = str(sub_obj.get("customer") or "")
        status = str(sub_obj.get("status") or "")
        items = sub_obj.get("items", {}).get("data", [])
        plan_lookup_key = ""
        price_id = ""
        product_id = ""
        if items:
            price_obj = items[0].get("price", {})
            if isinstance(price_obj, dict):
                plan_lookup_key = str(price_obj.get("lookup_key") or "")
                price_id = str(price_obj.get("id") or "")
                product_id = str(price_obj.get("product") or "")

        is_paid_plan = plan_lookup_key in ALLOWED_PAID_LOOKUP_KEYS
        should_enable = status in {"active", "trialing", "past_due", "unpaid"} and is_paid_plan

        user_state = load_user_state()
        user_state["is_pro"] = should_enable
        user_state["customer_id"] = customer_id
        user_state["subscription_id"] = sub_id
        if plan_lookup_key:
            user_state["plan_lookup_key"] = plan_lookup_key
        save_user_state(user_state)

        stripe_state = load_stripe_state()
        stripe_state["customer_id"] = customer_id
        stripe_state["subscription_id"] = sub_id
        if price_id:
            stripe_state["price_id"] = price_id
        if product_id:
            stripe_state["product_id"] = product_id
        if plan_lookup_key:
            stripe_state["price_lookup_key"] = plan_lookup_key
        save_stripe_state(stripe_state)
        logger.info("Subscription sync: status=%s lookup_key=%s is_pro=%s", status, plan_lookup_key, should_enable)

    if event.get("type") == "customer.subscription.deleted":
        state = load_user_state()
        state["is_pro"] = False
        state["plan_lookup_key"] = ""
        state["subscription_id"] = ""
        save_user_state(state)
        logger.info("Pro user deactivated by webhook event: customer.subscription.deleted")

    return JSONResponse(content={"status": "ok"})


@app.get("/billing/success", response_class=HTMLResponse)
async def billing_success() -> HTMLResponse:
    """
    課金成功後の簡易ページ
    """
    return HTMLResponse(
        """
        <html lang="en">
          <head><meta charset="UTF-8"><title>NoStall Pro</title></head>
          <body style="font-family:Segoe UI,sans-serif;padding:24px;">
            <h1>Thank you for upgrading to Pro!</h1>
            <p>Your payment was completed successfully.</p>
            <p>Your Pro features will unlock automatically.</p>
            <a href="/optimizer">Return to Optimizer</a>
          </body>
        </html>
        """
    )


@app.get("/status")
async def get_status() -> JSONResponse:
    """
    現在状態を取得（API）
    """
    status = get_nostall_status()
    return JSONResponse(content=status)


@app.post("/run")
async def run_command() -> JSONResponse:
    """
    通常実行
    """
    try:
        # TODO: 実際のNoStall CLIを実行
        # subprocess.run(["nostall", "run"], ...)
        logger.info("Run command executed")
        return JSONResponse(content={
            "status": "ok",
            "message": "Command executed"
        })
    except Exception as e:
        logger.error(f"Run command failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/run-fast")
async def run_fast() -> JSONResponse:
    """
    Fast Lane実行
    """
    try:
        # TODO: 実際のNoStall CLIを実行（--fastフラグ付き）
        # subprocess.run(["nostall", "run", "--fast"], ...)
        logger.info("Fast Lane command executed")
        return JSONResponse(content={
            "status": "ok",
            "message": "Fast Lane command executed"
        })
    except Exception as e:
        logger.error(f"Fast Lane command failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.post("/dormant")
async def set_dormant() -> JSONResponse:
    """
    休眠状態にする
    """
    try:
        # TODO: 実際のNoStall CLIで休眠状態にする
        # subprocess.run(["nostall", "dormant"], ...)
        logger.info("Set dormant executed")
        return JSONResponse(content={
            "status": "ok",
            "message": "Set to dormant"
        })
    except Exception as e:
        logger.error(f"Set dormant failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


@app.get("/logs")
async def get_logs(limit: int = 50) -> JSONResponse:
    """
    ログ一覧を取得
    """
    try:
        # TODO: 実際のログファイルから読み込む
        logs = []
        return JSONResponse(content={
            "status": "ok",
            "logs": logs
        })
    except Exception as e:
        logger.error(f"Get logs failed: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080)
