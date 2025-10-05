from __future__ import annotations

import re
import string
from typing import Iterable, List, Tuple

from utils.compression import detect_missing_numbers

_DIGITS = set(string.digits)
_SYMBOLS = set("!@#$%^&*()_+-=[]{};:,.?")
_CONNECTOR_GUARD = {"and", "but", "which", "that"}
_PAIR_GLYPHS = {
    "(", ")", "[", "]", "{", "}", "<", ">",
    '"', "'", "“", "”", "‘", "’",
    "「", "」", "『", "』",
    "《", "》", "〈", "〉",
    "（", "）", "［", "］",
    "｛", "｝",
}
_UNIT_TOKENS = {
    "km", "m", "cm", "mm", "mi", "ft", "in", "yd", "kg", "g", "mg", "lb", "lbs", "oz",
    "l", "ml", "cl", "gal", "kw", "mw", "w", "kwh", "hz", "khz", "mhz", "ghz",
    "°c", "°f", "mph", "kph", "rpm", "sec", "secs", "ms", "us", "ns", "min", "mins", "hr", "hrs", "day", "days",
    "%", "ppm", "ppb", "usd", "eur", "gbp", "jpy", "bar", "kpa", "pa",
}
COLON_DASH_GLYPHS = {":", "-", "–", "—"}
_HEADING_PATTERN = re.compile(r"^#{1,6}\s+")
_BULLET_PATTERN = re.compile(r"^((?:[-*+•‣●○■◦–—]\s+)|(?:\d+[\.\)]\s+)|(?:[A-Za-z][\.\)]\s+))")
_ALNUM_TOKEN = re.compile(r"([A-Za-z]+)(\d+)")
_WHITESPACE_RE = re.compile(r"\s+")
_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")

DEFAULT_SCORE_WEIGHTS = {
    "gain": 0.5,
    "pairs": 0.3,
    "numbers": 0.3,
    "conjunction": 0.4,
}


def get_digits_ratio(text: str) -> float:
    if not text:
        return 0.0
    return sum(1 for char in text if char in _DIGITS) / len(text)

def get_symbols_ratio(text: str) -> float:
    if not text:
        return 0.0
    return sum(1 for char in text if char in _SYMBOLS) / len(text)


def classify_text(text: str) -> str:
    """Roughly classify input to steer mode behaviour."""
    stripped = text.strip()
    if not stripped:
        return "empty"
    if all(ch in _DIGITS for ch in stripped):
        return "numeric"
    if all(ch in _SYMBOLS for ch in stripped):
        return "symbol"
    words = stripped.split()
    if len(words) <= 8:
        return "short"
    if len(words) >= 200:
        return "very_long"
    if len(words) >= 120:
        return "long"
    return "medium"


def collapse_whitespace(text: str) -> str:
    """Condense repeated whitespace to single spaces."""
    return _WHITESPACE_RE.sub(" ", text).strip()


def _strip_punctuation(token: str) -> str:
    return (token or "").strip(".,;:!?()[]{}<>")


def _is_numeric_token(token: str) -> bool:
    token = token or ""
    return any(ch.isdigit() for ch in token)


def _is_unit_token(token: str) -> bool:
    bare = _strip_punctuation(token).lower()
    if not bare:
        return False
    if bare in _UNIT_TOKENS:
        return True
    if len(bare) <= 1:
        return False
    return any(ch.isdigit() for ch in bare)


def _is_proper_noun(token: str) -> bool:
    bare = _strip_punctuation(token)
    if len(bare) <= 1:
        return False
    if bare.isupper():
        return True
    return bare[0].isupper() and any(ch.islower() for ch in bare[1:])


_PAIR_MAP: Tuple[Tuple[str, str], ...] = (
    ("(", ")"),
    ("[", "]"),
    ("{", "}"),
    ("<", ">"),
    ("（", "）"),
    ("［", "］"),
    ("｛", "｝"),
    ("「", "」"),
    ("『", "』"),
    ("《", "》"),
    ("〈", "〉"),
    ("“", "”"),
    ("‘", "’"),
)

_SYMMETRIC_QUOTES = ('"', "'")


def _has_unbalanced_pairs(original: str, candidate: str) -> bool:
    for open_ch, close_ch in _PAIR_MAP:
        if original.count(open_ch) != candidate.count(open_ch):
            return True
        if original.count(close_ch) != candidate.count(close_ch):
            return True
    for quote in _SYMMETRIC_QUOTES:
        if original.count(quote) != candidate.count(quote):
            return True
    return False


