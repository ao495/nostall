"""
log_compressor.py
ログ圧縮ユーティリティ

連続した同じカテゴリのログを1行に圧縮します。
特に navigation ログの連続 cd を圧縮するのに使用します。
"""

import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime, timezone


class LogCompressor:
    """
    ログ圧縮エンジン
    
    連続した同じカテゴリのログを1行に圧縮します。
    """
    
    def __init__(self, compression_window_sec: int = 5):
        """
        Parameters
        ----------
        compression_window_sec : int
            圧縮ウィンドウ（秒）。この時間内の連続ログを圧縮
        """
        self.compression_window_sec = compression_window_sec
    
    def compress_navigation_logs(self, log_file: Path) -> List[Dict[str, Any]]:
        """
        navigation ログを圧縮
        
        Parameters
        ----------
        log_file : Path
            ログファイルのパス
        
        Returns
        -------
        List[Dict[str, Any]]
            圧縮後のログリスト
        """
        if not log_file.exists():
            return []
        
        logs = []
        with log_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    log_entry = json.loads(line)
                    logs.append(log_entry)
                except json.JSONDecodeError:
                    continue
        
        if not logs:
            return []
        
        # 連続した同じパスへの移動を圧縮
        compressed = []
        i = 0
        while i < len(logs):
            current = logs[i]
            current_path = current.get("payload", {}).get("path", "")
            current_time = self._parse_timestamp(current.get("ts_utc", ""))
            
            # 連続する同じパスへの移動を探す
            consecutive_count = 1
            j = i + 1
            while j < len(logs):
                next_log = logs[j]
                next_path = next_log.get("payload", {}).get("path", "")
                next_time = self._parse_timestamp(next_log.get("ts_utc", ""))
                
                # 時間差が圧縮ウィンドウ内で、同じパスの場合
                if (next_path == current_path and 
                    next_time and current_time and
                    (next_time - current_time).total_seconds() < self.compression_window_sec):
                    consecutive_count += 1
                    j += 1
                else:
                    break
            
            # 圧縮されたログエントリを作成
            if consecutive_count > 1:
                compressed_entry = {
                    **current,
                    "payload": {
                        **current.get("payload", {}),
                        "compressed": True,
                        "consecutive_count": consecutive_count
                    }
                }
                compressed.append(compressed_entry)
            else:
                compressed.append(current)
            
            i = j
        
        return compressed
    
    def _parse_timestamp(self, ts_str: str) -> Optional[datetime]:
        """
        タイムスタンプ文字列をパース
        
        Parameters
        ----------
        ts_str : str
            タイムスタンプ文字列（ISO形式）
        
        Returns
        -------
        Optional[datetime]
            パースされたdatetime、失敗時はNone
        """
        try:
            # ISO形式のタイムスタンプをパース
            if ts_str.endswith("Z"):
                ts_str = ts_str[:-1] + "+00:00"
            return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        except Exception:
            return None
    
    def compress_and_save(self, log_file: Path, output_file: Optional[Path] = None):
        """
        ログを圧縮して保存
        
        Parameters
        ----------
        log_file : Path
            入力ログファイル
        output_file : Path, optional
            出力ファイル。Noneの場合は入力ファイルを上書き
        """
        compressed = self.compress_navigation_logs(log_file)
        
        if output_file is None:
            output_file = log_file
        
        # 圧縮されたログを保存
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with output_file.open("w", encoding="utf-8") as f:
            for entry in compressed:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def compress_daily_logs(logs_dir: Path, date_str: Optional[str] = None):
    """
    日次ログを圧縮
    
    Parameters
    ----------
    logs_dir : Path
        ログディレクトリ
    date_str : str, optional
        日付文字列（YYYYMMDD）。Noneの場合は今日
    """
    if date_str is None:
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
    
    compressor = LogCompressor()
    
    # navigation ログを圧縮
    nav_file = logs_dir / "navigation" / f"{date_str}.jsonl"
    if nav_file.exists():
        compressor.compress_and_save(nav_file)


if __name__ == "__main__":
    from pathlib import Path
    import sys
    
    if len(sys.argv) > 1:
        logs_dir = Path(sys.argv[1])
        date_str = sys.argv[2] if len(sys.argv) > 2 else None
        compress_daily_logs(logs_dir, date_str)
        print(f"[OK] Logs compressed: {logs_dir}")











