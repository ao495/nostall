"""
sales_tracker_mini.py
Sales Tracker Mini - 売上収集・分析システム

Stripeから売上データを収集し、NoStallにフィードバック
"""
from __future__ import annotations

import logging
import os
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("sales_tracker_mini")


class SalesTrackerMini:
    """
    売上収集・分析Mini
    
    Stripeから売上データを収集し、分析・レポート化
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
        self.logs_dir = self.base_dir / "logs" / "sales"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        
        self.stripe_secret_key = os.getenv("STRIPE_SECRET_KEY")
        self._stripe_client = None
    
    def _get_stripe_client(self):
        """Stripe APIクライアントを取得（遅延初期化）"""
        if self._stripe_client is None:
            try:
                import stripe
                if not self.stripe_secret_key:
                    stripe_key = os.getenv("STRIPE_SECRET_KEY")
                    if not stripe_key:
                        logger.warning("[SalesTrackerMini] STRIPE_SECRET_KEY not set")
                        return None
                    self.stripe_secret_key = stripe_key
                
                stripe.api_key = self.stripe_secret_key
                self._stripe_client = stripe
                return self._stripe_client
            except ImportError:
                logger.warning("[SalesTrackerMini] stripe package not available. Install with: pip install stripe")
                return None
        return self._stripe_client
    
    def fetch_sales(
        self,
        period_days: int = 30,
        limit: int = 100
    ) -> Dict[str, Any]:
        """
        過去n日間の売上を取得
        
        Parameters
        ----------
        period_days : int
            取得期間（日数）
        limit : int
            取得件数の上限
        
        Returns
        -------
        Dict[str, Any]
            売上データ
        """
        try:
            stripe = self._get_stripe_client()
            if not stripe:
                return {
                    "status": "error",
                    "message": "Stripe client not available",
                    "error_type": "stripe_not_available"
                }
            
            # 期間を計算
            since = int((datetime.now(timezone.utc) - timedelta(days=period_days)).timestamp())
            
            logger.info(f"[SalesTrackerMini] Fetching sales for last {period_days} days")
            
            # 支払いデータを取得
            charges = stripe.Charge.list(
                created={"gte": since},
                limit=limit
            )
            
            sales = []
            for charge in charges.auto_paging_iter():
                sales.append({
                    "id": charge.id,
                    "amount": charge.amount / 100,  # セントからドルに変換
                    "currency": charge.currency,
                    "customer": charge.customer,
                    "status": charge.status,
                    "created": datetime.fromtimestamp(charge.created, tz=timezone.utc).isoformat(),
                    "description": charge.description
                })
            
            logger.info(f"[SalesTrackerMini] Fetched {len(sales)} sales records")
            
            return {
                "status": "ok",
                "message": f"Fetched {len(sales)} sales records",
                "sales": sales,
                "period_days": period_days,
                "count": len(sales)
            }
            
        except Exception as e:
            logger.error(f"[SalesTrackerMini] Sales fetch error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Sales fetch failed: {str(e)}",
                "error_type": "fetch_error"
            }
    
    def summarize_performance(
        self,
        sales: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        売上パフォーマンスを集計
        
        Parameters
        ----------
        sales : List[Dict[str, Any]]
            売上データリスト
        
        Returns
        -------
        Dict[str, Any]
            集計結果
        """
        if not sales:
            return {
                "total_sales": 0,
                "transaction_count": 0,
                "average_amount": 0,
                "currency": "usd"
            }
        
        # 通貨ごとに集計
        currency_totals = {}
        currency_counts = {}
        
        for sale in sales:
            currency = sale.get("currency", "usd")
            amount = sale.get("amount", 0)
            
            if currency not in currency_totals:
                currency_totals[currency] = 0
                currency_counts[currency] = 0
            
            currency_totals[currency] += amount
            currency_counts[currency] += 1
        
        # 主要通貨（USD）の集計
        usd_total = currency_totals.get("usd", 0)
        usd_count = currency_counts.get("usd", len(sales))
        usd_avg = usd_total / usd_count if usd_count > 0 else 0
        
        # 全通貨の合計（USD換算、簡易版）
        total_sales = sum(currency_totals.values())
        total_count = len(sales)
        avg_amount = total_sales / total_count if total_count > 0 else 0
        
        # 日別集計
        daily_sales = {}
        for sale in sales:
            created_str = sale.get("created", "")
            if created_str:
                try:
                    created_date = datetime.fromisoformat(created_str.replace("Z", "+00:00"))
                    date_key = created_date.strftime("%Y-%m-%d")
                    if date_key not in daily_sales:
                        daily_sales[date_key] = 0
                    daily_sales[date_key] += sale.get("amount", 0)
                except Exception:
                    pass
        
        return {
            "total_sales": round(total_sales, 2),
            "transaction_count": total_count,
            "average_amount": round(avg_amount, 2),
            "currency_breakdown": {
                currency: {
                    "total": round(amount, 2),
                    "count": currency_counts[currency]
                }
                for currency, amount in currency_totals.items()
            },
            "daily_sales": daily_sales,
            "usd_total": round(usd_total, 2),
            "usd_average": round(usd_avg, 2)
        }
    
    def export_dashboard(
        self,
        sales_summary: Dict[str, Any],
        sales_data: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[Path]:
        """
        レポートをJSONで出力
        
        Parameters
        ----------
        sales_summary : Dict[str, Any]
            売上集計結果
        sales_data : Optional[List[Dict[str, Any]]]
            売上データ（詳細）
        
        Returns
        -------
        Optional[Path]
            レポートファイルのパス（失敗時はNone）
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_file = self.logs_dir / f"sales_report_{timestamp}.json"
            
            report_data = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "summary": sales_summary,
                "sales_data": sales_data or []
            }
            
            with open(report_file, "w", encoding="utf-8") as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"[SalesTrackerMini] Sales report saved to {report_file}")
            return report_file
            
        except Exception as e:
            logger.warning(f"[SalesTrackerMini] Failed to export dashboard: {e}")
            return None
    
    def track_sales(
        self,
        period_days: int = 30,
        export: bool = True
    ) -> Dict[str, Any]:
        """
        売上追跡を実行（一括処理）
        
        Parameters
        ----------
        period_days : int
            取得期間（日数）
        export : bool
            レポートを出力するか
        
        Returns
        -------
        Dict[str, Any]
            追跡結果
        """
        try:
            # 売上データを取得
            fetch_result = self.fetch_sales(period_days=period_days)
            
            if fetch_result.get("status") != "ok":
                return fetch_result
            
            sales = fetch_result.get("sales", [])
            
            # パフォーマンスを集計
            summary = self.summarize_performance(sales)
            
            # レポートを出力
            report_path = None
            if export:
                report_path = self.export_dashboard(summary, sales)
            
            return {
                "status": "ok",
                "message": "Sales tracking completed",
                "summary": summary,
                "sales_count": len(sales),
                "period_days": period_days,
                "report_path": str(report_path) if report_path else None
            }
            
        except Exception as e:
            logger.error(f"[SalesTrackerMini] Sales tracking error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Sales tracking failed: {str(e)}",
                "error_type": "tracking_error"
            }



