#!/usr/bin/env python
"""
nostall_boot.py
NoStall BootLoader エントリーポイント

NoStall OS の起動管理システム
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from no_stall.boot import BootFlowMini


def main():
    """メイン関数"""
    try:
        boot = BootFlowMini()
        boot.run()
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Boot failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()




