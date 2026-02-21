"""
start_hub_api.py
Hub APIを起動するスクリプト

使い方:
    python -m no_stall.scripts.start_hub_api

または直接:
    python -m no_stall.hub_api
"""

import sys
import uvicorn
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))


def main():
    """Hub APIを起動"""
    print("=" * 60)
    print("NoStall Hub API 起動中...")
    print("=" * 60)
    print(f"URL: http://127.0.0.1:8100")
    print(f"Root: http://127.0.0.1:8100/")
    print(f"Health Check: http://127.0.0.1:8100/health")
    print(f"Mini List: http://127.0.0.1:8100/api/minis/list")
    print("=" * 60)
    print("停止するには Ctrl+C を押してください")
    print("=" * 60)
    
    try:
        # インポートパスを確認（複数の方法を試す）
        try:
            import no_stall_ai.no_stall.hub_api as hub_api_module
            app = hub_api_module.app
        except ImportError:
            # フォールバック: 直接ファイルパスからインポート
            import importlib.util
            hub_api_path = project_root / "no_stall_ai" / "no_stall" / "hub_api.py"
            if hub_api_path.exists():
                spec = importlib.util.spec_from_file_location("hub_api", hub_api_path)
                hub_api_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(hub_api_module)
                app = hub_api_module.app
            else:
                raise ImportError(f"hub_api.py not found at {hub_api_path}")
        
        print(f"✅ Hub API module loaded successfully")
        print(f"   App: {app.title} v{app.version}")
        
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=8100,
            reload=True,
            log_level="info"
        )
    except ImportError as e:
        print(f"\n❌ インポートエラー: {e}")
        print("   プロジェクト構造を確認してください")
        print(f"   現在のパス: {project_root}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n✅ Hub APIを停止しました")
    except Exception as e:
        print(f"\n❌ Hub APIの起動に失敗しました: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

