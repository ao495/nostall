from __future__ import annotations

"""
transition_tracker.py

Mini 間の遷移 (A -> B) を記録し、
経路ごとの成功率などの統計を管理する軽量トラッカー。

- AggregatorCore から呼び出されることを想定
- 将来的に MetaFluxRouter / TimePolicy からも参照可能
"""

from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import Dict, Any
import json
import math

import pandas as pd


# compression_project/logs/dashboard/transition_scores.json を想定
BASE_PATH = Path(__file__).resolve().parents[3] / "logs" / "dashboard"
TRANSITION_FILE = BASE_PATH / "transition_scores.json"

# どれくらいの速度で「古い経路」を忘却するか（半減期[時間]）
DECAY_HALF_LIFE_HOURS = 6.0


class TransitionTracker:
    def __init__(self) -> None:
        self.data: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"count": 0, "success": 0, "fail": 0}
        )
        BASE_PATH.mkdir(parents=True, exist_ok=True)
        if TRANSITION_FILE.exists():
            self.load()

    def load(self) -> None:
        try:
            raw = json.loads(TRANSITION_FILE.read_text(encoding="utf-8"))
            # defaultdict にマージ
            for k, v in raw.items():
                self.data[k].update(v)
        except Exception:
            # 壊れている場合は捨てて再構築
            self.data = defaultdict(lambda: {"count": 0, "success": 0, "fail": 0})

    def save(self) -> None:
        try:
            TRANSITION_FILE.write_text(
                json.dumps(self.data, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception:
            # 保存失敗は致命的ではないので握りつぶす
            pass

    def record(self, src: str, dst: str, success: bool) -> None:
        """
        A -> B の遷移を 1 件記録。

        Parameters
        ----------
        src : str
            遷移元 Mini 名
        dst : str
            遷移先 Mini 名
        success : bool
            この遷移が「成功」とみなせるかどうか
        """
        if not src or not dst or src == dst:
            return

        key = f"{src}->{dst}"
        rec = self.data[key]
        rec["count"] = int(rec.get("count", 0)) + 1
        if success:
            rec["success"] = int(rec.get("success", 0)) + 1
        else:
            rec["fail"] = int(rec.get("fail", 0)) + 1
        now = datetime.now()
        rec["last_seen"] = now.isoformat(timespec="seconds")

        # 失敗した場合はクールダウン（blocked_until）を更新
        if not success:
            # 現時点の成功率（Decay前の生値に近いもの）を計算
            total = int(rec.get("count", 0) or 0)
            succ_raw = int(rec.get("success", 0) or 0)
            sr_raw = succ_raw / total if total > 0 else 0.0
            cooldown_h = self._calc_cooldown_hours(sr_raw, total)
            blocked_until = now + timedelta(hours=cooldown_h)
            rec["blocked_until"] = blocked_until.isoformat(timespec="seconds")

        self.save()

    def _calc_cooldown_hours(self, sr: float, count: int) -> float:
        """
        成功率と履歴数からクールダウン時間を決める。

        - base: 最低3時間
        - 失敗が多い経路ほど、履歴が多い経路ほどクールダウンを長くする
        """
        base = 3.0  # 最低クールダウン時間 [h]
        # srが0.0に近いほど大きく、countが増えるほど少しずつ増やす
        penalty = (0.5 - sr) * 10.0 * (1.0 + count / 10.0)
        cooldown = max(base, penalty)
        return float(cooldown)

    def get_success_rate(self, src: str, dst: str) -> float:
        """
        A -> B の遷移成功率を返す（0.0〜1.0）。
        データが無い場合や非常に古い場合は中立値 0.5 に近づける。

        Decay付き補正:
            base_rate = success / count
            decay_factor = exp(-ln(2) * 経過時間[h] / HALF_LIFE)
            effective_rate = 0.5 + (base_rate - 0.5) * decay_factor
        """
        key = f"{src}->{dst}"
        rec = self.data.get(key)
        if not rec:
            return 0.5
        count = float(rec.get("count", 0) or 0)
        if count <= 0:
            return 0.5
        success = float(rec.get("success", 0) or 0)
        base_rate = success / count

        now = datetime.now()

        # クールダウン中であれば、「様子見」スコアに抑える
        blocked_until_str = rec.get("blocked_until")
        if blocked_until_str:
            try:
                t_block = datetime.fromisoformat(blocked_until_str)
                if now < t_block:
                    # 残り時間に応じて 0.0〜0.5 の範囲でスコアを抑える
                    remaining_h = (t_block - now).total_seconds() / 3600.0
                    # 元のクールダウン時間を逆算（近似的に使用）
                    # ここでは単純に残り時間を正規化して減衰率とする
                    # 残り時間が長いほどスコアは0に近く、解除直前に0.5へ近づく
                    # 正規化のために最大を DECAY_HALF_LIFE_HOURS とみなす
                    window = max(1.0, DECAY_HALF_LIFE_HOURS)
                    decay = min(1.0, max(0.0, remaining_h / window))
                    rate = max(0.0, 0.5 * (1.0 - decay))
                    return rate
                else:
                    # クールダウン終了: ブロックを解除
                    rec["blocked_until"] = None
            except Exception:
                pass

        # 経過時間にもとづくDecay係数を計算（通常の忘却ロジック）
        last_seen_str = rec.get("last_seen")
        decay_factor = 1.0
        if last_seen_str and DECAY_HALF_LIFE_HOURS > 0:
            try:
                t_last = datetime.fromisoformat(last_seen_str)
                hours = (now - t_last).total_seconds() / 3600.0
                # 半減期ベースの指数減衰：hours==half_life のとき factor=0.5
                decay_factor = math.exp(
                    -math.log(2.0) * hours / float(DECAY_HALF_LIFE_HOURS)
                )
            except Exception:
                decay_factor = 1.0

        # 中立値0.5に向かって緩やかに戻していく
        rate = 0.5 + (base_rate - 0.5) * decay_factor

        # 0〜1 にクリップ
        if rate < 0.0:
            rate = 0.0
        if rate > 1.0:
            rate = 1.0
        return rate

    # 可視化用のヘルパ
    def to_dataframe(self) -> pd.DataFrame:
        """
        現在の遷移統計を pandas.DataFrame として返す。
        success_rate には Decay 適用後の値を使用する。
        """
        rows = []
        for key, rec in self.data.items():
            try:
                src, dst = key.split("->", 1)
            except ValueError:
                continue
            count = int(rec.get("count", 0) or 0)
            success = int(rec.get("success", 0) or 0)
            fail = int(rec.get("fail", 0) or 0)
            last_seen = rec.get("last_seen")
            sr = self.get_success_rate(src, dst)
            rows.append(
                {
                    "src": src,
                    "dst": dst,
                    "count": count,
                    "success_raw": success,
                    "fail_raw": fail,
                    "success_rate": sr,
                    "last_seen": last_seen,
                }
            )
        if not rows:
            return pd.DataFrame(columns=["src", "dst", "count", "success_rate", "last_seen"])
        return pd.DataFrame(rows)



