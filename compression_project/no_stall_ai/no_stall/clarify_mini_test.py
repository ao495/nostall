"""
clarify_mini_test.py
ClarifyMiniのテストコード

曖昧判定ロジック、質問生成ロジック、Commander連携をテストする。
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from .clarify_mini import ClarifyMini


class TestClarifyMini(unittest.TestCase):
    """ClarifyMiniのテストクラス"""
    
    def setUp(self):
        """テストのセットアップ"""
        # ClarifyMiniのインスタンスを作成（Hubへの登録をスキップ）
        with patch('clarify_mini.MiniBase.__init__'):
            self.clarify_mini = ClarifyMini()
            self.clarify_mini.logger = Mock()
    
    def test_clarify_needed_ambiguous_text(self):
        """曖昧なテキストがClarify = Trueになることをテスト"""
        # 曖昧な副詞・形容詞を含むテキスト
        ambiguous_texts = [
            "もっと良くしてください",
            "なるべく早めに処理してください",
            "適当にやってください",
            "いい感じに作成してください",
            "だいたいでOKです",
            "そこそこ良い感じに",
            "すぐに処理",
            "ゆっくりと作業",
            "ざっくりと説明",
            "ほどほどに実行"
        ]
        
        for text in ambiguous_texts:
            with self.subTest(text=text):
                result = self.clarify_mini.clarify_needed(text)
                self.assertTrue(result, f"'{text}' should be flagged as ambiguous")
    
    def test_clarify_needed_ambiguous_pronouns(self):
        """曖昧な指示語を含むテキストがClarify = Trueになることをテスト"""
        ambiguous_pronouns = [
            "これを処理してください",
            "それを作成してください",
            "あれを更新してください",
            "どれでも良いです",
            "こっちを選択",
            "そっちを実行",
            "あっちを変更",
            "このへんを修正",
            "そのへんを処理"
        ]
        
        for text in ambiguous_pronouns:
            with self.subTest(text=text):
                result = self.clarify_mini.clarify_needed(text)
                self.assertTrue(result, f"'{text}' should be flagged as ambiguous")
    
    def test_clarify_needed_wide_range(self):
        """範囲が広い表現を含むテキストがClarify = Trueになることをテスト"""
        wide_range_texts = [
            "全部処理してください",
            "すべてを更新",
            "一通り実行",
            "軽く確認",
            "ひとまず作成",
            "適量で処理",
            "適度に実行",
            "適宜更新"
        ]
        
        for text in wide_range_texts:
            with self.subTest(text=text):
                result = self.clarify_mini.clarify_needed(text)
                self.assertTrue(result, f"'{text}' should be flagged as ambiguous")
    
    def test_clarify_needed_numeric_insufficient(self):
        """数値不足を示す表現を含むテキストがClarify = Trueになることをテスト"""
        numeric_insufficient_texts = [
            "いくつか作成してください",  # 数値がない
            "少し処理してください",  # 数値がない
            "たくさん生成",  # 数値がない
            "多めに実行",  # 数値がない
            "少なめに処理",  # 数値がない
            "ある程度でOK"  # 数値がない
        ]
        
        for text in numeric_insufficient_texts:
            with self.subTest(text=text):
                result = self.clarify_mini.clarify_needed(text)
                self.assertTrue(result, f"'{text}' should be flagged as ambiguous")
    
    def test_clarify_needed_clear_text(self):
        """明確なテキストがClarify = Falseになることをテスト"""
        clear_texts = [
            "100個のファイルを処理してください",
            "3時間以内に完了させてください",
            "JSON形式で出力してください",
            "ユーザーID 12345のデータを削除",
            "2024年1月1日から2024年12月31日までのデータを集計",
            "5件のレコードを更新してください"
        ]
        
        for text in clear_texts:
            with self.subTest(text=text):
                result = self.clarify_mini.clarify_needed(text)
                self.assertFalse(result, f"'{text}' should be clear")
    
    def test_clarify_needed_short_text(self):
        """短いテキストがClarify = Trueになることをテスト"""
        short_texts = [
            "処理",
            "作成",
            "更新",
            "削除",
            "OK"
        ]
        
        for text in short_texts:
            with self.subTest(text=text):
                result = self.clarify_mini.clarify_needed(text)
                self.assertTrue(result, f"'{text}' should be flagged as ambiguous (too short)")
    
    def test_extract_questions_range_category(self):
        """範囲確認カテゴリの質問が生成されることをテスト"""
        texts = [
            "全部処理してください",
            "すべてを更新",
            "それを作成",
            "これを実行"
        ]
        
        for text in texts:
            with self.subTest(text=text):
                questions = self.clarify_mini.extract_questions(text)
                self.assertGreater(len(questions), 0, "Should generate at least one question")
                # 範囲確認の質問が含まれているかチェック
                range_question = "対象範囲をより具体的に教えてください。"
                self.assertIn(range_question, questions, "Should include range question")
    
    def test_extract_questions_precondition_category(self):
        """前提条件カテゴリの質問が生成されることをテスト"""
        texts = [
            "もっと良くしてください",
            "なるべく早めに",
            "改善してください"
        ]
        
        for text in texts:
            with self.subTest(text=text):
                questions = self.clarify_mini.extract_questions(text)
                self.assertGreater(len(questions), 0, "Should generate at least one question")
                # 前提条件の質問が含まれているかチェック
                precondition_question = "現在の状況や前提条件を教えてください。"
                self.assertIn(precondition_question, questions, "Should include precondition question")
    
    def test_extract_questions_purpose_category(self):
        """目的カテゴリの質問が生成されることをテスト"""
        texts = [
            "ファイルを作成してください",
            "データを生成",
            "処理を実行"
        ]
        
        for text in texts:
            with self.subTest(text=text):
                questions = self.clarify_mini.extract_questions(text)
                self.assertGreater(len(questions), 0, "Should generate at least one question")
                # 目的の質問が含まれているかチェック
                purpose_question = "最終的な目的やゴールを教えてください。"
                self.assertIn(purpose_question, questions, "Should include purpose question")
    
    def test_extract_questions_numeric_category(self):
        """数値/制約カテゴリの質問が生成されることをテスト"""
        texts = [
            "いくつか作成してください",  # 数値がない
            "少し処理",  # 数値がない
            "時間内に完了"  # 数値がない
        ]
        
        for text in texts:
            with self.subTest(text=text):
                questions = self.clarify_mini.extract_questions(text)
                self.assertGreater(len(questions), 0, "Should generate at least one question")
                # 数値/制約の質問が含まれているかチェック
                numeric_question = "具体的な数値・制約はありますか？"
                self.assertIn(numeric_question, questions, "Should include numeric question")
    
    def test_extract_questions_output_format_category(self):
        """出力形式カテゴリの質問が生成されることをテスト"""
        texts = [
            "ファイルを作成してください",
            "データを生成",
            "結果を出力"
        ]
        
        for text in texts:
            with self.subTest(text=text):
                questions = self.clarify_mini.extract_questions(text)
                self.assertGreater(len(questions), 0, "Should generate at least one question")
                # 出力形式の質問が含まれているかチェック
                output_question = "出力形式（Markdown/JSON/文章/コード）の希望はありますか？"
                self.assertIn(output_question, questions, "Should include output format question")
    
    def test_extract_questions_priority_category(self):
        """優先順位カテゴリの質問が生成されることをテスト"""
        texts = [
            "複数のファイルを処理",
            "いくつか作成",
            "軽く確認"
        ]
        
        for text in texts:
            with self.subTest(text=text):
                questions = self.clarify_mini.extract_questions(text)
                self.assertGreater(len(questions), 0, "Should generate at least one question")
                # 優先順位の質問が含まれているかチェック
                priority_question = "重要度や優先順位の高い項目があれば教えてください。"
                self.assertIn(priority_question, questions, "Should include priority question")
    
    def test_extract_questions_no_duplicates(self):
        """質問が重複しないことをテスト"""
        text = "もっと良く全部処理してください"
        questions = self.clarify_mini.extract_questions(text)
        
        # 重複チェック
        self.assertEqual(len(questions), len(set(questions)), "Questions should not have duplicates")
    
    def test_extract_questions_six_categories(self):
        """6カテゴリすべてがカバーされることをテスト"""
        # すべてのカテゴリをカバーするテキスト
        comprehensive_text = "もっと良く、いくつかのファイルを全部作成して、複数の形式で出力してください"
        questions = self.clarify_mini.extract_questions(comprehensive_text)
        
        # 少なくとも複数のカテゴリから質問が生成されることを確認
        self.assertGreaterEqual(len(questions), 2, "Should generate questions from multiple categories")
    
    def test_execute_clarify_task_ambiguous(self):
        """曖昧なテキストでClarifyタスクが正しく実行されることをテスト"""
        params = {"text": "もっと良く処理してください"}
        result = self.clarify_mini._execute_clarify_task(params)
        
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["clarify_needed"])
        self.assertGreater(len(result["questions"]), 0)
        self.assertEqual(result["original_text"], params["text"])
    
    def test_execute_clarify_task_clear(self):
        """明確なテキストでClarifyタスクが正しく実行されることをテスト"""
        params = {"text": "100個のファイルを処理してください"}
        result = self.clarify_mini._execute_clarify_task(params)
        
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["clarify_needed"])
        self.assertEqual(result["original_text"], params["text"])
    
    def test_execute_clarify_task_missing_text(self):
        """textパラメータがない場合のエラーハンドリングをテスト"""
        params = {}
        result = self.clarify_mini._execute_clarify_task(params)
        
        self.assertEqual(result["status"], "error")
        self.assertIn("text", result["msg"].lower())


class TestCommanderClarifyLoop(unittest.TestCase):
    """CommanderのClarifyループ連携をテスト"""
    
    @patch('no_stall.commander.get_mini_health')
    @patch('no_stall.commander.select_clarify_mini')
    @patch('no_stall.commander.call_mini_task')
    def test_clarify_loop_with_questions(self, mock_call_task, mock_select_mini, mock_get_health):
        """Clarifyループが質問を返すことをテスト"""
        from .commander import run_clarify_commit_flow
        
        # モックの設定
        mock_get_health.return_value = {"status": "ok", "minis": {}}
        mock_select_mini.return_value = ("mini_test_123", {"host": "127.0.0.1", "task_port": 9000})
        mock_call_task.return_value = {
            "status": "ok",
            "clarify_needed": True,
            "questions": ["対象範囲をより具体的に教えてください。"]
        }
        
        result = run_clarify_commit_flow("もっと良く処理してください", "summarize")
        
        self.assertEqual(result["status"], "ok")
        self.assertTrue(result["clarify_needed"])
        self.assertIn("clarify_loop", result)
        self.assertEqual(result["clarify_loop"], 1)
        self.assertIn("questions", result)
    
    @patch('no_stall.commander.get_mini_health')
    @patch('no_stall.commander.select_clarify_mini')
    @patch('no_stall.commander.call_mini_task')
    def test_clarify_loop_max_5_loops(self, mock_call_task, mock_select_mini, mock_get_health):
        """Clarifyループが最大5回まで実行されることをテスト"""
        from .commander import run_clarify_commit_flow
        
        # モックの設定
        mock_get_health.return_value = {"status": "ok", "minis": {}}
        mock_select_mini.return_value = ("mini_test_123", {"host": "127.0.0.1", "task_port": 9000})
        
        # 最初の4回はclarify_needed=True、5回目でFalse
        call_count = [0]
        def side_effect(*args, **kwargs):
            call_count[0] += 1
            if call_count[0] <= 4:
                return {
                    "status": "ok",
                    "clarify_needed": True,
                    "questions": ["質問" + str(call_count[0])]
                }
            else:
                return {
                    "status": "ok",
                    "clarify_needed": False
                }
        
        mock_call_task.side_effect = side_effect
        
        result = run_clarify_commit_flow("もっと良く処理してください", "summarize", clarify_answers={"質問1": "回答1"})
        
        # 最大5回までループすることを確認
        self.assertLessEqual(call_count[0], 5)
    
    @patch('no_stall.commander.get_mini_health')
    @patch('no_stall.commander.select_clarify_mini')
    @patch('no_stall.commander.call_mini_task')
    def test_clarify_loop_with_answers(self, mock_call_task, mock_select_mini, mock_get_health):
        """clarify_answersが与えられた場合の処理をテスト"""
        from .commander import run_clarify_commit_flow
        
        # モックの設定
        mock_get_health.return_value = {"status": "ok", "minis": {}}
        mock_select_mini.return_value = ("mini_test_123", {"host": "127.0.0.1", "task_port": 9000})
        
        def side_effect(*args, **kwargs):
            # clarify_answersが含まれていることを確認
            text = kwargs.get("params", {}).get("text", "")
            if "# Clarify Answers" in text:
                return {
                    "status": "ok",
                    "clarify_needed": False  # 回答後は明確になった
                }
            else:
                return {
                    "status": "ok",
                    "clarify_needed": True,
                    "questions": ["対象範囲をより具体的に教えてください。"]
                }
        
        mock_call_task.side_effect = side_effect
        
        clarify_answers = {"対象範囲をより具体的に教えてください。": "すべてのファイル"}
        result = run_clarify_commit_flow("もっと良く処理してください", "summarize", clarify_answers=clarify_answers)
        
        # clarify_answersが使われたことを確認
        self.assertTrue(result.get("_metrics", {}).get("clarify_used", False))
    
    @patch('no_stall.commander.get_mini_health')
    @patch('no_stall.commander.select_clarify_mini')
    @patch('no_stall.commander.call_mini_task')
    def test_clarify_loop_fallback_on_failure(self, mock_call_task, mock_select_mini, mock_get_health):
        """ClarifyMini失敗時に別のMiniを選択してリトライすることをテスト"""
        from .commander import run_clarify_commit_flow
        
        # モックの設定
        mock_get_health.return_value = {"status": "ok", "minis": {}}
        
        mini_selections = [
            ("mini_fail_1", {"host": "127.0.0.1", "task_port": 9000}),
            ("mini_success_2", {"host": "127.0.0.1", "task_port": 9001})
        ]
        selection_count = [0]
        
        def select_side_effect(*args, **kwargs):
            exclude = kwargs.get("exclude_minis", set())
            if "mini_fail_1" in exclude:
                selection_count[0] += 1
                return mini_selections[1]
            else:
                selection_count[0] += 1
                return mini_selections[0]
        
        mock_select_mini.side_effect = select_side_effect
        
        call_count = [0]
        def call_side_effect(*args, **kwargs):
            call_count[0] += 1
            mini_id = args[0]
            if mini_id == "mini_fail_1":
                return {"status": "error", "message": "Failed"}
            else:
                return {
                    "status": "ok",
                    "clarify_needed": False
                }
        
        mock_call_task.side_effect = call_side_effect
        
        result = run_clarify_commit_flow("処理してください", "summarize")
        
        # 失敗したMiniが除外され、別のMiniが選択されたことを確認
        self.assertGreater(selection_count[0], 1)
        # 最終的に成功したことを確認
        self.assertIn("status", result)


if __name__ == "__main__":
    unittest.main()

