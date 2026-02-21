"""
Dummy checkpoint manager utilities used by the PDCA auto-cycle sandbox.

🎯 目的:
DummyCheckpointManager に keep() メソッドを実装。
router 内の checkpoint 呼び出しで落ちないようにする。
"""


class DummyCheckpointManager:
    """
    PDCAサイクル内での途中経過・成果を一時保存するダミークラス。
    現段階では print ログのみを出力し、実際の保存は行わない。
    """

    def __init__(self) -> None:
        self.checkpoints: list[dict[str, str | float]] = []

    def keep(self, response, score) -> None:
        """
        response と score を受け取り、履歴に保存。
        """
        entry = {"response": str(response)[:120], "score": score}
        self.checkpoints.append(entry)
        print(f"[DummyCheckpointManager] Checkpoint kept: score={score}")

    def detect_stall(self) -> bool:
        """
        最新のチェックポイントを比較して停滞を仮検知。
        ダミーではほぼ固定値判定。
        """
        stalled = False
        if len(self.checkpoints) >= 2:
            last = self.checkpoints[-1]["score"]
            prev = self.checkpoints[-2]["score"]
            if abs(last - prev) < 0.001:
                stalled = True
                print("[DummyCheckpointManager] ⚠️  Stall detected (dummy).")
        return stalled

    def explain_state(self, prompt, metadata: dict) -> str:
        """
        現在のチェックポイント状態を要約して返す。
        """
        summary = (
            f"Dummy state explanation: {len(self.checkpoints)} checkpoints, "
            f"last_score={metadata.get('score', 0)}"
        )
        print(f"[DummyCheckpointManager] 🧠 {summary}")
        return summary

    def save(self, path: str | None = None) -> None:
        """
        仮の保存関数。実際には print のみ。
        """
        print(f"[DummyCheckpointManager] 💾 {len(self.checkpoints)} checkpoints saved (dummy).")

    def reset(self) -> None:
        """
        履歴をクリア。
        """
        self.checkpoints.clear()
        print("[DummyCheckpointManager] Reset complete.")


