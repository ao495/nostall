"""Minimal Flask UI for enqueueing NoStall tasks."""
from __future__ import annotations

import html
import json
import time
from datetime import datetime
from pathlib import Path
from string import Template
from typing import Any, Dict, List, Optional, Tuple

from flask import Flask, Request, Response, request


BASE_DIR = Path("C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os")
INPUT_DIR = BASE_DIR / "input_queue"
OUTPUT_DIR = BASE_DIR / "output_queue"
PROCESSED_DIR = BASE_DIR / "processed"
PORT = 5005

HTML_TEMPLATE = """<!doctype html>
<html lang="ja">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>NoStall UI</title>
    <style>
      body { font-family: Arial, sans-serif; margin: 24px; }
      textarea { width: 100%; max-width: 900px; height: 200px; }
      .btn { margin-top: 12px; padding: 8px 16px; }
      .msg { margin-top: 16px; padding: 10px 12px; background: #f1f1f1; }
      .err { background: #ffe5e5; }
      .link { margin-top: 16px; }
    </style>
  </head>
  <body>
    <h1>NoStall 入力</h1>
    <form method="post">
      <textarea name="text" placeholder="ここに自然文を入力してください。">$text</textarea>
      <br />
      <button class="btn" type="submit">送信</button>
    </form>
    $message_block
    <div class="link"><a href="/history">最新10件を見る</a></div>
  </body>
</html>
"""

HISTORY_TEMPLATE = """<!doctype html>
<html lang="ja">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>NoStall 履歴</title>
    <style>
      body { font-family: Arial, sans-serif; margin: 24px; }
      table { border-collapse: collapse; width: 100%; max-width: 1000px; }
      th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
      th { background: #f5f5f5; }
      .meta { margin-bottom: 16px; }
    </style>
  </head>
  <body>
    <h1>NoStall 最新結果一覧</h1>
    <div class="meta"><a href="/">入力画面へ戻る</a></div>
    <table>
      <thead>
        <tr>
          <th>id</th>
          <th>status</th>
          <th>text</th>
          <th>detail</th>
        </tr>
      </thead>
      <tbody>
        $rows
      </tbody>
    </table>
  </body>
</html>
"""

DETAIL_TEMPLATE = """<!doctype html>
<html lang="ja">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>NoStall 詳細</title>
    <style>
      body { font-family: Arial, sans-serif; margin: 24px; }
      pre { background: #f5f5f5; padding: 12px; white-space: pre-wrap; }
    </style>
  </head>
  <body>
    <h1>NoStall 詳細</h1>
    <div><a href="/history">履歴へ戻る</a></div>
    <h3>id: $task_id</h3>
    $body
  </body>
</html>
"""

REDIRECT_TEMPLATE = """<!doctype html>
<html lang="ja">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <meta http-equiv="refresh" content="1; url=/detail/$task_id" />
    <title>NoStall 登録完了</title>
    <style>
      body { font-family: Arial, sans-serif; margin: 24px; }
      .msg { margin-top: 16px; padding: 10px 12px; background: #f1f1f1; }
    </style>
  </head>
  <body>
    <h1>NoStall 入力</h1>
    <div class="msg">タスクを登録しました。結果ページへ移動します…</div>
    <div><a href="/detail/$task_id">すぐに結果ページへ</a></div>
  </body>
</html>
"""


def ensure_directories() -> None:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


def generate_task_id() -> str:
    return str(int(time.time() * 1000))


def write_task_file(task_id: str, text: str) -> Path:
    ensure_directories()
    path = INPUT_DIR / f"task_{task_id}.json"
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    payload = {"id": task_id, "text": text}
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(path)
    return path


def render_page(text: str = "", message: Optional[str] = None, is_error: bool = False) -> str:
    if message:
        css = "msg err" if is_error else "msg"
        message_block = f'<div class="{css}">{html.escape(message)}</div>'
    else:
        message_block = ""
    return Template(HTML_TEMPLATE).safe_substitute(text=html.escape(text), message_block=message_block)


def summarize_text(text: str, limit: int = 20) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "…"


