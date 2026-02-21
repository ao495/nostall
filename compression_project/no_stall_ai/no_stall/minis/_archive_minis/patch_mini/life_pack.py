"""life_pack.py - 永続保存＆再適用"""

import json
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from datetime import datetime
from collections import Counter

LIFE_PACK_FILE = Path(__file__).parent / "life_pack.json"
LIFEPACK_EXTERNAL_FILE = Path(__file__).parent / "lifepack_external.jsonl"


def load_life_pack() -> List[Dict[str, Any]]:
    """LifePackの全エントリを読み込む"""
    if not LIFE_PACK_FILE.exists():
        return []
    
    try:
        content = LIFE_PACK_FILE.read_text(encoding="utf-8")
        return json.loads(content)
    except Exception:
        return []


def get_preventive_rules() -> List[Tuple[str, int]]:
    """累積ルールから再発防止パターンを構築（頻度順）"""
    rules = load_life_pack()
    summary = {}
    
    for entry in rules:
        patterns = entry.get("patterns", {})
        for category, count in patterns.items():
            summary[category] = summary.get(category, 0) + count
    
    # 頻度の高い順にソート
    return sorted(summary.items(), key=lambda x: -x[1])


def get_latest_analysis(count: int = 5) -> List[Dict[str, Any]]:
    """最新の分析結果を取得"""
    rules = load_life_pack()
    return rules[-count:] if rules else []


def get_statistics() -> Dict[str, Any]:
    """LifePack全体の統計を取得"""
    rules = load_life_pack()
    
    if not rules:
        return {
            "total_entries": 0,
            "total_repairs": 0,
            "most_common": None
        }
    
    total_repairs = sum(entry.get("total_repairs", 0) for entry in rules)
    preventive_rules = get_preventive_rules()
    most_common = preventive_rules[0] if preventive_rules else None
    
    return {
        "total_entries": len(rules),
        "total_repairs": total_repairs,
        "most_common": {
            "category": most_common[0] if most_common else None,
            "count": most_common[1] if most_common else 0
        },
        "preventive_rules": preventive_rules
    }


def load_external_lifepack() -> List[Dict[str, Any]]:
    """外部推論コードのLifePackを読み込む"""
    if not LIFEPACK_EXTERNAL_FILE.exists():
        return []
    
    entries = []
    try:
        with open(LIFEPACK_EXTERNAL_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
    except Exception:
        pass
    
    return entries


def store_external_code(
    prompt: str,
    reasoning_code: str,
    score: float,
    verification: Dict[str, Any],
    timestamp: Optional[str] = None
) -> Dict[str, Any]:
    """成功した外部推論コードをLifePackに保存"""
    entry = {
        "id": f"ext_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}",
        "prompt": prompt,
        "reasoning_code": reasoning_code,
        "score": score,
        "verification": verification,
        "timestamp": timestamp or datetime.now().isoformat(),
        "success": verification.get("passed", False)
    }
    
    LIFEPACK_EXTERNAL_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LIFEPACK_EXTERNAL_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    
    return entry


def _simple_similarity(query: str, text: str) -> float:
    """簡易的な類似度計算（TF-IDF風、後で埋め込みモデルに差し替え可能）"""
    query_words = set(re.findall(r'\w+', query.lower()))
    text_words = set(re.findall(r'\w+', text.lower()))
    
    if not query_words:
        return 0.0
    
    # Jaccard類似度
    intersection = len(query_words & text_words)
    union = len(query_words | text_words)
    
    if union == 0:
        return 0.0
    
    jaccard = intersection / union
    
    # キーワードマッチの重み付け
    keyword_matches = sum(1 for word in query_words if word in text_words)
    keyword_score = keyword_matches / len(query_words) if query_words else 0.0
    
    # 組み合わせ
    return (jaccard * 0.6) + (keyword_score * 0.4)


def search_external_code(query: str, top_k: int = 3, min_score: float = 0.3) -> List[Dict[str, Any]]:
    """
    外部推論コードを検索（類似度スコア付き）
    
    Parameters
    ----------
    query : str
        検索クエリ（プロンプト）
    top_k : int
        返す候補数
    min_score : float
        最小類似度スコア
    
    Returns
    -------
    List[Dict[str, Any]]
        類似度スコア付き候補リスト
    """
    entries = load_external_lifepack()
    
    if not entries:
        return []
    
    # 各エントリに対して類似度を計算
    scored_entries = []
    for entry in entries:
        prompt = entry.get("prompt", "")
        code = entry.get("reasoning_code", "")
        
        # プロンプトとコードの両方で類似度を計算
        prompt_score = _simple_similarity(query, prompt)
        code_score = _simple_similarity(query, code)
        
        # プロンプトの類似度を重視
        combined_score = (prompt_score * 0.7) + (code_score * 0.3)
        
        # 成功したコードを優先
        if entry.get("success", False):
            combined_score *= 1.1
        
        if combined_score >= min_score:
            scored_entries.append({
                **entry,
                "similarity_score": round(combined_score, 3)
            })
    
    # 類似度スコアでソート
    scored_entries.sort(key=lambda x: x["similarity_score"], reverse=True)
    
    return scored_entries[:top_k]

