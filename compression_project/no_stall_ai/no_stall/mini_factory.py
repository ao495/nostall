"""
mini_factory.py
Mini Factory - Mini自動生成システム

ELO/Synergyデータを基に、新しいMiniインスタンスを自動生成・登録
"""
import json
import uuid
import shutil
import math
from pathlib import Path
from typing import Dict, Any, Optional, List, Iterable, Mapping
from datetime import datetime
import sys

from no_stall_ai.no_stall.structure_astar import SearchResult, astar_search

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]  # no_stall_ai
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# Service Groups定義（generate_service_ids.pyから）
SERVICE_GROUPS = {
    "commander": "S-0001",
    "hub": "S-0002",
    "boot": "S-0003",
    "clarify_mini": "S-0101",
    "fix_mini": "S-0102",
    "check_mini": "S-0103",
    "generate_mini": "S-0104",
    "github_mini": "S-0105",
    "port_watch_mini": "S-0201",
    "network_watch_mini": "S-0202",
    "recovery_mini": "S-0301",
    "recovery_analyzer_mini": "S-0302",
    "error_detect_mini": "S-0401",
    "self_audit_mini": "S-0501",
    "reasoning_log_mini": "S-0601",
    "aggregator_mini": "S-0701",
    "meta_autoheal_optimizer": "S-1001",
}


def generate_instance_id() -> str:
    """ランダムなInstance IDを発行"""
    return "I-" + uuid.uuid4().hex[:8].upper()


