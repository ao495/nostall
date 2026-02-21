import re

def _balance_brackets(text: str) -> str:
    """括弧ペアを安全に補完する純関数。未閉の開き括弧に対応する閉じ括弧を末尾に付け足すだけ。"""
    pairs = {
        "(": ")", "[": "]", "{": "}",
        "（": "）", "［": "］", "｛": "｝",
        "「": "」", "『": "』", "【": "】",
        "《": "》", "〈": "〉", "〔": "〕",
    }
    opens = set(pairs.keys())
    closes = {v: k for k, v in pairs.items()}

    stack = []
    for ch in text:
        if ch in opens:
            stack.append(ch)
        elif ch in closes:
            if stack and stack[-1] == closes[ch]:
                stack.pop()

    suffix = "".join(pairs[o] for o in reversed(stack))
    return text + suffix

def filter_ai(text: str) -> dict:
    import re

    processed_text = text

    # 1. 数値＋単位保持
    processed_text = re.sub(r"(\d+)\s*([a-zA-Z%]+)", r"\1 \2", processed_text)

    # 2. 全角英数字を半角へ
    table = str.maketrans(
        "０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ",
        "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    )
    processed_text = processed_text.translate(table)

    # 3. 複数スペース → 1スペース
    processed_text = re.sub(r"\s+", " ", processed_text).strip()

    # 4. 括弧ペア保持（純関数）
    balanced_text = _balance_brackets(processed_text)

    # 5. 明示的に返す値を変数化
    final_result_str = balanced_text

    return {
        "id": None,
        "input": text,
        "compressed": final_result_str,
        "ratio": len(final_result_str) / len(text) if text else 0,
        "success": True
    }