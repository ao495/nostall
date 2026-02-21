"""
intent_detector.py
Intent Detector - 自然言語から意図（Intent）を判定するクラス

ルールベース + 将来のLLM拡張に対応する設計。
"""

from typing import Dict, List


class IntentDetector:
    """
    自然言語から '意図（Intent）' を判定するクラス。
    
    ルールベース + 将来のLLM拡張に対応する設計。
    
    Usage
    -----
    >>> intent = IntentDetector.detect("PythonでHello Worldを出力するコードを書いて")
    >>> print(intent["intent"])  # "generate_and_run_python"
    """
    
    # --- 1. コードっぽいキーワード ---
    CODE_HINTS: List[str] = [
        "print(", "def ", "class ", "import ", "for ", "while ",
        "async ", "await ", "{", "}", "=", "):",
        "if ", "elif ", "else:", "return ", "yield ",
        "try:", "except ", "finally:", "with ", "as ",
        "lambda ", "list(", "dict(", "set(", "tuple(",
        "len(", "range(", "enumerate(", "zip(",
        "#", "//", "/*", "*/", "->", "=>"
    ]
    
    # --- 2. Python生成ルートのキーワード ---
    PYTHON_REQUEST_HINTS: List[str] = [
        "python", "パイソン", "py",
        "コード", "スクリプト", "作って", "生成", "書いて",
        "実行", "動かして", "プログラム", "プログ",
        "関数", "クラス", "モジュール", "ライブラリ",
        "実装", "作成", "開発", "コーディング"
    ]
    
    # --- 3. 曖昧な依頼（Clarifyへ） ---
    UNCLEAR_HINTS: List[str] = [
        "やって", "お願い", "対応して",
        "これ", "あれ", "それ",
        "まとめて", "どうにか", "適当に",
        "よろしく", "お願いします", "お願い",
        "修正", "直して", "改善", "最適化"
    ]
    
    @classmethod
    def detect(cls, text: str) -> Dict[str, str]:
        """
        テキストから意図を判定する
        
        Parameters
        ----------
        text : str
            判定対象のテキスト
        
        Returns
        -------
        Dict[str, str]
            意図判定結果
            {
                "intent": str,      # "run_python_raw" | "generate_and_run_python" | "needs_clarification"
                "lang": str,        # "python" | None
                "reason": str        # 判定理由
            }
        """
        if not text or not isinstance(text, str):
            return {
                "intent": "needs_clarification",
                "reason": "Empty or invalid input"
            }
        
        t = text.lower().strip()
        
        # --- A. Pythonコードブロック or 明らかにコード ---
        if any(h in t for h in cls.CODE_HINTS):
            return {
                "intent": "run_python_raw",
                "lang": "python",
                "reason": "Looks like direct Python code"
            }
        
        # --- B. Pythonスクリプト要求（自然言語） ---
        if any(h in t for h in cls.PYTHON_REQUEST_HINTS):
            return {
                "intent": "generate_and_run_python",
                "lang": "python",
                "reason": "Python generation requested"
            }
        
        # --- C. 曖昧で情報が足りない ---
        if any(h in t for h in cls.UNCLEAR_HINTS):
            return {
                "intent": "needs_clarification",
                "reason": "Instruction unclear"
            }
        
        # --- D. fallback ---
        return {
            "intent": "needs_clarification",
            "reason": "No matching rule"
        }
    
    @classmethod
    def is_code_like(cls, text: str) -> bool:
        """
        テキストがコードっぽいかどうかを判定
        
        Parameters
        ----------
        text : str
            判定対象のテキスト
        
        Returns
        -------
        bool
            コードっぽい場合True
        """
        if not text:
            return False
        t = text.lower().strip()
        return any(h in t for h in cls.CODE_HINTS)
    
    @classmethod
    def is_python_request(cls, text: str) -> bool:
        """
        テキストがPython生成要求かどうかを判定
        
        Parameters
        ----------
        text : str
            判定対象のテキスト
        
        Returns
        -------
        bool
            Python生成要求の場合True
        """
        if not text:
            return False
        t = text.lower().strip()
        return any(h in t for h in cls.PYTHON_REQUEST_HINTS)
    
    @classmethod
    def is_unclear(cls, text: str) -> bool:
        """
        テキストが曖昧かどうかを判定
        
        Parameters
        ----------
        text : str
            判定対象のテキスト
        
        Returns
        -------
        bool
            曖昧な場合True
        """
        if not text:
            return True
        t = text.lower().strip()
        return any(h in t for h in cls.UNCLEAR_HINTS)










