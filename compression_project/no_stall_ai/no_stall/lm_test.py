import json
import urllib.request

url = "http://localhost:1234/v1/chat/completions"

payload = {
    "model": "phi-2",
    "messages": [{"role": "user", "content": "ローカル接続テストです。あなたは誰？"}],
    "temperature": 0.2,
    "stop": []
}

body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
req = urllib.request.Request(url, data=body, method="POST", headers={
    "Content-Type": "application/json",
    "Authorization": "Bearer lm-studio"
})

with urllib.request.urlopen(req) as res:
    print(res.read().decode("utf-8"))
