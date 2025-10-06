
import re
from typing import List, Dict, Tuple

def paren_balanced(text: str) -> Tuple[bool, str, str]:
    """括弧、角括弧、波括弧のバランスが取れているか確認し、修正を提案します。"""
    stack = []
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing_chars_to_add = []

    for char in text:
        if char in pairs:
            stack.append(char)
        elif char in pairs.values():
            if not stack or (stack and pairs[stack[-1]] != char):
                # 閉じ括弧が多すぎるか、対応しない閉じ括弧
                # このケースでは修正は難しいので、元のテキストをそのまま返す
                return False, text, "" # 修正なし
            else:
                stack.pop()
    
    while stack:
        opening_char = stack.pop()
        closing_chars_to_add.append(pairs[opening_char])
    
    if closing_chars_to_add:
        return False, text + "".join(closing_chars_to_add), "".join(closing_chars_to_add)
    return True, text, ""

def numbers_preserved(original: str, compressed: str) -> Tuple[bool, str]:
    """元のテキストに含まれるすべての数値が圧縮後のテキストに存在するか確認します。"""
    original_numbers = set(re.findall(r'\d+', original))
    if not original_numbers:
        return True, ""  # 元のテキストに数値がなければ、ルールは常に満たされる
    compressed_numbers = set(re.findall(r'\d+', compressed))
    
    missing_numbers = original_numbers - compressed_numbers
    if missing_numbers:
        return False, ", ".join(sorted(list(missing_numbers))) # 欠落した数値をフラグメントとする
    return True, ""

def avoid_cutoff_before_conjunctions(compressed: str, original: str) -> Tuple[bool, str, str]:
    """
    圧縮されたテキストが接続詞の前でカットオフされていないか確認し、修正を提案します。
    """
    conjunctions = ["and", "but", "which", "that"]
    
    for conj in conjunctions:
        # 圧縮されたテキストが接続詞で終わっている場合
        if compressed.lower().endswith(f" {conj}"):
            # 元のテキストから次の単語を探す
            original_lower = original.lower()
            compressed_lower = compressed.lower()
            
            # 圧縮されたテキストの末尾の接続詞の開始位置を探す
            conj_start_in_compressed = compressed_lower.rfind(f" {conj}")
            
            # 元のテキストで、圧縮されたテキストの末尾の接続詞の直後から検索を開始
            search_start_index = original_lower.find(compressed_lower[:conj_start_in_compressed + len(f" {conj}")])
            
            if search_start_index != -1:
                remaining_original_from_conj = original[search_start_index + len(compressed_lower[:conj_start_in_compressed + len(f" {conj}")]):].strip()
                
                if remaining_original_from_conj:
                    # 次の単語を取得
                    next_word_match = re.match(r'^\w+', remaining_original_from_conj)
                    if next_word_match:
                        next_word = next_word_match.group(0)
                        # 元のテキストから次の単語を正確に取得するために、元のテキストのケースを保持
                        original_next_word_start_index = original.find(next_word, search_start_index + len(compressed_lower[:conj_start_in_compressed + len(f" {conj}")]))
                        if original_next_word_start_index != -1:
                            original_next_word = original[original_next_word_start_index : original_next_word_start_index + len(next_word)]
                            return False, f"{compressed} {original_next_word}", f"{conj} {original_next_word}"
    return True, compressed, ""

