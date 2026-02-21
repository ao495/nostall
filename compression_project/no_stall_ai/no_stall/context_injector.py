# no_stall_ai/no_stall/context_injector.py
# 意味の安定炉（Input Injection） - パイプライン全体で意味の核を保持

from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
import re


@dataclass
class ContextBundle:
    """
    パイプライン全体で共有する「意味の核」。
    - original_text: ユーザーの最初の入力
    - operation: summarize / code_generate / code_review など
    - intent: ざっくりした目的
    - key_phrases: キーワード群
    - constraints: 明示された制約（トーン・禁止事項など）
    - notes: 雑多な補足
    """
    original_text: str
    operation: str
    intent: str
    key_phrases: List[str]
    constraints: List[str]
    notes: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _extract_key_phrases(text: str, max_len: int = 32) -> List[str]:
    """
    ざっくりキーフレーズ抽出（軽量ロジック）。
    - 記号で分割
    - そこそこ長い名詞句っぽいものだけ残す
    """
    # 行・句で分割
    candidates: List[str] = []
    for chunk in re.split(r"[。\n!?]", text):
        chunk = chunk.strip()
        if not chunk:
            continue
        if len(chunk) <= 2:
            continue
        if len(chunk) > max_len:
            continue
        candidates.append(chunk)

    # 重複削除
    seen = set()
    result = []
    for c in candidates:
        if c not in seen:
            seen.add(c)
            result.append(c)
    return result[:10]


def _extract_constraints(text: str) -> List[str]:
    """
    「〜しないで」「丁寧に」「ラフに」「日本語で」など
    明示的な制約をざっくり拾う。
    """
    constraints: List[str] = []
    lowered = text.lower()

    if "日本語" in text:
        constraints.append("language:ja")
    if "英語" in text or "english" in lowered:
        constraints.append("language:en")
    if "丁寧" in text:
        constraints.append("tone:polite")
    if "カジュアル" in text or "ラフ" in text:
        constraints.append("tone:casual")
    if "短く" in text:
        constraints.append("length:short")
    if "長め" in text or "詳しく" in text:
        constraints.append("length:long")
    if "箇条書き" in text:
        constraints.append("format:list")
    if "コード" in text or "code" in lowered:
        constraints.append("format:code")

    return constraints


def guess_intent(text: str, operation: str) -> str:
    """
    operation と入力からざっくり意図を推定。
    """
    if operation == "summarize":
        return "要約して分かりやすくする"
    if operation == "code_generate":
        return "コードを書いたり書き換えたりする"
    if operation == "code_review":
        return "コードをレビューして改善点を出す"
    if operation == "code_fix":
        return "バグを直して動くようにする"

    # fallback
    if "まとめ" in text or "要約" in text:
        return "要約して整理する"
    if "直して" in text or "修正" in text:
        return "内容を良くして整える"
    return "ユーザーの依頼を達成する"


def build_context_bundle(text: str, operation: str) -> ContextBundle:
    """
    パイプライン開始時に呼ばれる。
    入力から「意味の核」を作る。
    """
    intent = guess_intent(text, operation)
    key_phrases = _extract_key_phrases(text)
    constraints = _extract_constraints(text)

    notes: Dict[str, Any] = {
        "version": "v1",
        "source": "commander",
    }

    return ContextBundle(
        original_text=text,
        operation=operation,
        intent=intent,
        key_phrases=key_phrases,
        constraints=constraints,
        notes=notes,
    )


def drift_score(context: ContextBundle, current_text: str) -> float:
    """
    「今のテキストが元のコンテキストからどれくらいズレているか」を
    ざっくり0.0〜1.0で返す。
    ※ 軽量なヒューリスティックでOK。Mini側の補正用。
    """
    score = 0.0

    # キーフレーズの消失率
    missing = 0
    for phrase in context.key_phrases:
        if phrase and phrase not in current_text:
            missing += 1
    if context.key_phrases:
        ratio = missing / len(context.key_phrases)
        # 0.0〜0.7ぐらいを drift に加点
        score += min(ratio, 0.7)

    # operation がコード系なのにコード要素が薄すぎる場合
    if context.operation.startswith("code_"):
        if "```" not in current_text and "class " not in current_text and "def " not in current_text:
            score += 0.2

    # 意図の単語が含まれているか
    if "要約" in context.intent and "要約" not in current_text and "まとめ" not in current_text:
        score += 0.2

    # clamp
    if score < 0.0:
        score = 0.0
    if score > 1.0:
        score = 1.0
    return score


def inject_hint(context: ContextBundle, mode: str = "default") -> str:
    """
    Mini に渡す「安定化ヒント」。
    プロンプト先頭に足しても邪魔にならない短さで。
    
    Parameters
    ----------
    context : ContextBundle
        コンテキストバンドル
    mode : str
        "clarify" の場合は短縮版、"default" の場合は通常版
    
    Returns
    -------
    str
        ヒントテキスト
    """
    if mode == "clarify":
        # Clarify 用：1〜2行に圧縮（補足説明として軽く）
        key_phrases_str = ", ".join(context.key_phrases[:3]) if context.key_phrases else ""
        hint = f"【意味維持ヒント】意図: {context.intent}"
        if key_phrases_str:
            hint += f" | キーフレーズ: {key_phrases_str}"
        hint += "\n\n以下の入力文を、意図を損なわない形で整形してください。\n"
        return hint
    else:
        # 通常版（Commit など用）
        base = f"【コンテキスト維持ヒント】\n" \
               f"- 元の依頼の意図: {context.intent}\n"

        if context.key_phrases:
            base += f"- 重要キーフレーズ: {', '.join(context.key_phrases[:5])}\n"

        if context.constraints:
            base += f"- 制約: {', '.join(context.constraints)}\n"

        base += "→ これらの意味を壊さないように内容を整えてください。\n"
        return base

