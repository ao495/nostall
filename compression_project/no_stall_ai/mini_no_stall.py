"""
mini_no_stall.py

High-Function Mini Agent v1.0 for NoStall Pro

生存監視 + 変動検知 + 異常予測 + AI通信サブノードとして動作する
小型 AI モニタリング・エージェント
"""

import json
import time
import statistics
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional


class MiniAgent:
    """
    High-Function Mini Agent
    
    Heartbeat送信、変動検知、異常予測、AI間通信機能を提供
    """
    
    def __init__(self):
        """MiniAgent の初期化"""
        script_dir = Path(__file__).resolve().parent
        
        # ファイルパス設定
        self.logs_dir = script_dir / "mini_logs"
        self.mail_dir = script_dir / "mini_mail"
        
        self.status_path = self.logs_dir / "mini_status.json"
        self.prev_status_path = self.logs_dir / "mini_status_prev.json"
        self.variance_path = self.logs_dir / "mini_variance.json"
        self.anomaly_path = self.logs_dir / "mini_anomaly.json"
        self.mail_out = self.mail_dir / "mini_outbox.json"
        self.mail_in = self.mail_dir / "daemon_inbox.json"
        
        # 起動時刻
        self.boot_time = datetime.now(timezone.utc)
        
        # ディレクトリ作成
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.mail_dir.mkdir(parents=True, exist_ok=True)
        
        # 初期ファイル作成
        self._ensure_initial_files()
        
        # 過去ログ履歴（最大10件）
        self.history: List[Dict[str, Any]] = []
        self._load_history()
    
    def _ensure_initial_files(self) -> None:
        """必要なファイルが存在しない場合、初期ファイルを作成"""
        try:
            if not self.status_path.exists():
                initial_status = {
                    "status": "active",
                    "timestamp": self.boot_time.isoformat(),
                    "uptime": 0,
                    "delay_sec": 0
                }
                self._write_json(self.status_path, initial_status)
            
            if not self.prev_status_path.exists():
                self._write_json(self.prev_status_path, {})
            
            if not self.variance_path.exists():
                self._write_json(self.variance_path, {})
            
            if not self.anomaly_path.exists():
                self._write_json(self.anomaly_path, {"anomaly_score": 0.0, "level": "normal"})
            
            if not self.mail_out.exists():
                self._write_json(self.mail_out, {"messages": []})
            
            if not self.mail_in.exists():
                self._write_json(self.mail_in, {"messages": []})
        except Exception as e:
            print(f"[MiniAgent] ⚠️ 初期ファイル作成エラー: {e}")
    
    def _write_json(self, path: Path, data: Dict[str, Any]) -> None:
        """JSONファイルを安全に書き込む"""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(data, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
        except Exception as e:
            print(f"[MiniAgent] ⚠️ JSON書き込みエラー ({path}): {e}")
    
    def _read_json(self, path: Path) -> Dict[str, Any]:
        """JSONファイルを安全に読み込む"""
        try:
            if not path.exists():
                return {}
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[MiniAgent] ⚠️ JSON読み込みエラー ({path}): {e}")
            return {}
    
    def _load_history(self) -> None:
        """過去のステータス履歴を読み込む（最大10件）"""
        try:
            # 現在のステータスを読み込み
            current = self._read_json(self.status_path)
            if current:
                self.history.append(current)
            
            # 過去のステータスを読み込み
            prev = self._read_json(self.prev_status_path)
            if prev:
                # prev_status は単一のステータスまたは履歴の可能性がある
                if isinstance(prev, dict) and "timestamp" in prev:
                    self.history.append(prev)
                elif isinstance(prev, list):
                    self.history.extend(prev[:9])  # 最大9件追加
            
            # 履歴を時系列でソートし、最新10件を保持
            self.history.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
            self.history = self.history[:10]
        except Exception as e:
            print(f"[MiniAgent] ⚠️ 履歴読み込みエラー: {e}")
            self.history = []
    
    def load_prev(self) -> Dict[str, Any]:
        """前回のステータスを読み込む"""
        return self._read_json(self.prev_status_path)
    
    def update_status(self) -> None:
        """mini_status.json を更新（Heartbeat送信）"""
        try:
            # 前回のステータスを保存
            prev_status = self._read_json(self.status_path)
            if prev_status:
                self._write_json(self.prev_status_path, prev_status)
            
            # 現在時刻と稼働時間を計算
            now = datetime.now(timezone.utc)
            uptime_seconds = int((now - self.boot_time).total_seconds())
            
            # 前回のheartbeatからの遅延を計算
            delay_sec = 0.0
            if prev_status and "timestamp" in prev_status:
                try:
                    prev_time = datetime.fromisoformat(
                        prev_status["timestamp"].replace("Z", "+00:00")
                    )
                    delay_sec = (now - prev_time).total_seconds()
                except Exception:
                    delay_sec = 0.0
            
            # 新しいステータスを作成
            new_status = {
                "status": "active",
                "timestamp": now.isoformat(),
                "last_heartbeat": now.isoformat(),
                "uptime": uptime_seconds,
                "uptime_seconds": uptime_seconds,
                "delay_sec": round(delay_sec, 2),
                "source": "MiniAgent"
            }
            
            # ステータスを保存
            self._write_json(self.status_path, new_status)
            
            # 履歴に追加
            self.history.insert(0, new_status)
            self.history = self.history[:10]
            
        except Exception as e:
            print(f"[MiniAgent] ⚠️ ステータス更新エラー: {e}")
    
    def compute_variance(self) -> Dict[str, Any]:
        """過去10ログから変動を分析"""
        try:
            if len(self.history) < 2:
                return {
                    "delay_std": 0.0,
                    "uptime_growth": 0.0,
                    "status_stability": 1.0
                }
            
            # delay_sec の標準偏差を計算
            delays = []
            for entry in self.history:
                delay = entry.get("delay_sec", 0.0)
                if isinstance(delay, (int, float)):
                    delays.append(float(delay))
            
            delay_std = statistics.stdev(delays) if len(delays) >= 2 else 0.0
            
            # uptime の上昇率を計算
            uptimes = []
            for entry in self.history:
                uptime = entry.get("uptime", entry.get("uptime_seconds", 0))
                if isinstance(uptime, (int, float)):
                    uptimes.append(float(uptime))
            
            uptime_growth = 0.0
            if len(uptimes) >= 2:
                # 最新と最古の差分から成長率を計算
                growth = uptimes[0] - uptimes[-1]
                if uptimes[-1] > 0:
                    uptime_growth = growth / uptimes[-1]
                else:
                    uptime_growth = 0.01 if growth > 0 else 0.0
            
            # ステータスの安定性を計算
            statuses = [entry.get("status", "unknown") for entry in self.history]
            if statuses:
                most_common = max(set(statuses), key=statuses.count)
                status_stability = statuses.count(most_common) / len(statuses)
            else:
                status_stability = 1.0
            
            variance_data = {
                "delay_std": round(delay_std, 2),
                "uptime_growth": round(uptime_growth, 4),
                "status_stability": round(status_stability, 2)
            }
            
            # ファイルに保存
            self._write_json(self.variance_path, variance_data)
            
            return variance_data
            
        except Exception as e:
            print(f"[MiniAgent] ⚠️ 変動計算エラー: {e}")
            return {
                "delay_std": 0.0,
                "uptime_growth": 0.0,
                "status_stability": 1.0
            }
    
    def compute_anomaly_score(self) -> float:
        """異常スコアを計算（0〜1）"""
        try:
            current = self._read_json(self.status_path)
            variance = self._read_json(self.variance_path)
            
            score = 0.0
            
            # delay_sec > 30 → +0.4
            delay_sec = current.get("delay_sec", 0.0)
            if isinstance(delay_sec, (int, float)) and delay_sec > 30:
                score += 0.4
            
            # uptime が減少 → +0.3
            uptime_growth = variance.get("uptime_growth", 0.0)
            if isinstance(uptime_growth, (int, float)) and uptime_growth < 0:
                score += 0.3
            
            # timestamp が逆転または静止 → +0.5
            if current.get("timestamp"):
                try:
                    current_time = datetime.fromisoformat(
                        current["timestamp"].replace("Z", "+00:00")
                    )
                    now = datetime.now(timezone.utc)
                    time_diff = (now - current_time).total_seconds()
                    
                    # 5秒以上更新されていない場合は静止とみなす
                    if time_diff > 5:
                        score += 0.5
                except Exception:
                    score += 0.5
            
            # variance delay_std > 2.0 → +0.3
            delay_std = variance.get("delay_std", 0.0)
            if isinstance(delay_std, (int, float)) and delay_std > 2.0:
                score += 0.3
            
            # status_stability < 0.4 → +0.2
            status_stability = variance.get("status_stability", 1.0)
            if isinstance(status_stability, (int, float)) and status_stability < 0.4:
                score += 0.2
            
            # スコアを0〜1の範囲に制限
            score = min(1.0, max(0.0, score))
            
            # 異常レベルを判定
            if score >= 0.6:
                level = "warning"
            elif score >= 0.3:
                level = "caution"
            else:
                level = "normal"
            
            # ファイルに保存
            anomaly_data = {
                "anomaly_score": round(score, 3),
                "level": level,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            self._write_json(self.anomaly_path, anomaly_data)
            
            return score
            
        except Exception as e:
            print(f"[MiniAgent] ⚠️ 異常スコア計算エラー: {e}")
            return 0.0
    
    def write_mailbox(self, score: float) -> None:
        """mini_outbox.json に通知を書き込む"""
        try:
            current = self._read_json(self.status_path)
            variance = self._read_json(self.variance_path)
            anomaly = self._read_json(self.anomaly_path)
            
            # メールボックスを読み込み
            outbox = self._read_json(self.mail_out)
            if "messages" not in outbox:
                outbox["messages"] = []
            
            # 異常スコアが0.6以上の場合のみ通知
            if score >= 0.6:
                message = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "type": "anomaly_detected",
                    "score": round(score, 3),
                    "level": anomaly.get("level", "warning"),
                    "status": current.get("status", "unknown"),
                    "delay_sec": current.get("delay_sec", 0.0),
                    "variance": variance,
                    "message": f"異常検知: スコア {score:.3f}"
                }
                
                # メッセージを追加（最大10件）
                outbox["messages"].insert(0, message)
                outbox["messages"] = outbox["messages"][:10]
                
                # ファイルに保存
                self._write_json(self.mail_out, outbox)
            
        except Exception as e:
            print(f"[MiniAgent] ⚠️ メールボックス書き込みエラー: {e}")


def heartbeat_loop() -> None:
    """Heartbeatループ（5秒ごと）"""
    agent = MiniAgent()
    
    print("[MiniAgent] 🩺 Mini Agent を起動しました")
    print(f"[MiniAgent] ログディレクトリ: {agent.logs_dir}")
    print(f"[MiniAgent] メールディレクトリ: {agent.mail_dir}")
    
    while True:
        try:
            # ステータス更新
            agent.update_status()
            
            # 変動検知
            variance = agent.compute_variance()
            
            # 異常スコア計算
            score = agent.compute_anomaly_score()
            
            # メールボックス書き込み
            agent.write_mailbox(score)
            
            # 5秒待機
            time.sleep(5)
            
        except KeyboardInterrupt:
            print("\n[MiniAgent] 🛑 Mini Agent を停止します")
            break
        except Exception as e:
            print(f"[MiniAgent] ⚠️ ループエラー: {e}")
            time.sleep(5)  # エラー時も5秒待機して継続


if __name__ == "__main__":
    heartbeat_loop()