def avoid_cutoff_after_colon_dash(compressed: str, original: str) -> Tuple[bool, str, str]:
    """
    コロンまたはダッシュの後にフレーズがカットオフされていないか確認し、修正を提案します。
    """
    punctuation_marks = [":", "–"] # 全角ダッシュも考慮

    for punc in punctuation_marks:
        # 圧縮されたテキストが句読点で終わっているか、その直後にスペースがある場合
        if compressed.endswith(punc) or compressed.endswith(f"{punc} "):
            # 元のテキストで、句読点の直後から検索を開始
            original_lower = original.lower()
            compressed_lower = compressed.lower()

            punc_index_in_compressed = compressed_lower.rfind(punc)
            if punc_index_in_compressed == -1:
                continue # 句読点が見つからない場合はスキップ

            # 元のテキストで、圧縮されたテキストの句読点までの部分を探す
            match_start_index = original_lower.find(compressed_lower[:punc_index_in_compressed + len(punc)])

            if match_start_index != -1:
                remaining_original = original[match_start_index + len(compressed_lower[:punc_index_in_compressed + len(punc)]):].strip()
                
                if remaining_original:
                    # 最初の単語またはフレーズを取得 (句読点や改行、または行末まで)
                    first_phrase_match = re.match(r'^(.*?)(?:[.!?\n]|$)', remaining_original) # 修正
                    if first_phrase_match:
                        first_phrase = first_phrase_match.group(1).strip() # グループ1が実際のフレーズ
                        cleaned_phrase = first_phrase # 上の正規表現で句読点を含まないように取得しているので、不要
                        if cleaned_phrase:
                            return False, f"{compressed.rstrip()} {cleaned_phrase}", f"{punc} {cleaned_phrase}"
    return True, compressed, ""

def number_unit_preserved(original: str, compressed: str) -> Tuple[bool, str, str]:
    """
    元のテキストに含まれる数値＋単位が圧縮後のテキストに存在するか確認し、修正を提案します。
    """
    # 数値＋単位のパターン例: 42kg, 25C, 99.9%, 100μm
    pattern = r'\d+(?:\.\d+)?[a-zA-Z%μ]+'
    
    original_number_units = set(re.findall(pattern, original))
    compressed_number_units = set(re.findall(pattern, compressed))
    
    missing_number_units = original_number_units - compressed_number_units
    
    if missing_number_units:
        # 欠落している数値＋単位を圧縮テキストに挿入するロジック
        # 簡単のため、欠落しているものを全て末尾に追加する
        # より高度な実装では、元のテキストでの位置を考慮して挿入する
        corrected_text = compressed
        added_fragment = []
        for missing_unit in sorted(list(missing_number_units)):
            if missing_unit not in corrected_text:
                corrected_text += f" {missing_unit}"
                added_fragment.append(missing_unit)
        
        return False, corrected_text, ", ".join(added_fragment)
    
    return True, compressed, ""

def enforce_min_rules(compressed: str, original: str) -> Tuple[str, List[Dict[str, str]]]:
    """
    圧縮結果に英語専用の最小ルールを適用し、必要があれば修正を加える。
    戻り値: (修正後テキスト, 適用されたルールヒットのリスト)
    """
    rule_hits: List[Dict[str, str]] = []
    modified_text = compressed

    # 括弧のバランス修正
    is_balanced, corrected_paren_text, added_paren_fragment = paren_balanced(modified_text)
    if not is_balanced:
        rule_hits.append({"rule": "paren_balance", "input_fragment": added_paren_fragment})
        modified_text = corrected_paren_text

    # 接続詞前のカットオフ回避
    is_cutoff_avoided, corrected_cutoff_text, added_cutoff_fragment = avoid_cutoff_before_conjunctions(modified_text, original)
    if not is_cutoff_avoided:
        rule_hits.append({"rule": "avoid_cutoff_before_conjunctions", "input_fragment": added_cutoff_fragment})
        modified_text = corrected_cutoff_text

    # コロン・ダッシュ後のフレーズ保持
    is_colon_dash_preserved, corrected_colon_dash_text, added_colon_dash_fragment = avoid_cutoff_after_colon_dash(modified_text, original)
    if not is_colon_dash_preserved:
        rule_hits.append({"rule": "colon_dash_fix", "input_fragment": added_colon_dash_fragment})
        modified_text = corrected_colon_dash_text

    # 数値保持 (修正は不要、検出のみ)
    is_preserved, missing_numbers_fragment = numbers_preserved(original, modified_text)
    if not is_preserved:
        rule_hits.append({"rule": "number_preserve", "input_fragment": missing_numbers_fragment})
        # modified_text は変更しない

    # 数値＋単位保持
    is_number_unit_preserved, corrected_number_unit_text, added_number_unit_fragment = number_unit_preserved(original, modified_text)
    if not is_number_unit_preserved:
        rule_hits.append({"rule": "number_unit_preserve", "input_fragment": added_number_unit_fragment})
        modified_text = corrected_number_unit_text

    return modified_text, rule_hits