_CONJUNCTIONS_ALPHA = {
    "and",
    "or",
    "but",
    "so",
    "yet",
    "nor",
    "because",
    "however",
    "therefore",
    "moreover",
    "furthermore",
    "meanwhile",
    "nevertheless",
    "otherwise",
    "though",
    "although",
    "whereas",
    "while",
}
_CONJUNCTIONS_NONALPHA = {
    "そして",
    "しかし",
    "ですが",
    "だが",
    "だけど",
    "さらに",
    "また",
    "しかしながら",
    "なので",
    "だから",
    "ゆえに",
    "それから",
}


def _has_conjunction_gap(original: str, candidate: str) -> bool:
    for conj in _CONJUNCTIONS_ALPHA:
        pattern = rf"(?i)\b{re.escape(conj)}\b"
        if re.search(pattern, original) and not re.search(pattern, candidate):
            return True
    for conj in _CONJUNCTIONS_NONALPHA:
        if conj in original and conj not in candidate:
            return True
    return False


def _extract_unit_signatures(text: str) -> List[str]:
    signatures: List[str] = []
    for match in _NUMBER_RE.finditer(text):
        number = match.group(0)
        end = match.end()
        unit_chars: List[str] = []
        while end < len(text) and text[end].isalpha():
            unit_chars.append(text[end])
            end += 1
        unit = "".join(unit_chars)
        if unit:
            signatures.append((number + unit).lower())
    return signatures


def _has_unit_loss(original: str, candidate: str) -> bool:
    signatures = _extract_unit_signatures(original)
    if not signatures:
        return False
    compact_candidate = re.sub(r"\s+", "", candidate.lower())
    for signature in signatures:
        if signature not in compact_candidate:
            return True
    return False


def _attention_reasons(original: str, candidate: str) -> List[str]:
    reasons: List[str] = []
    if _has_unbalanced_pairs(original, candidate):
        reasons.append("attention_pairs")
    if _has_conjunction_gap(original, candidate):
        reasons.append("attention_conjunction")
    if _has_unit_loss(original, candidate):
        reasons.append("attention_units")
    return reasons


def _should_preserve_token(token: str, previous: str | None = None) -> bool:
    if _is_numeric_token(token) or _is_unit_token(token) or _is_proper_noun(token):
        return True
    if previous and _is_numeric_token(previous) and _is_unit_token(token):
        return True
    text_token = token or ""
    if any(ch in _PAIR_GLYPHS for ch in text_token):
        return True
    leading = text_token.lstrip()
    if leading and leading[0] in COLON_DASH_GLYPHS:
        return True
    if previous:
        trailing = (previous or "").rstrip()
        if trailing and trailing[-1] in COLON_DASH_GLYPHS:
            return True
        if any(ch in _PAIR_GLYPHS for ch in trailing):
            return True
    return False


def _is_structural_line(line: str) -> bool:
    stripped = line.lstrip()
    if not stripped:
        return False
    if _HEADING_PATTERN.match(stripped):
        return True
    if _BULLET_PATTERN.match(stripped):
        return True
    if stripped.endswith(":") and len(stripped.split()) <= 12:
        return True
    if any(sep in stripped for sep in (": ", "– ", "— ", ":　")):
        return True
    if stripped.isupper() and len(stripped.split()) <= 8:
        return True
    return False


def shrink_token(token: str, *, alpha_prefix: int, alnum_prefix: int) -> str:
    """Shorten alphabetic prefixes while preserving numeric suffixes."""
    if _should_preserve_token(token):
        return token
    match = _ALNUM_TOKEN.fullmatch(token)
    if match:
        prefix, digits = match.groups()
        return prefix[:alnum_prefix] + digits
    if token.isalpha():
        return token[:alpha_prefix]
    return token


def shrink_tokens(tokens: List[str], *, alpha_prefix: int, alnum_prefix: int) -> List[str]:
    return [shrink_token(tok, alpha_prefix=alpha_prefix, alnum_prefix=alnum_prefix) for tok in tokens]


def dedupe_adjacent(tokens: Iterable[str]) -> List[str]:
    result: List[str] = []
    previous: str | None = None
    for tok in tokens:
        if tok == previous:
            continue
        result.append(tok)
        previous = tok
    return result


