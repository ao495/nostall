import requests, json
url='http://127.0.0.1:8000/v1/chat/completions'
payload={'model':'nostall','messages':[{'role':'user','content':'並列推論テスト: こんにちは'}], 'max_tokens':128}
try:
    r = requests.post(url, json=payload, timeout=60)
    print('HTTP', r.status_code)
    try:
        print(json.dumps(r.json(), ensure_ascii=False))
    except Exception:
        print(r.text)
except Exception as e:
    print('request failed:', e)
