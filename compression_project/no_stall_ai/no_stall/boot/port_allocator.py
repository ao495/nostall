"""
port_allocator.py
ポート割り当てモジュール

Phase 2: ポートチェック & 割り当て
- Commander / Hub / Minis のポート確認
- 埋まっていたら補正
- 正常なポートマッピングを commander_config.json に保存
"""
import json
import socket
from pathlib import Path
from typing import Dict, Any, List, Optional


class PortAllocator:
    """ポート割り当て器"""
    
    # デフォルトポート設定
    DEFAULT_PORTS = {
        "commander": 8200,
        "hub": 8100,
        "clarify": 8301,
        "fix": 8302,
        "check": 8303,
        "generate": 8304,
        "github": 8412,
        "portwatch": 8490,
        "aggregator": 8320,
        "errordetect": 8312,
        "selfaudit": 8311,
        "reasoninglog": 8310,
        # "recovery": 8405,  # RecoveryMiniフォルダが存在しないため一時的にコメントアウト
        "recoveryanalyzer": 8330,
        "rulesmanager": 9002,  # RulesManagerMini の task_port
        "networkwatch": 9003,  # NetworkWatchMini の task_port
    }
    
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parents[2]
        self.allocated_ports: Dict[str, int] = {}
        self._detected_mini_names: Dict[str, str] = {}  # service_name -> proper_mini_name
        self._detected_service_types: Dict[str, str] = {}  # service_name -> service_type (S-XXXX)
        self._detected_instance_ids: Dict[str, str] = {}  # service_name -> instance_id (I-XXXX)
    
    def allocate_ports(self) -> Dict[str, int]:
        """
        ポートを割り当て（全Miniのポートも自動検出）
        
        Returns
        -------
        Dict[str, int]
            ポートマッピング
        """
        print("  Checking port availability...")
        
        # 既存の設定ファイルを読み込む
        existing_config = self._load_existing_config()
        
        # 全Miniのポート情報を検出（IDベース）
        detected_data = self._detect_all_mini_ports()
        
        # 検出されたポート情報を展開
        # detected_data の構造: {service_name: (port, proper_mini_name, service_type, instance_id)}
        detected_ports = {k: v[0] for k, v in detected_data.items()}
        self._detected_mini_names = {k: v[1] for k, v in detected_data.items()}
        # service_type と instance_id も保存
        self._detected_service_types = {k: v[2] for k, v in detected_data.items() if len(v) > 2 and v[2]}
        self._detected_instance_ids = {k: v[3] for k, v in detected_data.items() if len(v) > 3 and v[3]}
        
        # デフォルトポートと検出されたポートをマージ
        all_ports = {**self.DEFAULT_PORTS, **detected_ports}
        
        # 各ポートをチェックして割り当て
        for service_name, default_port in all_ports.items():
            # 既存設定があれば優先
            if existing_config:
                # Mini名から検索（例: "ClarifyMini" -> "clarify"）
                mini_name = service_name.capitalize() + "Mini" if service_name not in ["commander", "hub"] else service_name.capitalize()
                if mini_name in existing_config:
                    port = existing_config[mini_name].get("port", default_port)
                else:
                    port = default_port
            else:
                port = default_port
            
            # ポートが使用可能かチェック
            if not self._is_port_available(port):
                print(f"    [WARN] Port {port} ({service_name}) is in use, finding alternative...")
                port = self._find_available_port(port)
                print(f"    -> Assigned alternative port: {port}")
            
            self.allocated_ports[service_name] = port
            print(f"    [OK] {service_name}: {port}")
        
        return self.allocated_ports
    
    def _detect_all_mini_ports(self) -> Dict[str, tuple]:
        """
        全Miniのポート情報を自動検出
        
        Returns
        -------
        Dict[str, tuple]
            {service_name: (port, mini_name)} のマッピング
        """
        detected = {}
        minis_dir = self.base_dir / "no_stall" / "minis"
        
        if not minis_dir.exists():
            return detected
        
        # Miniディレクトリをスキャン（service.pyがある正式Miniのみ）
        for mini_path in minis_dir.iterdir():
            if not mini_path.is_dir():
                continue
            
            mini_name = mini_path.name
            
            # 除外パターン: アンダースコアで始まる、profile.jsonだけのフォルダ、テンプレートフォルダ
            if (mini_name.startswith("_") or 
                mini_name.startswith("mini_") or  # mini_clarify_001 など
                mini_name.startswith("llm_") or    # llm_detector_001 など
                mini_name.startswith("bottleneck_") or
                mini_name.startswith("improvement_")):
                continue
            
            # service.py が存在するか確認（正式Miniの条件）
            service_file = mini_path / "service.py"
            
            if not service_file.exists():
                # service.pyがないフォルダはスキップ（profile.jsonだけのフォルダなど）
                continue
            
            # service_info.json を読み込む（IDベース管理）
            service_info_file = mini_path / "service_info.json"
            service_type = None
            instance_id = None
            if service_info_file.exists():
                try:
                    with open(service_info_file, "r", encoding="utf-8") as f:
                        service_info = json.load(f)
                        service_type = service_info.get("service_type")
                        instance_id = service_info.get("instance_id")
                except Exception:
                    pass
            
            # service.py からポート情報を抽出
            port = self._extract_port_from_service(service_file)
            if port:
                # service_name に変換（例: "rules_manager_mini" -> "rulesmanager"）
                service_name = mini_name.replace("_mini", "").replace("_", "").lower()
                # Mini名を適切に変換（例: "rules_manager_mini" -> "RulesManagerMini"）
                proper_mini_name = self._convert_to_proper_mini_name(mini_name)
                # service_type と instance_id も含める
                detected[service_name] = (port, proper_mini_name, service_type, instance_id)
        
        # 単一ファイルのMiniは除外（正式フォルダ構造に移動する必要がある）
        # 例: rules_manager_mini.py, messenger_mini.py, metaprompt_mini.py
        # これらは将来的に正式フォルダ構造に移動する必要がある
        
        return detected
    
    def _convert_to_proper_mini_name(self, name: str) -> str:
        """
        Mini名を適切な形式に変換
        
        Parameters
        ----------
        name : str
            元の名前（例: "rules_manager_mini"）
        
        Returns
        -------
        str
            適切なMini名（例: "RulesManagerMini"）
        """
        # アンダースコアで分割して各単語をキャピタライズ
        parts = name.replace("_mini", "").split("_")
        capitalized = "".join(p.capitalize() for p in parts)
        return capitalized + "Mini"
    
    def _extract_port_from_service(self, service_file: Path) -> Optional[int]:
        """
        service.py からポート情報を抽出
        
        Parameters
        ----------
        service_file : Path
            service.py のパス
        
        Returns
        -------
        Optional[int]
            ポート番号（見つからない場合 None）
        """
        try:
            content = service_file.read_text(encoding="utf-8")
            
            # uvicorn.run(..., port=XXXX) を検索
            import re
            patterns = [
                r'uvicorn\.run\([^)]*port\s*=\s*(\d+)',  # uvicorn.run(..., port=8301)
                r'app\.run\([^)]*port\s*=\s*(\d+)',  # app.run(..., port=8301)
                r'MINI_PORT\s*=\s*int\([^)]*["\'](\d+)',  # MINI_PORT = int(os.getenv("MINI_PORT", "8301"))
                r'port\s*=\s*(\d+)',  # port = 8301
                r'PORT\s*=\s*(\d+)',  # PORT = 8301
            ]
            
            for pattern in patterns:
                match = re.search(pattern, content)
                if match:
                    return int(match.group(1))
        except Exception:
            pass
        
        return None
    
    def _extract_task_port_from_file(self, py_file: Path) -> Optional[int]:
        """
        単一ファイルのMiniからtask_port情報を抽出
        
        Parameters
        ----------
        py_file : Path
            Pythonファイルのパス
        
        Returns
        -------
        Optional[int]
            task_port番号（見つからない場合 None）
        """
        try:
            content = py_file.read_text(encoding="utf-8")
            
            import re
            # task_port を検索
            patterns = [
                r'task_port\s*=\s*(\d+)',  # task_port = 9002
                r'task_port\s*or\s*(\d+)',  # task_port or 9002
            ]
            
            for pattern in patterns:
                match = re.search(pattern, content)
                if match:
                    return int(match.group(1))
        except Exception:
            pass
        
        return None
    
    def _extract_port_from_file(self, py_file: Path) -> Optional[int]:
        """
        単一ファイルのMiniからポート情報を抽出
        
        Parameters
        ----------
        py_file : Path
            Pythonファイルのパス
        
        Returns
        -------
        Optional[int]
            ポート番号（見つからない場合 None）
        """
        return self._extract_port_from_service(py_file)
    
    def _load_existing_config(self) -> Optional[Dict[str, Any]]:
        """既存の設定ファイルを読み込む"""
        possible_paths = [
            self.base_dir / "configs" / "commander_config.json",
            self.base_dir / "commander_config.json",
            self.base_dir / "no_stall" / "config" / "commander_config.json",
        ]
        
        for path in possible_paths:
            if path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception as e:
                    print(f"    [WARN] Failed to load config from {path}: {e}")
        
        return None
    
    def _is_port_available(self, port: int) -> bool:
        """ポートが使用可能かチェック"""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                result = s.connect_ex(("127.0.0.1", port))
                return result != 0  # 0 でない = 接続失敗 = 使用可能
        except Exception:
            return False
    
    def _find_available_port(self, start_port: int, max_attempts: int = 100) -> int:
        """使用可能なポートを検索"""
        for offset in range(max_attempts):
            port = start_port + offset
            if self._is_port_available(port):
                return port
        
        # 見つからない場合は逆方向も試す
        for offset in range(1, max_attempts):
            port = start_port - offset
            if port > 1024 and self._is_port_available(port):
                return port
        
        raise RuntimeError(f"Could not find available port near {start_port}")
    
    def save_config(self, output_path: Optional[Path] = None) -> Path:
        """
        ポート設定を保存
        
        Parameters
        ----------
        output_path : Optional[Path]
            出力パス（指定しない場合は自動決定）
        
        Returns
        -------
        Path
            保存されたファイルのパス
        """
        if output_path is None:
            output_path = self.base_dir / "configs" / "commander_config.json"
            # configsディレクトリが存在しない場合は作成
            output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 設定を構築
        config = {}
        for service_name, port in self.allocated_ports.items():
            # サービス名をMini名に変換
            if service_name in ["commander", "hub"]:
                mini_name = service_name.capitalize()
            else:
                # 検出されたMini名を使用（優先）
                if service_name in self._detected_mini_names:
                    mini_name = self._detected_mini_names[service_name]
                else:
                    # フォールバック: service_name を適切なMini名に変換
                    # 例: "rulesmanager" -> "RulesManagerMini"
                    # 例: "networkwatch" -> "NetworkWatchMini"
                    # 例: "clarify" -> "ClarifyMini"
                    # 例: "errordetect" -> "ErrorDetectMini"
                    parts = service_name.replace("_", " ").split()
                    # 各単語を適切にキャピタライズ
                    capitalized_parts = []
                    for part in parts:
                        # 既に大文字が含まれている場合はそのまま（例: "rulesmanager" -> "RulesManager"）
                        if part.islower():
                            capitalized_parts.append(part.capitalize())
                        else:
                            # 既に大文字が含まれている場合は分割して処理
                            # 例: "rulesmanager" -> ["Rules", "Manager"]
                            import re
                            words = re.findall(r'[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)', part)
                            capitalized_parts.extend([w.capitalize() for w in words])
                    
                    mini_name = "".join(capitalized_parts) + "Mini"
            
            config[mini_name] = {
                "port": port,
                "url": f"http://127.0.0.1:{port}",
            }
            
            # service_type と instance_id を追加（IDベース管理）
            if service_name in self._detected_service_types:
                config[mini_name]["service_type"] = self._detected_service_types[service_name]
            if service_name in self._detected_instance_ids:
                config[mini_name]["instance_id"] = self._detected_instance_ids[service_name]
            
            # task_port を使用するMiniの場合、追加で task_port も設定
            if service_name in ["rulesmanager", "networkwatch"]:
                config[mini_name]["task_port"] = port
        
        # ファイルを保存
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        print(f"  [OK] Port configuration saved to {output_path.relative_to(self.base_dir)}")
        return output_path

