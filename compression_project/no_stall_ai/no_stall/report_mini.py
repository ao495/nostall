"""
report_mini.py
ReportMini - まとめ役

検証結果を1枚のレポートにまとめる
"""
from __future__ import annotations

import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime

logger = logging.getLogger("report_mini")


class ReportMini:
    """
    まとめ役
    
    検証結果を1枚のレポートにまとめる
    """
    
    def __init__(self, output_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        output_dir : Optional[Path]
            レポート出力ディレクトリ
        """
        if output_dir is None:
            base = Path(__file__).resolve().parent.parent
            output_dir = base / "verification_reports"
        
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def generate_report(
        self,
        verification_result: Dict[str, Any],
        format: str = "markdown",
    ) -> str:
        """
        レポートを生成
        
        Parameters
        ----------
        verification_result : Dict[str, Any]
            検証結果
        format : str
            フォーマット（"markdown" or "json"）
        
        Returns
        -------
        str
            レポート文字列
        """
        if format == "markdown":
            return self._generate_markdown_report(verification_result)
        elif format == "json":
            return self._generate_json_report(verification_result)
        else:
            raise ValueError(f"Unknown format: {format}")
    
    def _generate_markdown_report(self, result: Dict[str, Any]) -> str:
        """Markdownレポートを生成"""
        test_summary = result.get("test_summary", {})
        stats_after = result.get("stats_after", {})
        diff = result.get("diff", {})
        
        report_lines = [
            "# NoStall OS 自動検証レポート",
            "",
            f"**生成日時**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "---",
            "",
            "## テスト結果サマリー",
            "",
        ]
        
        # テスト結果
        total = test_summary.get("total", 0)
        success = test_summary.get("success", 0)
        failed = test_summary.get("failed", 0)
        success_rate = test_summary.get("success_rate", 0.0)
        avg_duration = test_summary.get("avg_duration", 0.0)
        
        report_lines.extend([
            f"- **総ループ数**: {total}",
            f"- **成功率**: {success_rate*100:.1f}% ({success}/{total})",
            f"- **失敗数**: {failed}",
            f"- **平均実行時間**: {avg_duration:.2f}秒",
            "",
        ])
        
        # 統計情報
        if stats_after:
            report_lines.extend([
                "---",
                "",
                "## システム統計",
                "",
            ])
            
            # ループ統計
            loop_stats = stats_after.get("loop_stats", {})
            if loop_stats:
                loop_success_rate = loop_stats.get("success_rate", 0.0)
                report_lines.append(f"- **ループ成功率**: {loop_success_rate*100:.1f}%")
            
            # ZeroToken統計
            zero_token_stats = stats_after.get("zero_token_stats", {})
            if zero_token_stats:
                avg_saving = zero_token_stats.get("avg_saving_ratio", 0.0)
                total_saved = zero_token_stats.get("total_saved_tokens", 0)
                report_lines.extend([
                    f"- **ZeroToken削減率**: {avg_saving*100:.1f}%",
                    f"- **総削減トークン数**: {total_saved:,}",
                ])
            
            # Self-Correct統計
            self_correct_stats = stats_after.get("self_correct_stats", {})
            if self_correct_stats:
                recovery_rate = self_correct_stats.get("recovery_rate", 0.0)
                report_lines.append(f"- **Self-Correct成功率**: {recovery_rate*100:.1f}%")
            
            # ReAct Planner統計
            react_planner_stats = stats_after.get("react_planner_stats", {})
            if react_planner_stats:
                avg_plan_steps = react_planner_stats.get("avg_plan_steps", 0.0)
                report_lines.append(f"- **ReAct Planner平均ステップ数**: {avg_plan_steps:.1f}")
            
            # Pattern統計
            pattern_stats = stats_after.get("pattern_stats", {})
            if pattern_stats:
                total_patterns = pattern_stats.get("total_patterns", 0)
                good_patterns = pattern_stats.get("good_patterns", 0)
                report_lines.extend([
                    f"- **総パターン数**: {total_patterns}",
                    f"- **Good Pattern数**: {good_patterns}",
                ])
            
            # GFlowNet統計
            gflownet_stats = stats_after.get("gflownet_stats", {})
            if gflownet_stats and gflownet_stats.get("total_explorations", 0) > 0:
                total_explorations = gflownet_stats.get("total_explorations", 0)
                exploration_success_rate = gflownet_stats.get("exploration_success_rate", 0.0)
                avg_branch_score = gflownet_stats.get("avg_branch_score", 0.0)
                avg_branches = gflownet_stats.get("avg_branches_per_exploration", 0.0)
                report_lines.extend([
                    f"- **GFlowNet探索回数**: {total_explorations}",
                    f"- **探索成功率**: {exploration_success_rate*100:.1f}%",
                    f"- **平均ブランチスコア**: {avg_branch_score:.3f}",
                    f"- **平均ブランチ数/探索**: {avg_branches:.1f}",
                ])
            
            # Miniランキング
            mini_ranking = stats_after.get("mini_ranking", [])
            if mini_ranking:
                report_lines.extend([
                    "",
                    "### Top 5 Mini ランキング",
                    "",
                ])
                for i, mini in enumerate(mini_ranking[:5], 1):
                    mini_name = mini.get("mini_name", "unknown")
                    experience = mini.get("experience", 0.0)
                    report_lines.append(f"{i}. **{mini_name}**: {experience:.1f} exp")
        
        # 差分情報
        if diff:
            report_lines.extend([
                "",
                "---",
                "",
                "## 変化",
                "",
            ])
            
            success_rate_change = diff.get("success_rate_change")
            if success_rate_change is not None:
                sign = "+" if success_rate_change >= 0 else ""
                report_lines.append(f"- **成功率変化**: {sign}{success_rate_change*100:.1f}%")
            
            pattern_growth = diff.get("pattern_growth")
            if pattern_growth is not None:
                sign = "+" if pattern_growth >= 0 else ""
                report_lines.append(f"- **パターン増加**: {sign}{pattern_growth}")
        
        report_lines.extend([
            "",
            "---",
            "",
            "*このレポートは NoStall OS によって自動生成されました*",
        ])
        
        return "\n".join(report_lines)
    
    def _generate_json_report(self, result: Dict[str, Any]) -> str:
        """JSONレポートを生成"""
        return json.dumps(result, indent=2, ensure_ascii=False)
    
    def save_report(
        self,
        verification_result: Dict[str, Any],
        format: str = "markdown",
        filename: Optional[str] = None,
    ) -> Path:
        """
        レポートを保存
        
        Parameters
        ----------
        verification_result : Dict[str, Any]
            検証結果
        format : str
            フォーマット
        filename : Optional[str]
            ファイル名。Noneの場合は自動生成
        
        Returns
        -------
        Path
            保存されたファイルのパス
        """
        report_content = self.generate_report(verification_result, format=format)
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = "md" if format == "markdown" else "json"
            filename = f"verification_report_{timestamp}.{ext}"
        
        file_path = self.output_dir / filename
        file_path.write_text(report_content, encoding="utf-8")
        
        logger.info(f"[ReportMini] Report saved to: {file_path}")
        return file_path