def safe_load_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def parse_sort_key(data: Dict[str, Any], path: Path) -> float:
    completed_at = data.get("completed_at") or data.get("completedAt")
    if isinstance(completed_at, str) and completed_at:
        try:
            fixed = completed_at.replace("Z", "+00:00")
            return datetime.fromisoformat(fixed).timestamp()
        except Exception:
            pass
    raw_id = data.get("id") or data.get("request_id")
    if isinstance(raw_id, (int, float)):
        return float(raw_id)
    if isinstance(raw_id, str) and raw_id.isdigit():
        return float(raw_id)
    try:
        return path.stat().st_mtime
    except Exception:
        return 0.0


def load_recent_history(limit: int = 10) -> List[Dict[str, Any]]:
    items: List[Tuple[float, Dict[str, Any]]] = []
    for path in OUTPUT_DIR.glob("*.json"):
        data = safe_load_json(path)
        if not data:
            continue
        sort_key = parse_sort_key(data, path)
        data["_sort_key"] = sort_key
        data["_path"] = path
        items.append((sort_key, data))
    items.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in items[:limit]]


def render_history_page() -> str:
    rows = []
    for data in load_recent_history(limit=10):
        task_id = str(data.get("id") or data.get("request_id") or "")
        status = str(data.get("status") or "")
        text = str(data.get("text") or "")
        summary = summarize_text(text, limit=20)
        rows.append(
            "<tr>"
            f"<td>{html.escape(task_id)}</td>"
            f"<td>{html.escape(status)}</td>"
            f"<td>{html.escape(summary)}</td>"
            f'<td><a href="/detail/{html.escape(task_id)}">詳細</a></td>'
            "</tr>"
        )
    if not rows:
        rows.append('<tr><td colspan="4">履歴がありません。</td></tr>')
    return Template(HISTORY_TEMPLATE).safe_substitute(rows="".join(rows))


def render_detail_page(task_id: str) -> str:
    path = OUTPUT_DIR / f"task_{task_id}_out.json"
    data = safe_load_json(path)
    if not data:
        body = "<div>データが見つからないか、破損しています。</div>"
        return Template(DETAIL_TEMPLATE).safe_substitute(task_id=html.escape(task_id), body=body)
    pretty = json.dumps(data, ensure_ascii=False, indent=2)
    body = f"<pre>{html.escape(pretty)}</pre>"
    return Template(DETAIL_TEMPLATE).safe_substitute(task_id=html.escape(task_id), body=body)


def render_redirect_page(task_id: str) -> str:
    return Template(REDIRECT_TEMPLATE).safe_substitute(task_id=html.escape(task_id))


app = Flask(__name__)


@app.get("/")
def index_get() -> Response:
    return Response(render_page(), mimetype="text/html")


@app.post("/")
def index_post() -> Response:
    try:
        text = (request.form.get("text") or "").strip()
        if not text:
            return Response(render_page(text="", message="入力が空です。", is_error=True), mimetype="text/html")
        task_id = generate_task_id()
        write_task_file(task_id, text)
        return Response(render_redirect_page(task_id), mimetype="text/html")
    except Exception as exc:
        return Response(
            render_page(text=request.form.get("text") or "", message=f"エラー: {exc}", is_error=True),
            mimetype="text/html",
        )


@app.get("/history")
def history_get() -> Response:
    try:
        return Response(render_history_page(), mimetype="text/html")
    except Exception as exc:
        return Response(render_page(message=f"エラー: {exc}", is_error=True), mimetype="text/html")


@app.get("/detail/<task_id>")
def detail_get(task_id: str) -> Response:
    try:
        return Response(render_detail_page(task_id), mimetype="text/html")
    except Exception as exc:
        return Response(render_page(message=f"エラー: {exc}", is_error=True), mimetype="text/html")


def main() -> None:
    ensure_directories()
    try:
        app.run(
            host="0.0.0.0",
            port=PORT,
            debug=False,
            use_reloader=False,
            allow_unsafe_werkzeug=True,
        )
    except TypeError:
        app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
