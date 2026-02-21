"""
ログ蓄積処理の完了状態を確認するスクリプト
"""
from pathlib import Path
import time
import json
import sys

def check_log_status():
    """ログ蓄積処理の状態を確認"""
    done_flag = Path("logs/_last_run_done.flag")
    heartbeat = Path("logs/_heartbeat.txt")
    
    print("="*60)
    print("[状態確認] ログ蓄積処理の状態")
    print("="*60)
    
    # 完了フラグの確認
    if done_flag.exists():
        content = done_flag.read_text(encoding="utf-8")
        lines = content.strip().split("\n")
        completed_at = None
        execution_count = None
        
        for line in lines:
            if line.startswith("completed_at:"):
                completed_at = float(line.split(":")[1].strip())
            elif line.startswith("execution_count:"):
                execution_count = int(line.split(":")[1].strip())
        
        elapsed = time.time() - completed_at if completed_at else 0
        elapsed_min = elapsed / 60
        
        sys.stdout.buffer.write(f"[完了] 処理は正常に完了しています\n".encode('utf-8'))
        sys.stdout.buffer.flush()
        print(f"   完了時刻: {time.ctime(completed_at) if completed_at else 'N/A'}")
        print(f"   経過時間: {elapsed_min:.1f}分前")
        print(f"   Executionログ数: {execution_count}")
        print()
    else:
        print("[未完了] 完了フラグが見つかりません")
        print("   処理が完了していないか、まだ実行されていません")
        print()
    
    # Heartbeatの確認
    if heartbeat.exists():
        content = heartbeat.read_text(encoding="utf-8")
        lines = content.strip().split("\n")
        last_update = None
        
        for line in lines:
            if line.startswith("started:"):
                last_update = float(line.split(":")[1].strip())
                break
            elif not line.startswith("progress:") and line.strip() and line.replace(".", "").isdigit():
                last_update = float(line.strip())
                break
        
        if last_update:
            elapsed = time.time() - last_update
            if elapsed < 60:
                print(f"[実行中] 処理が実行中です（{elapsed:.0f}秒前更新）")
            elif elapsed < 300:
                print(f"[実行中] 処理が実行中です（{elapsed/60:.1f}分前更新）")
            else:
                print(f"[停止] 処理が停止している可能性があります（{elapsed/60:.1f}分前更新）")
            print()
        else:
            print("[不明] Heartbeatファイルは存在しますが、時刻情報が読み取れません")
            print()
    else:
        if not done_flag.exists():
            print("[待機中] 処理は実行されていません")
            print()
    
    # 実際のログ数を確認
    execution_log = Path("logs/pdca/execution.jsonl")
    if execution_log.exists():
        try:
            lines = execution_log.read_text(encoding="utf-8").strip().split("\n")
            actual_count = len([l for l in lines if l.strip()])
            print(f"[実ログ数] Executionログ: {actual_count}件")
            
            if done_flag.exists():
                content = done_flag.read_text(encoding="utf-8")
                flag_count = None
                for line in content.strip().split("\n"):
                    if line.startswith("execution_count:"):
                        flag_count = int(line.split(":")[1].strip())
                        break
                
                if flag_count and flag_count == actual_count:
                    print(f"   [OK] フラグの件数と一致しています")
                elif flag_count:
                    print(f"   [警告] フラグの件数({flag_count})と実ログ数({actual_count})が異なります")
        except Exception as e:
            print(f"   [警告] ログ読み取りエラー: {e}")
    
    print("="*60)

if __name__ == "__main__":
    check_log_status()

