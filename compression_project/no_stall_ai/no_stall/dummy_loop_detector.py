"""
Dummy loop detector used by the PDCA auto-cycle sandbox.

🎯 目的:
'DummyLoopDetector' に register() メソッドを実装。
auto_pdca.py のループ検知ステップでエラーなく通るようにする。
"""


class DummyLoopDetector:
    """
    PDCAループ内での繰り返し・停滞を検知するダミークラス。
    現時点では簡易記録のみ行い、同一レスポンスが続いた場合にループ検知として扱う。
    """

    def __init__(self) -> None:
        self.history: list[str] = []
        self.detected_loops = 0

    def register(self, response) -> bool:
        """
        response を記録し、同一内容が続く場合にループとみなす。
        """
        text = str(response)
        loop_detected = False

        if self.history and text == self.history[-1]:
            self.detected_loops += 1
            loop_detected = True
            print(f"[DummyLoopDetector] Loop detected ({self.detected_loops}x)")
        else:
            self.detected_loops = 0

        self.history.append(text)
        if len(self.history) > 10:
            self.history.pop(0)

        return loop_detected

    def reset(self) -> None:
        """履歴をリセット"""
        self.history.clear()
        self.detected_loops = 0
        print("[DummyLoopDetector] Reset complete.")

    def detect(self, prompt: str, metadata=None) -> bool:
        """
        Detect loop based on prompt and metadata.
        For DummyLoopDetector, this checks if the last response matches.
        
        Args:
            prompt: The prompt text
            metadata: Optional metadata dictionary
            
        Returns:
            True if a loop is detected, False otherwise
        """
        # For compatibility, return current loop state
        return self.detected_loops > 0



