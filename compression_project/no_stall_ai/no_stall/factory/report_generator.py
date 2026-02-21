"""
report_generator.py
経営レポート自動生成システム

Factory Layerの活動を集計し、週次・月次レポートを自動生成
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta
from collections import defaultdict

logger = logging.getLogger("report_generator")


class ReportGenerator:
    """
    経営レポート自動生成システム
    
    Factory Layerの活動を集計し、週次・月次レポートを生成
    """
    
    def __init__(self, base_dir: Optional[Path] = None, factory_hub: Optional[Any] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        factory_hub : Optional[Any]
            Factory Hubインスタンス（実行履歴取得用）
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        
        self.base_dir = Path(base_dir)
        self.logs_dir = self.base_dir / "logs"
        self.reports_dir = self.base_dir / "logs" / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.factory_hub = factory_hub
    
    def _load_execution_history(self) -> List[Dict[str, Any]]:
        """
        実行履歴を読み込む
        
        Returns
        -------
        List[Dict[str, Any]]
            実行履歴リスト
        """
        history = []
        
        # Factory Hubから実行履歴を取得（優先）
        if self.factory_hub and hasattr(self.factory_hub, 'execution_history'):
            history.extend(self.factory_hub.execution_history)
        
        # パターンレジストリから実行履歴を取得（補完）
        pattern_registry_path = self.base_dir / "pattern_registry.json"
        if pattern_registry_path.exists():
            try:
                with open(pattern_registry_path, "r", encoding="utf-8") as f:
                    registry = json.load(f)
                    # Factory Layer関連のパターンを抽出
                    for pattern in registry.get("patterns", []):
                        if pattern.get("category") == "factory" or "factory" in str(pattern.get("metadata", {})):
                            # 重複を避ける
                            pattern_id = pattern.get("id") or pattern.get("hash")
                            if not any(h.get("id") == pattern_id or h.get("hash") == pattern_id for h in history):
                                history.append(pattern)
            except Exception as e:
                logger.warning(f"[ReportGenerator] Failed to load pattern registry: {e}")
        
        return history
    
    def _load_sales_data(self, period_days: int = 7) -> Dict[str, Any]:
        """
        売上データを読み込む
        
        Parameters
        ----------
        period_days : int
            取得期間（日数）
        
        Returns
        -------
        Dict[str, Any]
            売上データ
        """
        sales_logs_dir = self.base_dir / "logs" / "sales"
        if not sales_logs_dir.exists():
            return {}
        
        # 最新の売上レポートを取得
        sales_reports = list(sales_logs_dir.glob("sales_report_*.json"))
        if not sales_reports:
            return {}
        
        latest_report = max(sales_reports, key=lambda p: p.stat().st_mtime)
        
        try:
            with open(latest_report, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"[ReportGenerator] Failed to load sales data: {e}")
            return {}
    
    def _load_reinvest_data(self) -> Dict[str, Any]:
        """
        再投資データを読み込む
        
        Returns
        -------
        Dict[str, Any]
            再投資データ
        """
        reinvest_logs_dir = self.base_dir / "logs" / "reinvest"
        if not reinvest_logs_dir.exists():
            return {}
        
        # 最新の再投資レポートを取得
        reinvest_reports = list(reinvest_logs_dir.glob("reinvest_report_*.json"))
        if not reinvest_reports:
            return {}
        
        latest_report = max(reinvest_reports, key=lambda p: p.stat().st_mtime)
        
        try:
            with open(latest_report, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"[ReportGenerator] Failed to load reinvest data: {e}")
            return {}
    
    def _count_good_patterns(self, period_days: int = 7) -> int:
        """
        GoodPatternの増加数をカウント
        
        Parameters
        ----------
        period_days : int
            取得期間（日数）
        
        Returns
        -------
        int
            GoodPatternの増加数
        """
        pattern_registry_path = self.base_dir / "pattern_registry.json"
        if not pattern_registry_path.exists():
            return 0
        
        try:
            with open(pattern_registry_path, "r", encoding="utf-8") as f:
                registry = json.load(f)
            
            # 期間内のGoodPatternをカウント
            cutoff_date = datetime.now(timezone.utc) - timedelta(days=period_days)
            good_patterns = registry.get("good_patterns", [])
            
            count = 0
            for pattern in good_patterns:
                pattern_date_str = pattern.get("timestamp", "")
                if pattern_date_str:
                    try:
                        pattern_date = datetime.fromisoformat(pattern_date_str.replace("Z", "+00:00"))
                        if pattern_date >= cutoff_date:
                            count += 1
                    except Exception:
                        pass
            
            return count
            
        except Exception as e:
            logger.warning(f"[ReportGenerator] Failed to count good patterns: {e}")
            return 0
    
    def generate_weekly_report(self) -> Dict[str, Any]:
        """
        週次レポートを生成
        
        Returns
        -------
        Dict[str, Any]
            週次レポートデータ
        """
        period_days = 7
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(days=period_days)
        
        # 実行履歴を集計
        history = self._load_execution_history()
        
        # 操作タイプ別の統計
        operations_by_type = defaultdict(int)
        successful_operations = 0
        failed_operations = 0
        total_operations = 0
        
        for entry in history:
            operation = entry.get("operation", "unknown")
            status = entry.get("status", "unknown")
            
            operations_by_type[operation] += 1
            total_operations += 1
            
            if status == "ok":
                successful_operations += 1
            else:
                failed_operations += 1
        
        # 売上データ
        sales_data = self._load_sales_data(period_days=period_days)
        sales_summary = sales_data.get("summary", {})
        total_sales = sales_summary.get("total_sales", 0)
        transaction_count = sales_summary.get("transaction_count", 0)
        
        # 再投資データ
        reinvest_data = self._load_reinvest_data()
        reinvest_allocation = reinvest_data.get("allocation", {})
        reinvest_dev = reinvest_allocation.get("reinvest_dev", 0)
        reserve_fund = reinvest_allocation.get("reserve_fund", 0)
        experiment_budget = reinvest_allocation.get("experiment_budget", 0)
        
        # GoodPattern増加数
        good_patterns_added = self._count_good_patterns(period_days=period_days)
        
        # 成功率
        success_rate = (successful_operations / total_operations * 100) if total_operations > 0 else 0.0
        
        report = {
            "period": "weekly",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "operations": {
                "total": total_operations,
                "successful": successful_operations,
                "failed": failed_operations,
                "success_rate": round(success_rate, 2),
                "by_type": dict(operations_by_type)
            },
            "sales": {
                "total_sales": round(total_sales, 2),
                "transaction_count": transaction_count,
                "average_amount": round(total_sales / transaction_count, 2) if transaction_count > 0 else 0
            },
            "reinvestment": {
                "reinvest_dev": round(reinvest_dev, 2),
                "reserve_fund": round(reserve_fund, 2),
                "experiment_budget": round(experiment_budget, 2),
                "total_reinvested": round(reinvest_dev + reserve_fund + experiment_budget, 2)
            },
            "learning": {
                "good_patterns_added": good_patterns_added
            }
        }
        
        return report
    
    def format_slack_message(self, report: Dict[str, Any]) -> str:
        """
        レポートをSlack形式のメッセージにフォーマット
        
        Parameters
        ----------
        report : Dict[str, Any]
            レポートデータ
        
        Returns
        -------
        str
            Slack形式のメッセージ
        """
        period = report.get("period", "weekly")
        period_label = "週次" if period == "weekly" else "月次"
        
        operations = report.get("operations", {})
        sales = report.get("sales", {})
        reinvestment = report.get("reinvestment", {})
        learning = report.get("learning", {})
        
        message = f"📊 *NoStall {period_label}経営レポート*\n\n"
        
        # 操作統計
        message += f"*⚙️ 操作統計*\n"
        message += f"総操作数: {operations.get('total', 0)}件\n"
        message += f"成功率: {operations.get('success_rate', 0)}%\n"
        message += f"成功: {operations.get('successful', 0)}件 / 失敗: {operations.get('failed', 0)}件\n\n"
        
        # 操作タイプ別
        ops_by_type = operations.get("by_type", {})
        if ops_by_type:
            message += "*操作タイプ別:*\n"
            for op_type, count in sorted(ops_by_type.items(), key=lambda x: x[1], reverse=True)[:5]:
                message += f"  • {op_type}: {count}件\n"
            message += "\n"
        
        # 売上
        message += f"*💰 売上*\n"
        message += f"総売上: ¥{sales.get('total_sales', 0):,.0f}\n"
        message += f"取引数: {sales.get('transaction_count', 0)}件\n"
        if sales.get('average_amount', 0) > 0:
            message += f"平均単価: ¥{sales.get('average_amount', 0):,.0f}\n"
        message += "\n"
        
        # 再投資
        message += f"*🔄 再投資*\n"
        message += f"開発再投資: ¥{reinvestment.get('reinvest_dev', 0):,.0f}\n"
        message += f"貯蓄: ¥{reinvestment.get('reserve_fund', 0):,.0f}\n"
        message += f"実験予算: ¥{reinvestment.get('experiment_budget', 0):,.0f}\n"
        message += f"合計: ¥{reinvestment.get('total_reinvested', 0):,.0f}\n"
        message += "\n"
        
        # 学習
        message += f"*🧠 学習*\n"
        message += f"GoodPattern追加: +{learning.get('good_patterns_added', 0)}件\n"
        message += "\n"
        
        # 期間
        start_date = report.get("start_date", "")
        end_date = report.get("end_date", "")
        if start_date and end_date:
            try:
                start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
                end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                message += f"*期間:* {start.strftime('%Y-%m-%d')} ～ {end.strftime('%Y-%m-%d')}\n"
            except Exception:
                pass
        
        return message
    
    def save_report(self, report: Dict[str, Any]) -> Path:
        """
        レポートをファイルに保存
        
        Parameters
        ----------
        report : Dict[str, Any]
            レポートデータ
        
        Returns
        -------
        Path
            保存されたファイルのパス
        """
        period = report.get("period", "weekly")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        report_file = self.reports_dir / f"{period}_report_{timestamp}.json"
        
        with open(report_file, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[ReportGenerator] Report saved to {report_file}")
        return report_file
    
    def generate_and_save_weekly_report(self) -> Dict[str, Any]:
        """
        週次レポートを生成して保存
        
        Returns
        -------
        Dict[str, Any]
            レポートデータと保存パス
        """
        report = self.generate_weekly_report()
        report_path = self.save_report(report)
        
        return {
            "status": "ok",
            "report": report,
            "report_path": str(report_path),
            "slack_message": self.format_slack_message(report)
        }