class MiniFactory:
    """
    Mini自動生成ファクトリー
    
    ELO/Synergyデータを基に、新しいMiniインスタンスを生成・登録
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Path, optional
            プロジェクトルートディレクトリ（デフォルト: 自動検出）
        """
        self.base_dir = base_dir or BASE
        self.minis_dir = self.base_dir / "no_stall" / "minis"
        self.configs_dir = self.base_dir / "configs"
        self.configs_dir.mkdir(parents=True, exist_ok=True)
    
    def get_elo_synergy_data(self, commander_url: str = "http://127.0.0.1:8200") -> Dict[str, Any]:
        """
        Commander APIからELO/Synergyデータを取得
        
        Parameters
        ----------
        commander_url : str
            Commander APIのURL
        
        Returns
        -------
        Dict[str, Any]
            ELO/Synergyデータ
        """
        import requests
        
        elo_data = {}
        synergy_data = {}
        
        try:
            # ELOデータ取得
            resp = requests.get(f"{commander_url}/api/minis/elo", timeout=5)
            if resp.status_code == 200:
                elo_data = resp.json()
        except Exception:
            pass
        
        try:
            # Synergyデータ取得
            resp = requests.get(f"{commander_url}/api/minis/synergy", timeout=5)
            if resp.status_code == 200:
                synergy_data = resp.json()
        except Exception:
            pass
        
        return {
            "elo": elo_data,
            "synergy": synergy_data
        }
    
    def select_template_by_elo(
        self,
        service_type: str,
        elo_data: Dict[str, Any]
    ) -> Optional[str]:
        """
        ELOデータを基にテンプレートMiniを選択
        
        Parameters
        ----------
        service_type : str
            Service Type（例: "S-0101"）
        elo_data : Dict[str, Any]
            ELOデータ
        
        Returns
        -------
        Optional[str]
            テンプレートMini ID（見つからない場合はNone）
        """
        elo_with_ids = elo_data.get("elo_with_ids", [])
        
        # 同じService TypeでELOが最も高いMiniを選択
        candidates = [
            e for e in elo_with_ids
            if e.get("service_type") == service_type
        ]
        
        if not candidates:
            return None
        
        # ELOでソート
        candidates.sort(key=lambda x: x.get("elo_rating", 0), reverse=True)
        return candidates[0].get("mini_id")
    
    def generate_mini(
        self,
        template_mini_name: str,
        new_mini_name: Optional[str] = None,
        service_type: Optional[str] = None,
        port: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Miniを生成
        
        Parameters
        ----------
        template_mini_name : str
            テンプレートMini名（例: "ClarifyMini"）
        new_mini_name : str, optional
            新しいMini名（指定しない場合は自動生成）
        service_type : str, optional
            Service Type（指定しない場合はテンプレートから継承）
        port : int, optional
            ポート番号（指定しない場合は自動割り当て）
        
        Returns
        -------
        Dict[str, Any]
            生成結果
        """
        # テンプレートMiniのパス
        template_key = template_mini_name.lower().replace("mini", "").replace("_", "")
        template_dir = self.minis_dir / f"{template_key}_mini"
        
        if not template_dir.exists():
            return {
                "status": "error",
                "message": f"Template Mini '{template_mini_name}' not found"
            }
        
        # 新しいMini名を決定
        if not new_mini_name:
            # タイムスタンプベースの名前を生成
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            new_mini_name = f"{template_mini_name}_{timestamp}"
        
        new_mini_key = new_mini_name.lower().replace("mini", "").replace("_", "")
        new_mini_dir = self.minis_dir / f"{new_mini_key}_mini"
        
        if new_mini_dir.exists():
            return {
                "status": "error",
                "message": f"Mini directory '{new_mini_key}_mini' already exists"
            }
        
        # テンプレートをコピー
        try:
            shutil.copytree(template_dir, new_mini_dir)
            
            # service_info.jsonを生成
            instance_id = generate_instance_id()
            
            # Service Typeを決定
            if not service_type:
                # テンプレートのservice_info.jsonから取得
                template_service_info = template_dir / "service_info.json"
                if template_service_info.exists():
                    with open(template_service_info, "r", encoding="utf-8") as f:
                        template_info = json.load(f)
                        service_type = template_info.get("service_type")
            
            if not service_type:
                # SERVICE_GROUPSから取得
                service_type = SERVICE_GROUPS.get(template_key, "S-9999")
            
            service_info = {
                "service_type": service_type,
                "instance_id": instance_id,
                "version": "1.0.0",
                "generated_at": datetime.now().isoformat(),
                "template": template_mini_name
            }
            
            service_info_path = new_mini_dir / "service_info.json"
            with open(service_info_path, "w", encoding="utf-8") as f:
                json.dump(service_info, f, indent=2)
            
            # ポートを決定
            if not port:
                # 新しいMiniのポートを決定（既存の最大ポート+1）
                config_path = self.configs_dir / "commander_config.json"
                if config_path.exists():
                    with open(config_path, "r", encoding="utf-8") as f:
                        config = json.load(f)
                    existing_ports = [c.get("port", 0) for c in config.values() if isinstance(c, dict)]
                    port = max(existing_ports) + 1 if existing_ports else 8300
                else:
                    port = 8300
            
            # commander_config.jsonに追加
            config_path = self.configs_dir / "commander_config.json"
            config = {}
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
            
            config[new_mini_name] = {
                "port": port,
                "url": f"http://127.0.0.1:{port}",
                "service_type": service_type,
                "instance_id": instance_id
            }
            
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            
            return {
                "status": "ok",
                "message": f"Mini '{new_mini_name}' generated successfully",
                "mini_name": new_mini_name,
                "mini_dir": str(new_mini_dir.relative_to(self.base_dir)),
                "service_type": service_type,
                "instance_id": instance_id,
                "port": port,
                "url": f"http://127.0.0.1:{port}"
            }
        
        except Exception as e:
            return {
                "status": "error",
                "message": f"Failed to generate Mini: {e}"
            }
    
    def generate_from_elo(
        self,
        service_type: str,
        commander_url: str = "http://127.0.0.1:8200"
    ) -> Dict[str, Any]:
        """
        ELOデータを基にMiniを生成
        
        Parameters
        ----------
        service_type : str
            Service Type（例: "S-0101"）
        commander_url : str
            Commander APIのURL
        
        Returns
        -------
        Dict[str, Any]
            生成結果
        """
        # ELOデータを取得
        data = self.get_elo_synergy_data(commander_url)
        elo_data = data.get("elo", {})
        
        # テンプレートMiniを選択
        template_mini_id = self.select_template_by_elo(service_type, elo_data)
        
        if not template_mini_id:
            return {
                "status": "error",
                "message": f"No template Mini found for service_type '{service_type}'"
            }
        
        # template_mini_idからMini名を推測（例: "clarify_mini_001" -> "ClarifyMini"）
        template_mini_name = template_mini_id.replace("_mini_001", "").replace("_", "").title() + "Mini"
        
        # Miniを生成
        return self.generate_mini(
            template_mini_name=template_mini_name,
            service_type=service_type
        )

    def generate_structure_candidates(self, mini: Any, intent: str) -> Dict[str, Any]:
        """Generate structure graph from mini candidate.

        Required graph format:
        {
          "nodes": [...],
          "edges": [...],
          "start": "node-id",
          "goal": "node-id"
        }
        """
        if isinstance(mini, dict):
            graph = mini
        elif hasattr(mini, "build_structure") and callable(mini.build_structure):
            graph = mini.build_structure(intent)
        elif callable(mini):
            graph = mini(intent)
        else:
            raise ValueError("mini must be dict/callable/or expose build_structure(intent)")

        self._validate_structure_graph(graph)
        return graph

    def evaluate_structure_path(self, structure_graph: Mapping[str, Any]) -> SearchResult:
        """Evaluate structure graph by A* + Law + drift/sigma."""
        start = structure_graph.get("start")
        goal = structure_graph.get("goal")
        if not isinstance(start, str) or not start:
            raise ValueError("structure_graph.start must be non-empty string")
        if not isinstance(goal, str) or not goal:
            raise ValueError("structure_graph.goal must be non-empty string")
        return astar_search(graph=structure_graph, start_id=start, goal_id=goal)

    def score_structure_route(
        self,
        route: SearchResult,
        weights: Optional[Mapping[str, float]] = None,
    ) -> float:
        """Score route under structure-OS policy."""
        policy = {"cost": 0.5, "sigma": 0.3, "law": 0.2}
        if weights:
            for key in policy:
                if key in weights:
                    policy[key] = float(weights[key])

        if not math.isfinite(route.total_cost):
            return -math.inf

        return (
            -route.total_cost * policy["cost"]
            + route.avg_sigma * policy["sigma"]
            + route.law_score * policy["law"]
        )

    def run_structure_factory(
        self,
        intent: str,
        minis: Iterable[Any],
        weights: Optional[Mapping[str, float]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Run structure-based candidate selection for multiple minis."""
        candidates: List[Dict[str, Any]] = []

        for mini in minis:
            try:
                struct_graph = self.generate_structure_candidates(mini, intent)
                route = self.evaluate_structure_path(struct_graph)
            except Exception:
                continue

            if not route.path:
                continue

            score = self.score_structure_route(route, weights=weights)
            if not math.isfinite(score):
                continue

            candidates.append(
                {
                    "score": score,
                    "mini": mini,
                    "mini_name": getattr(mini, "name", mini.__class__.__name__),
                    "route": route,
                    "graph": struct_graph,
                }
            )

        if not candidates:
            return None
        candidates.sort(key=lambda item: item["score"], reverse=True)
        return candidates[0]

    def _validate_structure_graph(self, graph: Any) -> None:
        if not isinstance(graph, dict):
            raise ValueError("graph must be dict")
        for key in ("nodes", "edges", "start", "goal"):
            if key not in graph:
                raise ValueError(f"graph missing required key: {key}")
        if not isinstance(graph["nodes"], list):
            raise ValueError("graph.nodes must be list")
        if not isinstance(graph["edges"], list):
            raise ValueError("graph.edges must be list")

        ids = {
            node.get("id")
            for node in graph["nodes"]
            if isinstance(node, dict) and isinstance(node.get("id"), str)
        }
        if graph["start"] not in ids:
            raise ValueError("graph.start is not present in nodes")
        if graph["goal"] not in ids:
            raise ValueError("graph.goal is not present in nodes")


def main():
    """テスト用"""
    factory = MiniFactory()
    
    # テスト: ClarifyMiniを生成
    result = factory.generate_from_elo("S-0101")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
