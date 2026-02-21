import requests
import json

# TEST 1: Continue チャット
prompt = 'write hello world in python'
print('=== TEST 1: Continue Chat (via NoStall API) ===')
print(f'Prompt: {prompt}')
print()

response = requests.post(
    'http://127.0.0.1:8000/v1/nostall/query',
    json={
        'input': prompt,
        'model': 'qwen2.5-coder:1.5b-instruct',
        'mode': 'code'
    }
)

data = response.json()
print('Status:', data['status'])
print('Model:', data['model'])
print('Latency:', f"{data['meta'].get('latency_ms', 0):.1f}ms")
print('Drift:', f"{data['meta'].get('drift', 0):.2f}")
print('Cached:', data['meta'].get('cached', False))
print()
print('Output (first 150 chars):')
print(data['output'][:150] + '...')
print()

# TEST 2: キャッシュテスト（同じプロンプト再実行）
print('\n=== TEST 2: Cache Test (same prompt) ===')
response2 = requests.post(
    'http://127.0.0.1:8000/v1/nostall/query',
    json={
        'input': prompt,
        'model': 'qwen2.5-coder:1.5b-instruct',
        'mode': 'code'
    }
)

data2 = response2.json()
print('Status:', data2['status'])
print('Cached:', data2['meta'].get('cached', False))
print('Latency:', f"{data2['meta'].get('latency_ms', 0):.1f}ms (should be ~10ms if cached)")
print()

# TEST 3: 別モード（analyze）
print('\n=== TEST 3: Different Mode (analyze) ===')
prompt3 = 'explain this algorithm: binary search'
response3 = requests.post(
    'http://127.0.0.1:8000/v1/nostall/query',
    json={
        'input': prompt3,
        'model': 'qwen2.5-coder:1.5b-instruct',
        'mode': 'analyze'
    }
)

data3 = response3.json()
print('Status:', data3['status'])
print('Mode: analyze')
print('Latency:', f"{data3['meta'].get('latency_ms', 0):.1f}ms")
print('Drift:', f"{data3['meta'].get('drift', 0):.2f}")
print('Output (first 100 chars):')
print(data3['output'][:100] + '...')
print()
print('✅ All tests completed!')
