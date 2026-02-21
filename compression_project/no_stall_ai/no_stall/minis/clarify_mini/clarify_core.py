"""
clarify_mini.py
Clarify Mini - 質問専門Miniノード

ユーザー指示・AI指示・タスク内容を読み取り、曖昧な部分を「質問リスト」に変換する。
MiniBase を継承し、Clarify 特有の思考・処理に特化させる。
"""

import re
from typing import List, Dict, Any

# MiniBase のインポート（パス修正）
try:
    from ...mini_base import MiniBase
except ImportError:
    try:
        from no_stall.mini_base import MiniBase
    except ImportError:
        # フォールバック: 簡易実装
        class MiniBase:
            def __init__(self, mini_id=None, capabilities=None, heartbeat_interval=5, hub_api_url=None, skill=None):
                self.mini_id = mini_id or "default_mini"
                self.capabilities = capabilities or []
                self.heartbeat_interval = heartbeat_interval
                self.hub_api_url = hub_api_url
                self.skill = skill or "general"
                import logging
                self.logger = logging.getLogger(self.mini_id)
            
            def normalize_text(self, text: str) -> str:
                return text.strip()
            
            def does_text_have_numbers(self, text: str) -> bool:
                import re
                return bool(re.search(r'\d+', text))
            
            @property
            def base_clarify_dict(self):
                return {
                    "ambiguous_words": ["もっと", "いい感じ", "それ", "あれ", "全部", "すべて"]
                }


