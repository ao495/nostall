"""
webhook_notifier.py
Webhook通知機能 - テスト結果をSlack/Discord等に送信
"""
import httpx
from typing import Dict, Any, Optional
from datetime import datetime


class WebhookNotifier:
    """Webhook通知"""
    
    def __init__(self):
        self.timeout = 10.0
    
    async def send(self, report: Dict[str, Any], webhook_url: str) -> bool:
        """
        テスト結果をWebhookに送信
        
        Parameters
        ----------
        report : Dict[str, Any]
            テスト結果レポート
        webhook_url : str
            Webhook URL
            
        Returns
        -------
        bool
            送信成功したかどうか
        """
        try:
            # Slack形式のペイロード
            payload = self._format_slack_payload(report)
            
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(webhook_url, json=payload)
                return resp.status_code == 200
        except Exception as e:
            print(f"[Webhook] Failed to send notification: {e}")
            return False
    
    def _format_slack_payload(self, report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Slack形式のペイロードに変換
        
        Parameters
        ----------
        report : Dict[str, Any]
            テスト結果レポート
            
        Returns
        -------
        Dict[str, Any]
            Slack形式のペイロード
        """
        status = report.get("status", "unknown")
        status_emoji = {
            "ok": "✅",
            "warning": "⚠️",
            "error": "❌"
        }.get(status, "❓")
        
        # テキスト形式のメッセージ
        text = f"{status_emoji} NoStall SelfTest Report\n"
        text += f"Status: {status}\n"
        text += f"Commander: {report.get('commander', 'unknown')}\n"
        text += f"Hub: {report.get('hub', 'unknown')}\n"
        text += f"Clarify Minis: {report.get('clarify', {}).get('ok', 0)} OK, {report.get('clarify', {}).get('fail', 0)} Failed\n"
        text += f"Commit Minis: {report.get('commit', {}).get('ok', 0)} OK, {report.get('commit', {}).get('fail', 0)} Failed\n"
        
        if report.get("drift_score") is not None:
            text += f"Drift Score: {report.get('drift_score'):.3f}\n"
        
        if report.get("warnings"):
            text += f"Warnings: {', '.join(report['warnings'][:5])}\n"
        
        if report.get("errors"):
            text += f"Errors: {', '.join(report['errors'][:5])}\n"
        
        text += f"Timestamp: {report.get('timestamp', datetime.now().isoformat())}"
        
        return {
            "text": text,
            "title": "NoStall SelfTest Report",
            "status": status,
            "issues": report.get("warnings", []) + report.get("errors", []),
            "minis": {
                "clarify": report.get("clarify", {}),
                "commit": report.get("commit", {})
            },
            "timestamp": report.get("timestamp", datetime.now().isoformat())
        }
    
    def _format_discord_payload(self, report: Dict[str, Any]) -> Dict[str, Any]:
        """
        Discord形式のペイロードに変換
        
        Parameters
        ----------
        report : Dict[str, Any]
            テスト結果レポート
            
        Returns
        -------
        Dict[str, Any]
            Discord形式のペイロード
        """
        status = report.get("status", "unknown")
        color = {
            "ok": 0x00ff00,  # Green
            "warning": 0xffff00,  # Yellow
            "error": 0xff0000  # Red
        }.get(status, 0x808080)  # Gray
        
        return {
            "embeds": [{
                "title": "NoStall SelfTest Report",
                "color": color,
                "fields": [
                    {"name": "Status", "value": status, "inline": True},
                    {"name": "Commander", "value": report.get("commander", "unknown"), "inline": True},
                    {"name": "Hub", "value": report.get("hub", "unknown"), "inline": True},
                    {"name": "Clarify Minis", "value": f"{report.get('clarify', {}).get('ok', 0)} OK, {report.get('clarify', {}).get('fail', 0)} Failed", "inline": True},
                    {"name": "Commit Minis", "value": f"{report.get('commit', {}).get('ok', 0)} OK, {report.get('commit', {}).get('fail', 0)} Failed", "inline": True},
                ],
                "timestamp": report.get("timestamp", datetime.now().isoformat())
            }]
        }














