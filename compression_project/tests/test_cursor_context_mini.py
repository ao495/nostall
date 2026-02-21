from fastapi.testclient import TestClient

from no_stall_ai.no_stall.minis.cursor_context_mini.cursor_context_mini import app


def test_generate_cursor_prompt():
    client = TestClient(app)
    payload = {
        "goal": "Create summary",
        "context": "User needs help with Stripe setup",
        "action": "Generate polite message",
    }

    response = client.post("/generate", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["goal"] == payload["goal"]
    assert body["context"] == payload["context"]
    assert body["action"] == payload["action"]
    assert "# 目的" in body["cursor_prompt"]
    assert "Create summary" in body["cursor_prompt"]








