"""
notifier.py
Factory Layer通知システム

Factory Layerの各種イベント（登録、リリース、販売、再投資など）を
Slack/Discord/Email等に通知する
"""
from __future__ import annotations

import os
import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from pathlib import Path

import requests

logger = logging.getLogger("factory_notifier")


class FactoryNotifier:
    """
    Factory Layer通知システム
    
    Factory Layerの各種イベントを外部サービス（Slack/Discord/Email等）に通知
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
        
        # 通知設定（環境変数から取得）
        self.slack_webhook_url = os.getenv("SLACK_WEBHOOK_URL", "")
        self.discord_webhook_url = os.getenv("DISCORD_WEBHOOK_URL", "")
        self.email_enabled = os.getenv("FACTORY_EMAIL_ENABLED", "false").lower() == "true"
        self.email_smtp_host = os.getenv("FACTORY_EMAIL_SMTP_HOST", "")
        self.email_smtp_port = int(os.getenv("FACTORY_EMAIL_SMTP_PORT", "587"))
        self.email_from = os.getenv("FACTORY_EMAIL_FROM", "")
        self.email_to = os.getenv("FACTORY_EMAIL_TO", "")
        
        # 通知レベル（all, success, error, none）
        self.notification_level = os.getenv("FACTORY_NOTIFICATION_LEVEL", "all").lower()
    
    def _should_notify(self, status: str) -> bool:
        """
        通知すべきかどうかを判定
        
        Parameters
        ----------
        status : str
            ステータス（"ok", "error", "warning"）
        
        Returns
        -------
        bool
            通知すべきかどうか
        """
        if self.notification_level == "none":
            return False
        elif self.notification_level == "error":
            return status == "error"
        elif self.notification_level == "success":
            return status == "ok"
        else:  # all
            return True
    
    def _format_slack_message(
        self,
        event_type: str,
        status: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Slack形式のメッセージをフォーマット
        
        Parameters
        ----------
        event_type : str
            イベントタイプ（register, release, test, sell, sales, reinvest等）
        status : str
            ステータス（"ok", "error", "warning"）
        message : str
            メッセージ
        metadata : Optional[Dict[str, Any]]
            メタデータ
        
        Returns
        -------
        Dict[str, Any]
            Slack形式のペイロード
        """
        # イベントタイプ別のアイコンと色
        event_icons = {
            "register": "📦",
            "release": "🚀",
            "test": "🧪",
            "check": "✅",
            "autoversion": "🔢",
            "sell": "💰",
            "sales": "📊",
            "reinvest": "🔄"
        }
        
        status_colors = {
            "ok": "#2eb67d",  # Green
            "error": "#e01e5a",  # Red
            "warning": "#ffc107"  # Yellow
        }
        
        icon = event_icons.get(event_type, "⚙️")
        color = status_colors.get(status, "#808080")
        
        # メッセージ本文を構築
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{icon} Factory Layer: {event_type.upper()}"
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Status:* {status.upper()}\n*Message:* {message}"
                }
            }
        ]
        
        # メタデータを追加
        if metadata:
            fields = []
            for key, value in metadata.items():
                if value is not None:
                    fields.append({
                        "type": "mrkdwn",
                        "text": f"*{key}:* {value}"
                    })
            
            if fields:
                blocks.append({
                    "type": "section",
                    "fields": fields[:10]  # 最大10フィールド
                })
        
        # タイムスタンプを追加
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"*Timestamp:* {datetime.now(timezone.utc).isoformat()}"
                }
            ]
        })
        
        return {
            "attachments": [
                {
                    "color": color,
                    "blocks": blocks
                }
            ]
        }
    
    def _format_discord_message(
        self,
        event_type: str,
        status: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Discord形式のメッセージをフォーマット
        
        Parameters
        ----------
        event_type : str
            イベントタイプ
        status : str
            ステータス
        message : str
            メッセージ
        metadata : Optional[Dict[str, Any]]
            メタデータ
        
        Returns
        -------
        Dict[str, Any]
            Discord形式のペイロード
        """
        event_icons = {
            "register": "📦",
            "release": "🚀",
            "test": "🧪",
            "check": "✅",
            "autoversion": "🔢",
            "sell": "💰",
            "sales": "📊",
            "reinvest": "🔄"
        }
        
        status_colors = {
            "ok": 0x00ff00,  # Green
            "error": 0xff0000,  # Red
            "warning": 0xffff00  # Yellow
        }
        
        icon = event_icons.get(event_type, "⚙️")
        color = status_colors.get(status, 0x808080)
        
        fields = []
        if metadata:
            for key, value in list(metadata.items())[:25]:  # Discordは最大25フィールド
                if value is not None:
                    fields.append({
                        "name": key,
                        "value": str(value),
                        "inline": True
                    })
        
        return {
            "embeds": [
                {
                    "title": f"{icon} Factory Layer: {event_type.upper()}",
                    "description": message,
                    "color": color,
                    "fields": fields,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
            ]
        }
    
    def notify_slack(
        self,
        event_type: str,
        status: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Slackに通知を送信
        
        Parameters
        ----------
        event_type : str
            イベントタイプ
        status : str
            ステータス
        message : str
            メッセージ
        metadata : Optional[Dict[str, Any]]
            メタデータ
        
        Returns
        -------
        bool
            送信成功したかどうか
        """
        if not self.slack_webhook_url:
            return False
        
        if not self._should_notify(status):
            return False
        
        try:
            payload = self._format_slack_message(event_type, status, message, metadata)
            
            response = requests.post(
                self.slack_webhook_url,
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            response.raise_for_status()
            
            logger.info(f"[FactoryNotifier] Slack notification sent: {event_type} - {status}")
            return True
            
        except Exception as e:
            logger.warning(f"[FactoryNotifier] Slack notification failed: {e}")
            return False
    
    def notify_discord(
        self,
        event_type: str,
        status: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Discordに通知を送信
        
        Parameters
        ----------
        event_type : str
            イベントタイプ
        status : str
            ステータス
        message : str
            メッセージ
        metadata : Optional[Dict[str, Any]]
            メタデータ
        
        Returns
        -------
        bool
            送信成功したかどうか
        """
        if not self.discord_webhook_url:
            return False
        
        if not self._should_notify(status):
            return False
        
        try:
            payload = self._format_discord_message(event_type, status, message, metadata)
            
            response = requests.post(
                self.discord_webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            response.raise_for_status()
            
            logger.info(f"[FactoryNotifier] Discord notification sent: {event_type} - {status}")
            return True
            
        except Exception as e:
            logger.warning(f"[FactoryNotifier] Discord notification failed: {e}")
            return False
    
    def notify(
        self,
        event_type: str,
        status: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, bool]:
        """
        全チャネルに通知を送信
        
        Parameters
        ----------
        event_type : str
            イベントタイプ
        status : str
            ステータス
        message : str
            メッセージ
        metadata : Optional[Dict[str, Any]]
            メタデータ
        
        Returns
        -------
        Dict[str, bool]
            各チャネルの送信結果
        """
        results = {
            "slack": self.notify_slack(event_type, status, message, metadata),
            "discord": self.notify_discord(event_type, status, message, metadata)
        }
        
        return results
    
    # イベント別の通知メソッド
    
    def notify_register(
        self,
        status: str,
        package_name: str,
        version: str,
        target: str = "testpypi",
        execution_time_ms: Optional[float] = None
    ):
        """パッケージ登録通知"""
        message = f"Package registered: {package_name} v{version} to {target}"
        metadata = {
            "package_name": package_name,
            "version": version,
            "target": target
        }
        if execution_time_ms:
            metadata["execution_time_ms"] = round(execution_time_ms, 2)
        
        return self.notify("register", status, message, metadata)
    
    def notify_release(
        self,
        status: str,
        repository: str,
        version: str,
        execution_time_ms: Optional[float] = None
    ):
        """GitHubリリース通知"""
        message = f"GitHub release created: {repository} v{version}"
        metadata = {
            "repository": repository,
            "version": version
        }
        if execution_time_ms:
            metadata["execution_time_ms"] = round(execution_time_ms, 2)
        
        return self.notify("release", status, message, metadata)
    
    def notify_test(
        self,
        status: str,
        package_path: str,
        passed: Optional[int] = None,
        failed: Optional[int] = None,
        execution_time_ms: Optional[float] = None
    ):
        """テスト実行通知"""
        message = f"Tests executed: {package_path}"
        metadata = {
            "package_path": package_path
        }
        if passed is not None:
            metadata["passed"] = passed
        if failed is not None:
            metadata["failed"] = failed
        if execution_time_ms:
            metadata["execution_time_ms"] = round(execution_time_ms, 2)
        
        return self.notify("test", status, message, metadata)
    
    def notify_sell(
        self,
        status: str,
        product_name: str,
        price_tiers: Optional[List[Dict[str, Any]]] = None,
        checkout_link: Optional[str] = None
    ):
        """販売登録通知"""
        message = f"Product registered for sale: {product_name}"
        metadata = {
            "product_name": product_name
        }
        if price_tiers:
            metadata["price_tiers"] = len(price_tiers)
        if checkout_link:
            metadata["checkout_link"] = checkout_link
        
        return self.notify("sell", status, message, metadata)
    
    def notify_sales(
        self,
        status: str,
        total_sales: Optional[float] = None,
        transaction_count: Optional[int] = None,
        period_days: int = 30
    ):
        """売上追跡通知"""
        message = f"Sales tracked: {period_days} days"
        metadata = {
            "period_days": period_days
        }
        if total_sales is not None:
            metadata["total_sales"] = f"${total_sales:.2f}"
        if transaction_count is not None:
            metadata["transaction_count"] = transaction_count
        
        return self.notify("sales", status, message, metadata)
    
    def notify_reinvest(
        self,
        status: str,
        profit: Optional[float] = None,
        reinvest_dev: Optional[float] = None,
        reserve_fund: Optional[float] = None,
        experiment_budget: Optional[float] = None
    ):
        """自動再投資通知"""
        message = "Auto reinvest completed"
        metadata = {}
        if profit is not None:
            metadata["profit"] = f"${profit:.2f}"
        if reinvest_dev is not None:
            metadata["reinvest_dev"] = f"${reinvest_dev:.2f}"
        if reserve_fund is not None:
            metadata["reserve_fund"] = f"${reserve_fund:.2f}"
        if experiment_budget is not None:
            metadata["experiment_budget"] = f"${experiment_budget:.2f}"
        
        return self.notify("reinvest", status, message, metadata)
    
    def notify_weekly_report(self, report_message: str) -> Dict[str, bool]:
        """
        週次経営レポートを通知
        
        Parameters
        ----------
        report_message : str
            レポートメッセージ
        
        Returns
        -------
        Dict[str, bool]
            各チャネルの送信結果
        """
        # Slack形式のメッセージとして送信
        if self.slack_webhook_url:
            try:
                payload = {
                    "text": report_message
                }
                
                response = requests.post(
                    self.slack_webhook_url,
                    data=json.dumps(payload),
                    headers={"Content-Type": "application/json"},
                    timeout=10
                )
                response.raise_for_status()
                
                logger.info("[FactoryNotifier] Weekly report sent to Slack")
                return {"slack": True, "discord": False}
                
            except Exception as e:
                logger.warning(f"[FactoryNotifier] Failed to send weekly report: {e}")
                return {"slack": False, "discord": False}
        
        return {"slack": False, "discord": False}

