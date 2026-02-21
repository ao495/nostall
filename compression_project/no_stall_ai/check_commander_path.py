#!/usr/bin/env python3
"""
Commander が実際に読み込んでいるファイルのパスを確認するスクリプト
"""
import sys
import inspect
from pathlib import Path

print("=" * 60)
print("Commander ファイルパス確認")
print("=" * 60)
print()

try:
    # commander.py をインポート
    import no_stall_ai.no_stall.commander as commander_module
    
    # 実際に読み込まれているファイルのパス
    file_path = inspect.getfile(commander_module)
    print(f"✅ 読み込まれているファイル:")
    print(f"   {file_path}")
    print()
    
    # ファイルが存在するか確認
    if Path(file_path).exists():
        print(f"✅ ファイルは存在します")
    else:
        print(f"❌ ファイルが存在しません！")
    print()
    
    # app オブジェクトの存在確認
    if hasattr(commander_module, 'app'):
        app = commander_module.app
        print(f"✅ FastAPI app オブジェクトが見つかりました")
        
        # エンドポイントの確認
        routes = [route for route in app.routes]
        print(f"   登録されているルート数: {len(routes)}")
        print()
        
        # /commander/execute_python の存在確認
        execute_python_routes = [
            route for route in routes 
            if hasattr(route, 'path') and '/commander/execute_python' in route.path
        ]
        
        if execute_python_routes:
            print(f"✅ /commander/execute_python エンドポイントが見つかりました:")
            for route in execute_python_routes:
                print(f"   - {route.path} ({route.methods if hasattr(route, 'methods') else 'N/A'})")
        else:
            print(f"❌ /commander/execute_python エンドポイントが見つかりませんでした")
            print()
            print("   登録されている /commander/* エンドポイント:")
            commander_routes = [
                route for route in routes 
                if hasattr(route, 'path') and route.path.startswith('/commander/')
            ]
            for route in commander_routes:
                methods = route.methods if hasattr(route, 'methods') else set()
                print(f"   - {route.path} {methods}")
    else:
        print(f"❌ FastAPI app オブジェクトが見つかりません")
    
    print()
    print("=" * 60)
    
except ImportError as e:
    print(f"❌ インポートエラー: {e}")
    print()
    print("Pythonパス:")
    for path in sys.path:
        print(f"   {path}")
    
except Exception as e:
    print(f"❌ エラー: {e}")
    import traceback
    traceback.print_exc()