def drop_non_numeric_tokens(transformed: List[str], original: List[str], *, every: int) -> List[str]:
    if every <= 0:
        return list(transformed)
    result: List[str] = []
    counter = 0
    limit = min(len(transformed), len(original))
    for idx in range(limit):
        t_tok = transformed[idx]
        o_tok = original[idx]
        prev_token = original[idx - 1] if idx > 0 else None
        if _should_preserve_token(o_tok, prev_token):
            result.append(t_tok)
            continue
        counter += 1
        if counter % every == 0:
            next_token = original[idx + 1] if idx + 1 < len(original) else ""
            if (
                o_tok.lower() in _CONNECTOR_GUARD
                or (next_token and next_token.lower() in _CONNECTOR_GUARD)
                or _should_preserve_token(next_token, o_tok)
            ):
                result.append(t_tok)
                continue
            continue
        result.append(t_tok)
    if not result:
        return list(transformed)
    return result


def compact_symbols(text: str, *, limit: int = 30) -> str:
    """Remove consecutive duplicate symbols and optionally clamp length."""
    if not text:
        return ""
    result_chars: List[str] = []
    previous = ""
    for ch in text:
        if ch == previous:
            continue
        result_chars.append(ch)
        previous = ch
    compacted = "".join(result_chars)
    if limit > 0 and len(compacted) > limit:
        compacted = compacted[:limit]
    return compacted


def _split_line_preserve_newline(raw_line: str) -> tuple[str, str]:
    if not raw_line:
        return "", ""
    last_char = raw_line[-1]
    if last_char == "\n":
        core = raw_line[:-1]
        if core.endswith("\r"):
            return core[:-1], "\r\n"
        return core, "\n"
    if last_char == "\r":
        return raw_line[:-1], "\r"
    return raw_line, ""


def _transform_standard_line(line: str) -> str:
    if not line or not line.strip():
        return line
    if _is_structural_line(line):
        return line
    leading_ws = line[: len(line) - len(line.lstrip(" 	"))]
    stripped = line.strip()
    tokens = stripped.split()
    if not tokens:
        return leading_ws
    shrunk = shrink_tokens(tokens, alpha_prefix=4, alnum_prefix=3)
    deduped = dedupe_adjacent(shrunk)
    candidate = " ".join(deduped)
    return leading_ws + candidate


