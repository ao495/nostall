"""
auto_reinvest_mini.py
Auto Reinvest Mini - 自動再投資システム

売上データを分析して、開発・API費用・貯蓄などに再配分
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone

logger = logging.getLogger("auto_reinvest_mini")


class AutoReinvestMini:
    """
    自動再投資Mini
    
    売上データを分析して、開発・API費用・貯蓄などに再配分
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        
        self.base_dir = Path(base_dir)
        self.sales_logs_dir = self.base_dir / "logs" / "sales"
        self.reinvest_logs_dir = self.base_dir / "logs" / "reinvest"
        self.reinvest_logs_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_latest_sales_report(self) -> Optional[Path]:
        """
        最新の売上レポートを取得
        
        Returns
        -------
        Optional[Path]
            最新の売上レポートファイル（存在しない場合はNone）
        """
        if not self.sales_logs_dir.exists():
            return None
        
        # sales_report_*.jsonファイルを検索
        report_files = list(self.sales_logs_dir.glob("sales_report_*.json"))
        if not report_files:
            return None
        
        # 最新のファイルを取得（タイムスタンプでソート）
        latest_file = max(report_files, key=lambda p: p.stat().st_mtime)
        return latest_file
    
    def analyze_profit(
        self,
        sales_data: Optional[Dict[str, Any]] = None,
        api_cost_ratio: float = 0.2,
        infra_cost_ratio: float = 0.1
    ) -> Dict[str, Any]:
        """
        売上データから純利益を計算
        
        Parameters
        ----------
        sales_data : Optional[Dict[str, Any]]
            売上データ（指定しない場合は最新レポートから読み込み）
        api_cost_ratio : float
            API費用の割合（デフォルト: 0.2 = 20%）
        infra_cost_ratio : float
            インフラ費用の割合（デフォルト: 0.1 = 10%）
        
        Returns
        -------
        Dict[str, Any]
            利益分析結果
        """
        try:
            # 売上データを取得
            if sales_data is None:
                sales_report_path = self._get_latest_sales_report()
                if not sales_report_path:
                    return {
                        "status": "no_sales_data",
                        "message": "No sales report found"
                    }
                
                with open(sales_report_path, "r", encoding="utf-8") as f:
                    sales_data = json.load(f)
            
            # 売上サマリーを取得
            summary = sales_data.get("summary", {})
            total_sales = summary.get("total_sales", 0)
            
            if total_sales == 0:
                return {
                    "status": "no_sales",
                    "message": "No sales in the period",
                    "total_sales": 0,
                    "profit": 0
                }
            
            # コストを計算
            api_cost = total_sales * api_cost_ratio
            infra_cost = total_sales * infra_cost_ratio
            total_cost = api_cost + infra_cost
            
            # 純利益を計算
            profit = total_sales - total_cost
            
            return {
                "status": "ok",
                "message": "Profit analysis completed",
                "total_sales": round(total_sales, 2),
                "api_cost": round(api_cost, 2),
                "infra_cost": round(infra_cost, 2),
                "total_cost": round(total_cost, 2),
                "profit": round(profit, 2),
                "profit_margin": round((profit / total_sales * 100) if total_sales > 0 else 0, 2)
            }
            
        except Exception as e:
            logger.error(f"[AutoReinvestMini] Profit analysis error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Profit analysis failed: {str(e)}",
                "error_type": "analysis_error"
            }
    
    def allocate_budget(
        self,
        profit: float,
        reinvest_ratio: float = 0.5,
        reserve_ratio: float = 0.3,
        experiment_ratio: float = 0.2
    ) -> Dict[str, Any]:
        """
        利益を自動配分
        
        Parameters
        ----------
        profit : float
            純利益
        reinvest_ratio : float
            開発再投資の割合（デフォルト: 0.5 = 50%）
        reserve_ratio : float
            貯蓄の割合（デフォルト: 0.3 = 30%）
        experiment_ratio : float
            実験予算の割合（デフォルト: 0.2 = 20%）
        
        Returns
        -------
        Dict[str, Any]
            配分結果
        """
        try:
            # 比率の合計を確認
            total_ratio = reinvest_ratio + reserve_ratio + experiment_ratio
            if abs(total_ratio - 1.0) > 0.01:
                logger.warning(f"[AutoReinvestMini] Budget allocation ratios don't sum to 1.0: {total_ratio}")
                # 正規化
                reinvest_ratio /= total_ratio
                reserve_ratio /= total_ratio
                experiment_ratio /= total_ratio
            
            # 配分を計算
            reinvest_dev = profit * reinvest_ratio
            reserve_fund = profit * reserve_ratio
            experiment_budget = profit * experiment_ratio
            
            return {
                "status": "ok",
                "message": "Budget allocation completed",
                "reinvest_dev": round(reinvest_dev, 2),
                "reserve_fund": round(reserve_fund, 2),
                "experiment_budget": round(experiment_budget, 2),
                "total_allocated": round(reinvest_dev + reserve_fund + experiment_budget, 2),
                "allocation_ratios": {
                    "reinvest": reinvest_ratio,
                    "reserve": reserve_ratio,
                    "experiment": experiment_ratio
                }
            }
            
        except Exception as e:
            logger.error(f"[AutoReinvestMini] Budget allocation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Budget allocation failed: {str(e)}",
                "error_type": "allocation_error"
            }
    
    def generate_report(
        self,
        analysis: Dict[str, Any],
        allocation: Dict[str, Any],
        sales_data: Optional[Dict[str, Any]] = None
    ) -> Optional[Path]:
        """
        再投資レポートを生成
        
        Parameters
        ----------
        analysis : Dict[str, Any]
            利益分析結果
        allocation : Dict[str, Any]
            配分結果
        sales_data : Optional[Dict[str, Any]]
            売上データ（詳細）
        
        Returns
        -------
        Optional[Path]
            レポートファイルのパス（失敗時はNone）
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_file = self.reinvest_logs_dir / f"reinvest_report_{timestamp}.json"
            
            report_data = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "analysis": analysis,
                "allocation": allocation,
                "sales_data": sales_data
            }
            
            with open(report_file, "w", encoding="utf-8") as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"[AutoReinvestMini] Reinvest report saved to {report_file}")
            return report_file
            
        except Exception as e:
            logger.warning(f"[AutoReinvestMini] Failed to generate report: {e}")
            return None
    
    def reinvest(
        self,
        sales_data: Optional[Dict[str, Any]] = None,
        api_cost_ratio: float = 0.2,
        infra_cost_ratio: float = 0.1,
        reinvest_ratio: float = 0.5,
        reserve_ratio: float = 0.3,
        experiment_ratio: float = 0.2
    ) -> Dict[str, Any]:
        """
        自動再投資を実行（一括処理）
        
        Parameters
        ----------
        sales_data : Optional[Dict[str, Any]]
            売上データ（指定しない場合は最新レポートから読み込み）
        api_cost_ratio : float
            API費用の割合
        infra_cost_ratio : float
            インフラ費用の割合
        reinvest_ratio : float
            開発再投資の割合
        reserve_ratio : float
            貯蓄の割合
        experiment_ratio : float
            実験予算の割合
        
        Returns
        -------
        Dict[str, Any]
            再投資結果
        """
        try:
            # 利益分析
            analysis = self.analyze_profit(
                sales_data=sales_data,
                api_cost_ratio=api_cost_ratio,
                infra_cost_ratio=infra_cost_ratio
            )
            
            if analysis.get("status") != "ok":
                return analysis
            
            profit = analysis.get("profit", 0)
            
            if profit <= 0:
                return {
                    "status": "no_profit",
                    "message": "No profit to reinvest",
                    "analysis": analysis
                }
            
            # 予算配分
            allocation = self.allocate_budget(
                profit=profit,
                reinvest_ratio=reinvest_ratio,
                reserve_ratio=reserve_ratio,
                experiment_ratio=experiment_ratio
            )
            
            if allocation.get("status") != "ok":
                return allocation
            
            # レポート生成
            report_path = self.generate_report(analysis, allocation, sales_data)
            
            return {
                "status": "ok",
                "message": "Auto reinvest completed",
                "analysis": analysis,
                "allocation": allocation,
                "report_path": str(report_path) if report_path else None
            }
            
        except Exception as e:
            logger.error(f"[AutoReinvestMini] Auto reinvest error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Auto reinvest failed: {str(e)}",
                "error_type": "reinvest_error"
            }



