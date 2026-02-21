"""
swarm_log_viewer.py
アリ構造ログビューアー

アリ構造（Mini大量運用）のログを分かりやすくまとめて表示
- 役割別（Worker/Builder/Scout/Queen/Optimizer）の分類
- パフォーマンスメトリクス
- ログの集約と分析
- 可視化
"""

import json
import requests
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging

logger = logging.getLogger("swarm_log_viewer")


class SwarmLogViewer:
    """
    アリ構造ログビューアー
    
    アリ構造のログを役割別に分類・集約・表示
    """
    
    # アリ構造の役割マッピング
    ROLE_MAPPING = {
        "worker": ["clarify"],
        "builder": ["commit"],
        "scout": ["inspector"],
        "queen": ["reviewer"],
        "optimizer": ["optimizer"],
    }
    
    def __init__(self, hub_api_url: str = "http://127.0.0.1:8100"):
        """
        初期化
        
        Parameters
        ----------
        hub_api_url : str
            Hub APIのURL
        """
        self.hub_api_url = hub_api_url
    
    def get_swarm_status(self) -> Dict[str, Any]:
        """
        アリ構造のステータスを取得
        
        Returns
        -------
        Dict[str, Any]
            アリ構造のステータス
        """
        try:
            # まず /api/minis/list を試す（Hub APIの直接エンドポイント）
            response = requests.get(f"{self.hub_api_url}/api/minis/list", timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "ok":
                    minis = data.get("minis", {})
                else:
                    # フォールバック: /api/minis/status を試す
                    response2 = requests.get(f"{self.hub_api_url}/api/minis/status", timeout=5)
                    if response2.status_code == 200:
                        data2 = response2.json()
                        minis = data2.get("minis", {})
                    else:
                        minis = {}
            else:
                # フォールバック: /api/minis/status を試す
                response2 = requests.get(f"{self.hub_api_url}/api/minis/status", timeout=5)
                if response2.status_code == 200:
                    data2 = response2.json()
                    minis = data2.get("minis", {})
                else:
                    minis = {}
        except Exception as e:
            logger.warning(f"Failed to get mini status: {e}")
            minis = {}
        
        # 役割別に分類
        categorized = self._categorize_by_role(minis)
        
        # 統計情報を計算
        stats = self._calculate_statistics(minis, categorized)
        
        return {
            "total_minis": len(minis),
            "categorized": categorized,
            "statistics": stats,
            "timestamp": datetime.now().isoformat(),
        }
    
    def _categorize_by_role(self, minis: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
        """Miniを役割別に分類"""
        categorized = {
            "worker": [],  # Clarify
            "builder": [],  # Commit
            "scout": [],    # Inspector
            "queen": [],    # Reviewer
            "optimizer": [], # Optimizer
            "other": [],    # その他
        }
        
        for mini_id, mini_info in minis.items():
            role = self._determine_role(mini_id, mini_info)
            categorized[role].append({
                "mini_id": mini_id,
                **mini_info,
            })
        
        return categorized
    
    def _determine_role(self, mini_id: str, mini_info: Dict[str, Any]) -> str:
        """Miniの役割を判定"""
        mini_id_lower = mini_id.lower()
        
        # Hub APIから取得したroleフィールドを確認
        hub_role = mini_info.get("role", "").lower()
        if hub_role:
            # Hub APIのroleをswarm_log_viewerのroleにマッピング
            role_mapping = {
                "clarification_specialist": "worker",
                "commit_specialist": "builder",
                "finalize_specialist": "builder",
                "judge_specialist": "queen",
                "code_specialist": "builder",
                "general_mini": "other",
            }
            if hub_role in role_mapping:
                return role_mapping[hub_role]
        
        # 役割マッピングから判定
        for role, keywords in self.ROLE_MAPPING.items():
            for keyword in keywords:
                if keyword in mini_id_lower:
                    return role
        
        # プロファイルから判定
        profile = mini_info.get("profile", {})
        mini_type = profile.get("mini_type", "").lower()
        role_from_profile = profile.get("role", "").lower()
        
        for role, keywords in self.ROLE_MAPPING.items():
            for keyword in keywords:
                if keyword in mini_type or keyword in role_from_profile:
                    return role
        
        return "other"
    
    def _calculate_statistics(
        self,
        minis: Dict[str, Any],
        categorized: Dict[str, List[Dict[str, Any]]],
    ) -> Dict[str, Any]:
        """統計情報を計算"""
        stats = {
            "by_role": {},
            "by_status": Counter(),
            "total_latency": 0.0,
            "avg_latency": 0.0,
            "total_uptime": 0.0,
            "avg_uptime": 0.0,
        }
        
        # 役割別統計
        for role, mini_list in categorized.items():
            if mini_list:
                # Hub APIのステータス（idle/busy/error）をswarm_log_viewerのステータス（active/idle/stale）にマッピング
                active_count = sum(1 for m in mini_list if m.get("status") in ["active", "idle", "busy"])
                idle_count = sum(1 for m in mini_list if m.get("status") == "idle")
                stale_count = sum(1 for m in mini_list if m.get("status") in ["stale", "error", "unknown"])
                
                latencies = [m.get("delay_sec", 0) * 1000 for m in mini_list if m.get("delay_sec")]
                avg_latency = sum(latencies) / len(latencies) if latencies else 0.0
                
                uptimes = [m.get("uptime_hours", 0) for m in mini_list if m.get("uptime_hours")]
                avg_uptime = sum(uptimes) / len(uptimes) if uptimes else 0.0
                
                # ヘルススコアを計算
                health_score = 0.0
                if len(mini_list) > 0:
                    active_ratio = active_count / len(mini_list)
                    stale_ratio = stale_count / len(mini_list)
                    health_score = max(0.0, active_ratio - stale_ratio * 2)
                
                stats["by_role"][role] = {
                    "count": len(mini_list),
                    "active": active_count,
                    "idle": idle_count,
                    "stale": stale_count,
                    "avg_latency_ms": avg_latency,
                    "avg_uptime_hours": avg_uptime,
                    "health_score": health_score,
                }
        
        # ステータス別統計（Hub APIのステータスを正規化）
        for mini_info in minis.values():
            status = mini_info.get("status", "unknown")
            # Hub APIのステータスを正規化
            if status in ["idle", "busy"]:
                normalized_status = "active"
            elif status in ["error", "unknown"]:
                normalized_status = "stale"
            else:
                normalized_status = status
            stats["by_status"][normalized_status] += 1
        
        # 全体統計
        all_latencies = [
            m.get("delay_sec", 0) * 1000
            for m in minis.values()
            if m.get("delay_sec")
        ]
        if all_latencies:
            stats["total_latency"] = sum(all_latencies)
            stats["avg_latency"] = sum(all_latencies) / len(all_latencies)
        
        all_uptimes = [
            m.get("uptime_hours", 0)
            for m in minis.values()
            if m.get("uptime_hours")
        ]
        if all_uptimes:
            stats["total_uptime"] = sum(all_uptimes)
            stats["avg_uptime"] = sum(all_uptimes) / len(all_uptimes)
        
        return stats
    
    def get_role_performance(self, role: str) -> Dict[str, Any]:
        """
        特定の役割のパフォーマンスを取得
        
        Parameters
        ----------
        role : str
            役割（worker, builder, scout, queen, optimizer）
        
        Returns
        -------
        Dict[str, Any]
            パフォーマンス情報
        """
        status = self.get_swarm_status()
        categorized = status["categorized"]
        
        if role not in categorized:
            return {
                "role": role,
                "minis": [],
                "performance": {},
            }
        
        mini_list = categorized[role]
        
        # パフォーマンス指標を計算
        performance = {
            "total_count": len(mini_list),
            "active_count": sum(1 for m in mini_list if m.get("status") == "active"),
            "idle_count": sum(1 for m in mini_list if m.get("status") == "idle"),
            "stale_count": sum(1 for m in mini_list if m.get("status") == "stale"),
            "avg_latency_ms": 0.0,
            "avg_uptime_hours": 0.0,
            "health_score": 0.0,
        }
        
        if mini_list:
            latencies = [m.get("delay_sec", 0) * 1000 for m in mini_list if m.get("delay_sec")]
            performance["avg_latency_ms"] = sum(latencies) / len(latencies) if latencies else 0.0
            
            uptimes = [m.get("uptime_hours", 0) for m in mini_list if m.get("uptime_hours")]
            performance["avg_uptime_hours"] = sum(uptimes) / len(uptimes) if uptimes else 0.0
            
            # ヘルススコア（0.0-1.0）
            active_ratio = performance["active_count"] / performance["total_count"]
            stale_ratio = performance["stale_count"] / performance["total_count"]
            performance["health_score"] = max(0.0, active_ratio - stale_ratio * 2)
        
        return {
            "role": role,
            "minis": mini_list,
            "performance": performance,
        }
    
    def generate_summary_report(self) -> str:
        """
        サマリーレポートを生成
        
        Returns
        -------
        str
            Markdown形式のレポート
        """
        status = self.get_swarm_status()
        categorized = status["categorized"]
        stats = status["statistics"]
        
        report_lines = []
        report_lines.append("# 🐜 アリ構造（Swarm）ステータスレポート")
        report_lines.append(f"\n生成時刻: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report_lines.append(f"\n## 📊 全体統計")
        report_lines.append(f"- 総Mini数: {status['total_minis']}体")
        report_lines.append(f"- 平均レイテンシ: {stats['avg_latency']:.2f}ms")
        report_lines.append(f"- 平均稼働時間: {stats['avg_uptime']:.2f}時間")
        
        report_lines.append(f"\n### ステータス別")
        for status_name, count in stats["by_status"].items():
            report_lines.append(f"- {status_name}: {count}体")
        
        report_lines.append(f"\n## 🐜 役割別ステータス")
        
        role_names = {
            "worker": "👷 Worker (Clarify)",
            "builder": "🏗️ Builder (Commit)",
            "scout": "🔍 Scout (Inspector)",
            "queen": "👑 Queen (Reviewer)",
            "optimizer": "⚡ Optimizer",
            "other": "❓ Other",
        }
        
        for role, role_name in role_names.items():
            if role in stats["by_role"]:
                role_stats = stats["by_role"][role]
                report_lines.append(f"\n### {role_name}")
                report_lines.append(f"- 総数: {role_stats['count']}体")
                report_lines.append(f"- アクティブ: {role_stats['active']}体")
                report_lines.append(f"- アイドル: {role_stats['idle']}体")
                report_lines.append(f"- 異常: {role_stats['stale']}体")
                report_lines.append(f"- 平均レイテンシ: {role_stats['avg_latency_ms']:.2f}ms")
                report_lines.append(f"- 平均稼働時間: {role_stats['avg_uptime_hours']:.2f}時間")
                
                # ヘルススコア
                health_score = role_stats.get("health_score", 0.0)
                if health_score >= 0.8:
                    health_status = "✅ 良好"
                elif health_score >= 0.5:
                    health_status = "⚠️ 注意"
                else:
                    health_status = "❌ 要確認"
                report_lines.append(f"- ヘルス: {health_status} (スコア: {health_score:.2f})")
                
                # 詳細な分析
                if role_stats['stale'] > 0:
                    report_lines.append(f"  ⚠️ {role_stats['stale']}個のMiniが異常状態です")
                if role_stats['active'] / role_stats['count'] < 0.5:
                    report_lines.append(f"  ⚠️ アクティブ率が低いです（{role_stats['active']}/{role_stats['count']}）")
        
        report_lines.append(f"\n## 📋 詳細一覧")
        
        for role, role_name in role_names.items():
            if role in categorized and categorized[role]:
                report_lines.append(f"\n### {role_name}")
                for mini in categorized[role][:10]:  # 最大10件
                    mini_id = mini["mini_id"]
                    mini_status = mini.get("status", "unknown")
                    latency = mini.get("delay_sec", 0) * 1000
                    uptime = mini.get("uptime_hours", 0)
                    
                    status_icon = "✅" if mini_status == "active" else "⚠️" if mini_status == "idle" else "❌"
                    report_lines.append(
                        f"- {status_icon} **{mini_id}**: "
                        f"ステータス={mini_status}, "
                        f"レイテンシ={latency:.1f}ms, "
                        f"稼働時間={uptime:.2f}時間"
                    )
                
                if len(categorized[role]) > 10:
                    report_lines.append(f"- ... 他 {len(categorized[role]) - 10}件")
        
        return "\n".join(report_lines)
    
    def print_status_log(self) -> None:
        """
        アリ構造のステータスを分かりやすくログ出力
        
        コンソールに構造化されたログを出力して、
        アリ構造がうまく動いているかを確認しやすくする
        """
        status = self.get_swarm_status()
        categorized = status["categorized"]
        stats = status["statistics"]
        
        # ヘッダー
        print("\n" + "=" * 80)
        print("🐜 アリ構造（Swarm）ステータスログ")
        print("=" * 80)
        print(f"📅 取得時刻: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()
        
        # 全体統計
        print("📊 【全体統計】")
        print(f"  総Mini数: {status['total_minis']}体")
        print(f"  平均レイテンシ: {stats['avg_latency']:.2f}ms")
        print(f"  平均稼働時間: {stats['avg_uptime']:.2f}時間")
        print()
        
        # ステータス別統計
        print("📈 【ステータス別】")
        for status_name, count in stats["by_status"].items():
            icon = "✅" if status_name == "active" else "⚠️" if status_name == "idle" else "❌" if status_name == "stale" else "ℹ️"
            print(f"  {icon} {status_name}: {count}体")
        print()
        
        # 役割別ステータス
        print("🐜 【役割別ステータス】")
        print("-" * 80)
        
        role_names = {
            "worker": "👷 Worker (Clarify)",
            "builder": "🏗️ Builder (Commit)",
            "scout": "🔍 Scout (Inspector)",
            "queen": "👑 Queen (Reviewer)",
            "optimizer": "⚡ Optimizer",
            "other": "❓ Other",
        }
        
        for role, role_name in role_names.items():
            if role not in stats["by_role"]:
                continue
                
            role_stats = stats["by_role"][role]
            
            # ヘルススコアに基づく表示
            health_score = role_stats.get("health_score", 0.0)
            if health_score >= 0.8:
                health_icon = "✅"
                health_text = "良好"
            elif health_score >= 0.5:
                health_icon = "⚠️"
                health_text = "注意"
            else:
                health_icon = "❌"
                health_text = "要確認"
            
            print(f"\n{role_name}")
            print(f"  📊 総数: {role_stats['count']}体")
            print(f"  ✅ アクティブ: {role_stats['active']}体")
            print(f"  ⏸️  アイドル: {role_stats['idle']}体")
            print(f"  ❌ 異常: {role_stats['stale']}体")
            print(f"  ⚡ 平均レイテンシ: {role_stats['avg_latency_ms']:.2f}ms")
            print(f"  ⏱️  平均稼働時間: {role_stats['avg_uptime_hours']:.2f}時間")
            print(f"  {health_icon} ヘルス: {health_text} (スコア: {health_score:.2f})")
            
            # 警告メッセージ
            warnings = []
            if role_stats['stale'] > 0:
                warnings.append(f"⚠️ {role_stats['stale']}個のMiniが異常状態")
            if role_stats['count'] > 0 and role_stats['active'] / role_stats['count'] < 0.5:
                warnings.append(f"⚠️ アクティブ率が低い ({role_stats['active']}/{role_stats['count']})")
            if role_stats['avg_latency_ms'] > 1000:
                warnings.append(f"⚠️ レイテンシが高い ({role_stats['avg_latency_ms']:.2f}ms)")
            
            if warnings:
                print(f"  ⚠️ 【警告】")
                for warning in warnings:
                    print(f"     {warning}")
        
        print()
        print("-" * 80)
        
        # 詳細一覧（異常がある場合のみ）
        has_issues = any(
            stats["by_role"].get(role, {}).get("stale", 0) > 0
            for role in role_names.keys()
        )
        
        if has_issues:
            print("\n🔍 【異常Mini詳細】")
            for role, role_name in role_names.items():
                if role not in categorized or not categorized[role]:
                    continue
                
                stale_minis = [m for m in categorized[role] if m.get("status") in ["stale", "error", "unknown"]]
                if stale_minis:
                    print(f"\n{role_name} - 異常Mini:")
                    for mini in stale_minis[:5]:  # 最大5件
                        mini_id = mini["mini_id"]
                        latency = mini.get("delay_sec", 0) * 1000
                        uptime = mini.get("uptime_hours", 0)
                        last_heartbeat = mini.get("last_heartbeat") or mini.get("last_seen", "-")
                        print(f"  ❌ {mini_id}")
                        print(f"     レイテンシ: {latency:.1f}ms, 稼働時間: {uptime:.2f}時間")
                        print(f"     最終ハートビート: {last_heartbeat}")
        
        # フッター
        print()
        print("=" * 80)
        print("✅ ログ出力完了")
        print("=" * 80)
        print()
    
    def get_health_summary(self) -> Dict[str, Any]:
        """
        アリ構造のヘルスサマリーを取得
        
        Returns
        -------
        Dict[str, Any]
            ヘルスサマリー情報
        """
        status = self.get_swarm_status()
        stats = status["statistics"]
        
        # 全体のヘルススコアを計算
        total_minis = status["total_minis"]
        active_count = stats["by_status"].get("active", 0)
        stale_count = stats["by_status"].get("stale", 0)
        
        overall_health_score = 0.0
        if total_minis > 0:
            active_ratio = active_count / total_minis
            stale_ratio = stale_count / total_minis
            overall_health_score = max(0.0, active_ratio - stale_ratio * 2)
        
        # ヘルスレベル判定
        if overall_health_score >= 0.8:
            health_level = "良好"
            health_icon = "✅"
        elif overall_health_score >= 0.5:
            health_level = "注意"
            health_icon = "⚠️"
        else:
            health_level = "要確認"
            health_icon = "❌"
        
        # 役割別のヘルス状況
        role_health = {}
        for role, role_stats in stats["by_role"].items():
            role_health[role] = {
                "health_score": role_stats.get("health_score", 0.0),
                "has_issues": role_stats.get("stale", 0) > 0 or (
                    role_stats.get("count", 0) > 0 and
                    role_stats.get("active", 0) / role_stats.get("count", 1) < 0.5
                ),
            }
        
        return {
            "overall_health_score": overall_health_score,
            "health_level": health_level,
            "health_icon": health_icon,
            "total_minis": total_minis,
            "active_count": active_count,
            "stale_count": stale_count,
            "role_health": role_health,
            "timestamp": status["timestamp"],
        }


app = FastAPI(title="Swarm Log Viewer")


@app.get("/api/swarm/status")
async def get_swarm_status():
    """アリ構造のステータスを取得"""
    viewer = SwarmLogViewer()
    return viewer.get_swarm_status()


@app.get("/api/swarm/role/{role}")
async def get_role_performance(role: str):
    """特定の役割のパフォーマンスを取得"""
    viewer = SwarmLogViewer()
    return viewer.get_role_performance(role)


@app.get("/api/swarm/summary")
async def get_summary_report():
    """サマリーレポートを取得"""
    viewer = SwarmLogViewer()
    report = viewer.generate_summary_report()
    return {
        "report": report,
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/api/swarm/health")
async def get_health_summary():
    """ヘルスサマリーを取得"""
    viewer = SwarmLogViewer()
    return viewer.get_health_summary()

