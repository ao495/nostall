"""
stripe_mini.py
Stripe Mini - 販売・決済自動化システム

Factory Layer用のStripe統合Mini
各Mini/CLI作品を商品として登録し、販売プランを自動生成
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger("stripe_mini")


class StripeMini:
    """
    Stripe販売・決済Mini
    
    Factory Layer用のStripe統合
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        
        self.base_dir = Path(base_dir)
        self.stripe_secret_key = os.getenv("STRIPE_SECRET_KEY")
        
        # Stripe APIクライアント（遅延初期化）
        self._stripe_client = None
    
    def _get_stripe_client(self):
        """Stripe APIクライアントを取得（遅延初期化）"""
        if self._stripe_client is None:
            try:
                import stripe
                if not self.stripe_secret_key:
                    stripe_key = os.getenv("STRIPE_SECRET_KEY")
                    if not stripe_key:
                        logger.warning("[StripeMini] STRIPE_SECRET_KEY not set")
                        return None
                    self.stripe_secret_key = stripe_key
                
                stripe.api_key = self.stripe_secret_key
                self._stripe_client = stripe
                return self._stripe_client
            except ImportError:
                logger.warning("[StripeMini] stripe package not available. Install with: pip install stripe")
                return None
        return self._stripe_client
    
    def create_product(
        self,
        name: str,
        description: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        商品を作成
        
        Parameters
        ----------
        name : str
            商品名
        description : str
            商品説明
        metadata : Optional[Dict[str, Any]]
            追加メタデータ
        
        Returns
        -------
        Dict[str, Any]
            商品作成結果
        """
        try:
            stripe = self._get_stripe_client()
            if not stripe:
                return {
                    "status": "error",
                    "message": "Stripe client not available",
                    "error_type": "stripe_not_available"
                }
            
            product_data = {
                "name": name,
                "description": description
            }
            
            if metadata:
                product_data["metadata"] = metadata
            
            logger.info(f"[StripeMini] Creating product: {name}")
            product = stripe.Product.create(**product_data)
            
            return {
                "status": "ok",
                "message": "Product created successfully",
                "product_id": product.id,
                "product": {
                    "id": product.id,
                    "name": product.name,
                    "description": product.description,
                    "created": product.created
                }
            }
            
        except Exception as e:
            logger.error(f"[StripeMini] Product creation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Product creation failed: {str(e)}",
                "error_type": "product_creation_error"
            }
    
    def create_price_tier(
        self,
        product_id: str,
        plan_type: str,
        amount: int,
        currency: str = "usd",
        interval: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        価格プランを作成
        
        Parameters
        ----------
        product_id : str
            商品ID
        plan_type : str
            プランタイプ（"free" | "pro" | "business"）
        amount : int
            価格（セント単位、例: 1000 = $10.00）
        currency : str
            通貨（デフォルト: "usd"）
        interval : Optional[str]
            課金間隔（"month" | "year" | None = 一回限り）
        
        Returns
        -------
        Dict[str, Any]
            価格作成結果
        """
        try:
            stripe = self._get_stripe_client()
            if not stripe:
                return {
                    "status": "error",
                    "message": "Stripe client not available",
                    "error_type": "stripe_not_available"
                }
            
            price_data = {
                "product": product_id,
                "unit_amount": amount,
                "currency": currency,
                "metadata": {
                    "plan_type": plan_type
                }
            }
            
            if interval:
                price_data["recurring"] = {"interval": interval}
            
            logger.info(f"[StripeMini] Creating price: {plan_type} - ${amount/100:.2f}")
            price = stripe.Price.create(**price_data)
            
            return {
                "status": "ok",
                "message": "Price created successfully",
                "price_id": price.id,
                "price": {
                    "id": price.id,
                    "amount": price.unit_amount,
                    "currency": price.currency,
                    "plan_type": plan_type,
                    "interval": interval
                }
            }
            
        except Exception as e:
            logger.error(f"[StripeMini] Price creation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Price creation failed: {str(e)}",
                "error_type": "price_creation_error"
            }
    
    def generate_checkout_link(
        self,
        price_id: str,
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        チェックアウトリンクを生成
        
        Parameters
        ----------
        price_id : str
            価格ID
        success_url : Optional[str]
            成功時のリダイレクトURL
        cancel_url : Optional[str]
            キャンセル時のリダイレクトURL
        
        Returns
        -------
        Dict[str, Any]
            チェックアウトリンク生成結果
        """
        try:
            stripe = self._get_stripe_client()
            if not stripe:
                return {
                    "status": "error",
                    "message": "Stripe client not available",
                    "error_type": "stripe_not_available"
                }
            
            session_data = {
                "mode": "payment",
                "line_items": [{"price": price_id, "quantity": 1}],
                "success_url": success_url or "https://example.com/success",
                "cancel_url": cancel_url or "https://example.com/cancel"
            }
            
            logger.info(f"[StripeMini] Creating checkout session for price: {price_id}")
            session = stripe.checkout.Session.create(**session_data)
            
            return {
                "status": "ok",
                "message": "Checkout link generated successfully",
                "checkout_url": session.url,
                "session_id": session.id
            }
            
        except Exception as e:
            logger.error(f"[StripeMini] Checkout link generation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Checkout link generation failed: {str(e)}",
                "error_type": "checkout_error"
            }
    
    def sync_with_factory(
        self,
        package_name: str,
        version: str,
        description: str,
        pricing_tiers: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Factory Hubと連携して商品を登録
        
        Parameters
        ----------
        package_name : str
            パッケージ名
        version : str
            バージョン
        description : str
            商品説明
        pricing_tiers : Optional[List[Dict[str, Any]]]
            価格プランリスト
        
        Returns
        -------
        Dict[str, Any]
            登録結果
        """
        try:
            # 商品を作成
            product_result = self.create_product(
                name=f"{package_name} v{version}",
                description=description,
                metadata={
                    "package_name": package_name,
                    "version": version,
                    "source": "factory_layer"
                }
            )
            
            if product_result.get("status") != "ok":
                return product_result
            
            product_id = product_result["product_id"]
            
            # 価格プランを作成
            prices = []
            if pricing_tiers:
                for tier in pricing_tiers:
                    price_result = self.create_price_tier(
                        product_id=product_id,
                        plan_type=tier.get("plan_type", "pro"),
                        amount=tier.get("amount", 1000),
                        currency=tier.get("currency", "usd"),
                        interval=tier.get("interval")
                    )
                    if price_result.get("status") == "ok":
                        prices.append(price_result["price"])
            
            return {
                "status": "ok",
                "message": "Product synced with Factory",
                "product": product_result["product"],
                "prices": prices
            }
            
        except Exception as e:
            logger.error(f"[StripeMini] Factory sync error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Factory sync failed: {str(e)}",
                "error_type": "sync_error"
            }



