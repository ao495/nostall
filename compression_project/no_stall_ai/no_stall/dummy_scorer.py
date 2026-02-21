"""
Dummy scorer utilities used by the PDCA auto-cycle sandbox.

🎯 目的:
DummyScorer に score() メソッドを実装し、
auto_pdca.py の run_cycle が完走するようにする。
"""


class DummyScorer:
    """
    PDCAループ評価用の仮スコアラー。
    response の長さやキーワードを元に
    簡易スコアを返す。
    """

    def __init__(self):
        self.last_score = 0.0
        self._last_metrics: dict[str, float] = {}

    def reset(self) -> None:
        """Reset cached score and metrics."""
        self.last_score = 0.0
        self._last_metrics = {}
        print("[DummyScorer] reset() called")

    def score(self, response) -> float:
        """
        responseを評価して0.0〜1.0のスコアを返す。
        文字列・辞書どちらでも安全に処理する。
        例外が発生しても必ず0.0以上の値を返す。
        """
        try:
            if isinstance(response, dict):
                text = str(response)
            elif isinstance(response, str):
                text = response
            else:
                text = repr(response)

            if not text:
                print("[DummyScorer] Empty response -> score=0.0")
                return 0.0

            # 長さ＋特定ワードによる単純スコア算出
            base_length = min(len(text) / 800, 1.0)
            keyword_bonus = 0.1 if any(
                word in text.lower() for word in ["success", "complete", "improved"]
            ) else 0.0
            base = base_length + keyword_bonus

            score = round(min(base, 1.0), 2)
            self.last_score = score
            self._last_metrics = {
                "length_component": base_length,
                "keyword_bonus": keyword_bonus,
            }
            print(
                f"[DummyScorer] type={type(response).__name__}, len={len(text)} -> score={score}"
            )
            return score
        except Exception as e:
            print(f"[DummyScorer] Error in score(): {e} -> fallback score=0.5")
            self.last_score = 0.5
            self._last_metrics = {"error": str(e), "fallback": True}
            return 0.5

    @property
    def last_metrics(self) -> dict[str, float]:
        return self._last_metrics