class ClarifyMini(MiniBase):
    """
    質問専門Miniノード
    
    曖昧な指示や未確定の要素を検出し、明確化のための質問を生成します。
    """
    
    def __init__(self, mini_id: str = None, heartbeat_interval: int = 5, hub_api_url: str = None, skill: str = None):
        """
        ClarifyMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"general"
        """
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "monitor", "task", "clarify"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill=skill
        )
        self.logger.info(f"ClarifyMini initialized (skill={self.skill})")
    
    def clarify_needed(self, text: str) -> bool:
        """
        明確化が必要かどうかを判定
        
        強化された曖昧判定ロジック：
        - 曖昧表現辞書によるパターンマッチ
        - 数値不足の検出
        - 文長による判定
        
        Parameters
        ----------
        text : str
            判定対象のテキスト
        
        Returns
        -------
        bool
            明確化が必要な場合True
        """
        if not text:
            return True
        
        # テキストを正規化
        normalized_text = self.normalize_text(text)
        
        if len(normalized_text) < 3:
            return True
        
        # 疑問文で終わっている場合（既に質問されている）
        if normalized_text.endswith("？") or normalized_text.endswith("?"):
            return False
        
        # 曖昧率を計算（0から開始）
        ambiguity_score = 0
        
        # 1. 曖昧表現辞書によるパターンマッチ
        ambiguous_words = self.base_clarify_dict["ambiguous_words"]
        for word in ambiguous_words:
            if word in normalized_text:
                ambiguity_score += 1
                self.logger.debug(f"Ambiguous word detected: {word}")
                break  # 1つ見つかれば十分
        
        # 2. 数値が全くない場合、かつ作業系の文脈を含む場合
        has_numbers = self.does_text_have_numbers(normalized_text)
        work_keywords = ["作成", "生成", "処理", "実行", "作業", "操作", "変更", "更新", "削除", 
                        "追加", "修正", "改善", "作成", "生成", "処理", "実行", "作業", "操作"]
        has_work_context = any(keyword in normalized_text for keyword in work_keywords)
        
        if not has_numbers and has_work_context:
            ambiguity_score += 1
            self.logger.debug("Number expected but not found in work context")
        
        # 3. 文長が短い場合も曖昧率を加算
        if len(normalized_text) < 20:
            ambiguity_score += 1
            self.logger.debug(f"Text is too short: {len(normalized_text)} chars")
        
        # 閾値：曖昧率 >= 1 で clarify_needed = True
        return ambiguity_score >= 1
    
    def extract_questions(self, text: str) -> List[str]:
        """
        テキストから質問を抽出（6カテゴリ対応）
        
        以下の6カテゴリの質問を自動生成：
        ① 範囲確認
        ② 前提条件
        ③ 目的
        ④ 数値/制約
        ⑤ 出力形式
        ⑥ 優先順位
        
        Parameters
        ----------
        text : str
            質問を抽出するテキスト
        
        Returns
        -------
        List[str]
            抽出された質問のリスト（重複なし、カテゴリベース）
        """
        questions = []
        normalized_text = self.normalize_text(text)
        text_lower = normalized_text.lower()
        
        # カテゴリフラグ（重複を避けるため）
        category_flags = {
            "range": False,
            "precondition": False,
            "purpose": False,
            "numeric": False,
            "output_format": False,
            "priority": False
        }
        
        # ① 範囲確認
        range_keywords = ["全部", "すべて", "全て", "一通り", "それ", "あれ", "これ", 
                         "こっち", "そっち", "あっち", "このへん", "そのへん",
                         "all", "everything", "it", "that", "this"]
        if any(word in text_lower for word in range_keywords):
            questions.append("対象範囲をより具体的に教えてください。")
            category_flags["range"] = True
        
        # ② 前提条件
        precondition_keywords = ["もっと", "なるべく", "適当に", "いい感じに", "できれば",
                                "だいたい", "そこそこ", "すぐ", "早めに", "ゆっくり",
                                "ざっくり", "ほどほどに", "改善", "better", "improve"]
        if any(word in text_lower for word in precondition_keywords):
            questions.append("現在の状況や前提条件を教えてください。")
            category_flags["precondition"] = True
        
        # ③ 目的
        purpose_keywords = ["作成", "生成", "処理", "実行", "作業", "操作", "変更", "更新",
                           "create", "generate", "process", "execute", "work"]
        if any(word in text_lower for word in purpose_keywords):
            questions.append("最終的な目的やゴールを教えてください。")
            category_flags["purpose"] = True
        
        # ④ 数値/制約
        numeric_keywords = ["いくつか", "少し", "たくさん", "多め", "少なめ", "ある程度",
                           "適量", "適度", "適宜", "時間", "分", "秒",
                           "some", "several", "few", "many", "hour", "minute", "second"]
        has_numeric_context = any(word in text_lower for word in numeric_keywords)
        has_numbers = self.does_text_have_numbers(normalized_text)
        
        if has_numeric_context and not has_numbers:
            questions.append("具体的な数値・制約はありますか？")
            category_flags["numeric"] = True
        
        # ⑤ 出力形式
        output_keywords = ["作成", "生成", "作る", "出力", "表示", "保存",
                          "create", "generate", "make", "output", "display", "save"]
        if any(word in text_lower for word in output_keywords):
            questions.append("出力形式（Markdown/JSON/文章/コード）の希望はありますか？")
            category_flags["output_format"] = True
        
        # ⑥ 優先順位
        priority_keywords = ["複数", "いくつか", "いくつ", "軽く", "ひとまず",
                           "many", "several", "multiple"]
        if any(word in text_lower for word in priority_keywords):
            questions.append("重要度や優先順位の高い項目があれば教えてください。")
            category_flags["priority"] = True
        
        # デフォルトの質問（特定のカテゴリが見つからない場合）
        if not questions:
            # 一般的な明確化質問を追加
            questions.append("対象範囲をより具体的に教えてください。")
            questions.append("最終的な目的やゴールを教えてください。")
        
        # 重複を除去（既に処理済みだが念のため）
        unique_questions = []
        seen = set()
        for q in questions:
            if q not in seen:
                unique_questions.append(q)
                seen.add(q)
        
        return unique_questions
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "clarify":
            return self._execute_clarify_task(params)
        else:
            # その他のタスクは基底クラスに委譲
            return super().execute_task(task, params)
    
    def _execute_clarify_task(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Clarifyタスクを実行
        
        Parameters
        ----------
        params : Dict[str, Any]
            タスクパラメータ（text: str を含む）
        
        Returns
        -------
        Dict[str, Any]
            Clarify結果
        """
        text = params.get("text", "")
        
        if not text:
            self.logger.warning("Clarify task received but 'text' parameter is missing")
            return {
                "status": "error",
                "msg": "Missing 'text' parameter"
            }
        
        self.logger.info(f"Clarify task received: text='{text[:50]}...'")
        
        # 明確化が必要か判定
        needs_clarification = self.clarify_needed(text)
        
        if needs_clarification:
            # 質問を抽出
            questions = self.extract_questions(text)
            
            self.logger.info(f"Clarification needed. Generated {len(questions)} questions:")
            for i, q in enumerate(questions, 1):
                self.logger.info(f"  Q{i}: {q}")
            
            return {
                "status": "ok",
                "clarify_needed": True,
                "questions": questions,
                "original_text": text
            }
        else:
            self.logger.info("No clarification needed. Text is clear enough.")
            return {
                "status": "ok",
                "clarify_needed": False,
                "message": "Text is clear and does not require clarification",
                "original_text": text
            }


def main():
    """ClarifyMiniのメイン関数"""
    mini = ClarifyMini()
    mini.run()


if __name__ == "__main__":
    main()