def standard_transform(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines(keepends=True)
    if not lines:
        return ""
    result_parts: List[str] = []
    for raw_line in lines:
        core, newline = _split_line_preserve_newline(raw_line)
        transformed_line = _transform_standard_line(core)
        result_parts.append(transformed_line + newline)
    return "".join(result_parts)


def _transform_extreme_lite1_line(line: str) -> str:
    if not line or not line.strip():
        return line
    if _is_structural_line(line):
        return line
    leading_ws = line[: len(line) - len(line.lstrip(" 	"))]
    stripped = line.strip()
    tokens = stripped.split()
    if not tokens:
        return leading_ws
    shrunk = shrink_tokens(tokens, alpha_prefix=3, alnum_prefix=3)
    every = 4 if len(tokens) > 40 else 0
    reduced = drop_non_numeric_tokens(shrunk, tokens, every=every)
    candidate = " ".join(reduced)
    return leading_ws + candidate


def extreme_lite1_transform(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines(keepends=True)
    if not lines:
        return ""
    result_parts: List[str] = []
    for raw_line in lines:
        core, newline = _split_line_preserve_newline(raw_line)
        transformed_line = _transform_extreme_lite1_line(core)
        result_parts.append(transformed_line + newline)
    return "".join(result_parts)


def _transform_extreme_lite2_line(line: str) -> str:
    if not line or not line.strip():
        return line
    if _is_structural_line(line):
        return line
    leading_ws = line[: len(line) - len(line.lstrip(" 	"))]
    stripped = line.strip()
    tokens = stripped.split()
    if not tokens:
        return leading_ws
    shrunk = shrink_tokens(tokens, alpha_prefix=4, alnum_prefix=2)
    every = 5 if len(tokens) > 50 else 0
    reduced = drop_non_numeric_tokens(shrunk, tokens, every=every)
    candidate = " ".join(reduced)
    return leading_ws + candidate


def extreme_lite2_transform(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines(keepends=True)
    if not lines:
        return ""
    result_parts: List[str] = []
    for raw_line in lines:
        core, newline = _split_line_preserve_newline(raw_line)
        transformed_line = _transform_extreme_lite2_line(core)
        result_parts.append(transformed_line + newline)
    return "".join(result_parts)




def _transform_extreme_line(line: str, remaining: int) -> tuple[str, int]:
    if not line or not line.strip():
        return line, remaining
    if _is_structural_line(line):
        return line, remaining
    leading_ws = line[: len(line) - len(line.lstrip(" 	"))]
    stripped = line.strip()
    tokens = stripped.split()
    if not tokens:
        return leading_ws, remaining
    shrunk = shrink_tokens(tokens, alpha_prefix=3, alnum_prefix=2)
    every = 3 if len(tokens) > 30 else 0
    reduced = drop_non_numeric_tokens(shrunk, tokens, every=every)
    available = max(remaining, 0)
    if available == 0:
        reduced = []
    elif len(reduced) > available:
        reduced = reduced[:available]
    candidate = " ".join(reduced)
    new_remaining = max(available - len(reduced), 0)
    return leading_ws + candidate, new_remaining


def extreme_transform(text: str) -> str:
    if not text:
        return ""
    lines = text.splitlines(keepends=True)
    if not lines:
        return ""
    result_parts: List[str] = []
    remaining = 180
    for raw_line in lines:
        core, newline = _split_line_preserve_newline(raw_line)
        transformed_line, remaining = _transform_extreme_line(core, remaining)
        result_parts.append(transformed_line + newline)
    return "".join(result_parts)


def score_candidate(
    original: str,
    candidate: str,
    rate: float,
    *,
    weights: dict[str, float] | None = None,
) -> float:
    gain = max(0.0, 1.0 - rate)
    pairs_ok = 0.0 if _has_unbalanced_pairs(original, candidate) else 1.0
    original_numbers = _NUMBER_RE.findall(original)
    if original_numbers:
        missing = detect_missing_numbers(original, candidate)
        unique_original = len({num for num in original_numbers})
        kept_numbers_rate = 1.0 - min(1.0, len(missing) / unique_original) if unique_original else 1.0
    else:
        kept_numbers_rate = 1.0
    conj_break = 1.0 if _has_conjunction_gap(original, candidate) else 0.0
    weights_map = DEFAULT_SCORE_WEIGHTS.copy()
    if weights:
        weights_map.update(weights)
    return (
        weights_map["gain"] * gain
        + weights_map["pairs"] * pairs_ok
        + weights_map["numbers"] * kept_numbers_rate
        - weights_map["conjunction"] * conj_break
    )


def make_response(
    original: str,
    candidate: str,
    *,
    tags: Iterable[str] | None = None,
    success: bool = True,
    allow_expand: bool = False,
) -> dict:
    """Assemble a result dictionary with safety checks."""
    tag_list = list(tags or [])
    orig_len = len(original)
    cand_len = len(candidate)
    ratio = (cand_len / orig_len) if orig_len else 1.0
    if orig_len and cand_len > orig_len and not allow_expand:
        candidate = original
        cand_len = orig_len
        ratio = 1.0
        if "return" not in tag_list:
            tag_list.append("return")
    missing = detect_missing_numbers(original, candidate)
    if missing:
        success = False
        if "failed" not in tag_list:
            tag_list.append("failed")
        tag_list.append("data_loss")
    if not candidate:
        success = False
        if "failed" not in tag_list:
            tag_list.append("failed")
        if "empty_output" not in tag_list:
            tag_list.append("empty_output")
    if original == candidate and "return" not in tag_list:
        tag_list.append("return")
        ratio = 1.0 if orig_len else ratio
    return {
        "success": bool(success),
        "compressed": candidate,
        "rate": ratio,
        "tags": tag_list,
    }


def ensure_gain(
    original: str,
    candidate: str,
    *,
    tags: Iterable[str] | List[str] | None = None,
    min_gain: float = 0.0,
    allow_expand: bool = False,
) -> dict:
    stripped = original.strip()
    if not stripped:
        tag_list = list(tags or [])
        if "skip" not in tag_list:
            tag_list.append("skip")
        return make_response(original, original, tags=tag_list, success=False, allow_expand=allow_expand)
    orig_len = len(original)
    if orig_len == 0:
        return make_response(original, candidate, tags=tags, allow_expand=allow_expand)
    cand_len = len(candidate)
    ratio = (cand_len / orig_len) if orig_len else 1.0
    gain = 1.0 - ratio
    if gain < min_gain:
        tag_list = list(tags or [])
        if "skip" not in tag_list:
            tag_list.append("skip")
        return make_response(original, original, tags=tag_list, allow_expand=allow_expand)
    return make_response(original, candidate, tags=tags, allow_expand=allow_expand)


def skip_response(original: str, reason: str, *, extra_tags: Iterable[str] | None = None) -> dict:
    tags = ["skip", reason]
    if extra_tags:
        for tag in extra_tags:
            if tag not in tags:
                tags.append(tag)
    if original.strip() and "return" not in tags:
        tags.append("return")
    return make_response(original, original, tags=tags)