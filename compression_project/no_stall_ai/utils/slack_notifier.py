import os
import json
import requests


WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")


def notify_slack(message: str) -> None:
    """
    Send a Flux Pro × NoStall branded notification to Slack.
    Falls back gracefully when webhook is not configured.
    """
    if not WEBHOOK_URL:
        print("[SlackNotify] ❌ Webhook URL not configured.")
        return

    color = "#2eb67d" if "✅" in message else "#e01e5a"
    payload = {
        "attachments": [
            {
                "color": color,
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "🚀 Flux Pro × NoStall Update"
                        },
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": message,
                        },
                    },
                ],
            }
        ]
    }

    try:
        response = requests.post(
            WEBHOOK_URL,
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
            timeout=10,
        )
        response.raise_for_status()
        print("✅ Message sent to Slack.")
    except Exception as exc:
        print(f"[SlackNotify] ⚠️ Notification failed: {exc}")


def send_slack_message(message: str) -> None:
    """
    Send a simple text message to Slack via webhook.
    Used by mini_monitor for anomaly and recovery notifications.
    
    Args:
        message: The message text to send (supports Markdown)
    """
    webhook_url = os.getenv("SLACK_WEBHOOK_URL")
    if not webhook_url:
        print("[SlackNotify] ⚠️ SLACK_WEBHOOK_URL が設定されていません。通知をスキップします。")
        return
    
    payload = {
        "text": message
    }
    
    try:
        response = requests.post(
            webhook_url,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
            timeout=10
        )
        if response.status_code == 200:
            print("[SlackNotify] ✅ メッセージを送信しました。")
        else:
            print(f"[SlackNotify] ⚠️ 通知送信失敗: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[SlackNotify] ⚠️ 通知送信エラー: {e}")


if __name__ == "__main__":
    notify_slack("✅ PDCA sandbox notification test.")
