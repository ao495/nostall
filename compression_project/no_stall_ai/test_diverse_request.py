"""多様性注入のテストスクリプト"""
import json
from collect_pdca_logs import generate_diverse_request

print("サンプルリクエスト（10種類）:")
for i in range(10):
    req = generate_diverse_request("clarify", "test_pdca_clarify", i)
    print(f"{i+1}. {json.dumps(req, ensure_ascii=False, indent=2)}")
    print()



