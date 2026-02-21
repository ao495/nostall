import requests
import json
import time

print('=== TEST 4: Parallel Inference (3 models) ===')
print()

prompt = 'write hello world in python'
models = [
    'qwen2.5-coder:1.5b-instruct',
    'llama3.2:1b-instruct',
    'deepseek-coder:1.3b-instruct',
]

print(f'Prompt: {prompt}')
print(f'Mode: code')
print(f'Models: {len(models)}')
print()

# 並列実行（シーケンシャルでシミュレート）
results = []
start_time = time.monotonic()

for idx, model in enumerate(models, 1):
    print(f'[{idx}/3] {model}...', end=' ', flush=True)
    model_start = time.monotonic()
    
    try:
        response = requests.post(
            'http://127.0.0.1:8000/v1/nostall/query',
            json={
                'input': prompt,
                'model': model,
                'mode': 'code',
                'timeout_seconds': 60
            },
            timeout=120
        )
        
        data = response.json()
        latency = data['meta'].get('latency_ms', 0)
        
        results.append({
            'model': model,
            'status': data['status'],
            'latency_ms': latency,
            'drift': data['meta'].get('drift', 0),
            'output_len': len(data['output']),
            'actual_time': (time.monotonic() - model_start) * 1000,
        })
        
        print(f'✅ {latency:.0f}ms')
    
    except Exception as e:
        print(f'❌ Error: {str(e)}')
        results.append({
            'model': model,
            'status': 'error',
            'error': str(e),
        })

total_time = (time.monotonic() - start_time) * 1000

print()
print('=== Results ===')
print()

for r in results:
    if r['status'] == 'completed':
        print(f"Model: {r['model'].split(':')[0]:<20}")
        print(f"  Status: {r['status']}")
        print(f"  Latency: {r['latency_ms']:.0f}ms")
        print(f"  Drift: {r['drift']:.2f}")
        print(f"  Output Length: {r['output_len']} chars")
        print()
    else:
        print(f"Model: {r['model'].split(':')[0]:<20}")
        print(f"  Status: {r['status']}")
        print(f"  Error: {r.get('error', 'Unknown')}")
        print()

print(f"Total Time: {total_time:.0f}ms")
print()

# メタポリシー分析
successful = [r for r in results if r['status'] == 'completed']
if successful:
    best_drift = min(successful, key=lambda r: r['drift'])
    print(f"Best by Drift: {best_drift['model'].split(':')[0]} (drift={best_drift['drift']:.2f})")
    print()

print('✅ Parallel test completed!')
