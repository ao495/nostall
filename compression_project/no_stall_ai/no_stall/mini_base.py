"""
mini_base.py
NoStall Mini Base Class - すべてのMiniノードの基底クラス

MiniAgent を継承ベースに移行し、今後の Mini（Clarify / Commit / Monitor / Analyzer）が
すべて同じ土台で動くようにするための共通クラス。
"""

import requests
import psutil
import time
import uuid
import signal
import sys
import threading
import socket
import logging
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

# Self-Correct 機能のインポート（オプション）
try:
    from .self_correct import SelfCheckMixin, SelfCheckResult
    SELF_CHECK_AVAILABLE = True
except ImportError:
    SELF_CHECK_AVAILABLE = False
    SelfCheckMixin = object
    SelfCheckResult = None


class TaskRequest(BaseModel):
    """タスクリクエストモデル"""
    task: str
    params: dict = {}


class MiniBase(SelfCheckMixin if SELF_CHECK_AVAILABLE else object):
    """
    Miniノードの基底クラス
    
    すべてのMini（Clarify / Commit / Monitor / Analyzer）が継承する
    共通の機能を提供します。
    """
    
    # ====== クラス定数 ======
    HUB_API_URL = "http://127.0.0.1:8100"  # Hub APIのURL
    DEFAULT_HEARTBEAT_INTERVAL = 5  # デフォルト心拍送信間隔（秒）
    LOG_DIR = Path(__file__).parent / "mini_logs"
    TASK_PORT_START = 9000  # タスクAPI用ポートの開始番号
    
    # ====== Clarify用辞書 ======
    base_clarify_dict = {
        "ambiguous_words": [
            # 曖昧な副詞・形容詞
            "もっと", "なるべく", "適当に", "いい感じに", "できれば", "だいたい", "だいたいで",
            "そこそこ", "すぐ", "早めに", "ゆっくり", "ざっくり", "ほどほどに",
            # 曖昧な指示語
            "これ", "それ", "あれ", "どれでも", "こっち", "そっち", "あっち", "このへん", "そのへん",
            # 範囲が広い表現
            "全部", "すべて", "一通り", "軽く", "ひとまず", "適量", "適度", "適宜",
            # 数値不足を示す表現
            "いくつか", "少し", "たくさん", "多め", "少なめ", "ある程度"
        ]
    }
    
    def __init__(
        self,
        mini_id: Optional[str] = None,
        capabilities: Optional[List[str]] = None,
        heartbeat_interval: int = DEFAULT_HEARTBEAT_INTERVAL,
        hub_api_url: Optional[str] = None,
        skill: Optional[str] = None,
        task_port: Optional[int] = None,
    ):
        """
        MiniBaseの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        capabilities : List[str], optional
            Miniの能力リスト。デフォルトは["heartbeat", "monitor", "task"]
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"general"
        task_port : int, optional
            タスクAPI用のポート番号。Noneの場合は自動割り当て
        """
        # 基本情報
        self.mini_id = mini_id or self._generate_mini_id()
        self.capabilities = capabilities or ["heartbeat", "monitor", "task"]
        self.state = "idle"  # active / idle / error / shutdown
        self.heartbeat_interval = heartbeat_interval
        self.hub_api_url = hub_api_url or self.HUB_API_URL
        self.skill = skill or "general"
        
        # ポートとサーバー
        self.task_port: Optional[int] = task_port
        self.task_app = FastAPI(title=f"Mini Task API - {self.mini_id}")
        self._server_thread: Optional[threading.Thread] = None
        
        # 実行制御
        self._running = True
        self._consecutive_failures = 0
        self._max_failures = 3
        
        # ロガー
        self.logger: Optional[logging.Logger] = None
        self.log_file: Optional[Path] = None
        
        # ロガーをセットアップ
        self.setup_logger()
        
        # FastAPIエンドポイントを設定
        self._setup_task_endpoints()
    
    def _generate_mini_id(self) -> str:
        """ランダムなmini_idを生成"""
        random_suffix = str(uuid.uuid4())[:8]
        return f"mini_{random_suffix}"
    
    def setup_logger(self):
        """ロガーをセットアップ"""
        # ログディレクトリを作成
        self.LOG_DIR.mkdir(parents=True, exist_ok=True)
        
        # ログファイルパス
        self.log_file = self.LOG_DIR / f"{self.mini_id}.log"
        
        # ロガーを作成
        self.logger = logging.getLogger(f"mini_{self.mini_id}")
        self.logger.setLevel(logging.INFO)
        
        # 既存のハンドラをクリア
        self.logger.handlers.clear()
        
        # ファイルハンドラ
        file_handler = logging.FileHandler(self.log_file, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)
        
        # コンソールハンドラ
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
    
    def _find_free_port(self, start_port: int = TASK_PORT_START) -> int:
        """利用可能なポートを見つける"""
        for port in range(start_port, start_port + 100):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                try:
                    s.bind(('127.0.0.1', port))
                    return port
                except OSError:
                    continue
        raise RuntimeError("Could not find free port")
    
    def register_to_hub(self) -> bool:
        """
        HubにMiniを登録（handshakeエンドポイントを使用）
        
        Returns
        -------
        bool
            登録成功時True、失敗時False
        """
        try:
            # task_portが指定されていない場合は自動割り当て
            if self.task_port is None:
                self.task_port = self._find_free_port()
            self.logger.info(f"Registering to Hub as '{self.mini_id}' (task_port={self.task_port})...")
            
            # handshakeエンドポイントを使用（推奨）
            handshake_url = f"{self.hub_api_url}/api/minis/handshake"
            payload = {
                "mini_id": self.mini_id,
                "model": "upper_layer",  # 上位レイヤーMiniの識別用
                "abilities": self.capabilities,
                "version": "1.0.0",
                "heartbeat": self.heartbeat_interval,
                "depth": 1,  # 上位レイヤーMiniはdepth=1
                "endpoints": {
                    "task": f"http://127.0.0.1:{self.task_port}/task/execute"
                }
            }
            
            response = requests.post(handshake_url, json=payload, timeout=5)
            response.encoding = "utf-8"
            response.raise_for_status()
            
            result = response.json()
            if result.get("status") == "ok":
                self.state = "active"
                self.logger.info(f"Successfully registered to Hub via handshake: {self.mini_id}")
                return True
            else:
                # handshakeが失敗した場合、旧式のregisterエンドポイントを試す
                self.logger.warning(f"Handshake failed, trying legacy register endpoint...")
                return self._register_to_hub_legacy()
                
        except requests.exceptions.RequestException as e:
            self.logger.warning(f"Handshake failed: {e}, trying legacy register endpoint...")
            return self._register_to_hub_legacy()
        except Exception as e:
            self.logger.error(f"Registration error: {e}")
            return False
    
    def _register_to_hub_legacy(self) -> bool:
        """
        旧式のregisterエンドポイントを使用してHubに登録（フォールバック）
        
        Returns
        -------
        bool
            登録成功時True、失敗時False
        """
        try:
            register_url = f"{self.hub_api_url}/api/minis/register"
            payload = {
                "mini_id": self.mini_id,
                "host": "127.0.0.1",
                "port": self.task_port,
                "capabilities": self.capabilities,
            }
            
            response = requests.post(register_url, json=payload, timeout=5)
            response.encoding = "utf-8"
            response.raise_for_status()
            
            result = response.json()
            if result.get("status") == "ok":
                self.state = "active"
                self.logger.info(f"Successfully registered to Hub via legacy endpoint: {self.mini_id}")
                return True
            else:
                self.state = "error"
                self.logger.error(f"Legacy registration failed: {result.get('msg', 'Unknown error')}")
                return False
                
        except Exception as e:
            self.state = "error"
            self.logger.error(f"Legacy registration error: {e}")
            return False
    
    def _get_system_metrics(self) -> Dict[str, float]:
        """システムメトリクスを取得（CPU、メモリ）"""
        try:
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            return {
                "cpu": round(cpu_percent, 2),
                "memory": round(memory.percent, 2),
                "memory_used_mb": round(memory.used / (1024 * 1024), 2),
                "memory_total_mb": round(memory.total / (1024 * 1024), 2)
            }
        except Exception as e:
            self.logger.warning(f"Failed to get system metrics: {e}")
            return {
                "cpu": 0.0,
                "memory": 0.0,
                "memory_used_mb": 0.0,
                "memory_total_mb": 0.0
            }
    
    def send_heartbeat(self, status: str = "active") -> bool:
        """
        Hubに心拍を送信
        
        Parameters
        ----------
        status : str
            心拍ステータス（active, shutdown等）
        
        Returns
        -------
        bool
            送信成功時True、失敗時False
        """
        try:
            heartbeat_url = f"{self.hub_api_url}/api/minis/heartbeat"
            metrics = self._get_system_metrics()
            
            payload = {
                "mini_id": self.mini_id,
                "status": status,
                "data": {
                    "timestamp": datetime.now().isoformat(),
                    **metrics
                }
            }
            
            # タイムアウトを10秒に延長（Windows × uvicorn × WatchFilesの組み合わせで非同期処理＋スレッド競合による遅延を考慮）
            response = requests.post(heartbeat_url, json=payload, timeout=10)
            response.encoding = "utf-8"  # UTF-8エンコーディングを明示的に設定
            response.raise_for_status()
            
            result = response.json()
            if result.get("status") == "ok":
                self.logger.debug(
                    f"Heartbeat sent: status={status}, "
                    f"cpu={metrics['cpu']}%, memory={metrics['memory']}%"
                )
                return True
            else:
                self.logger.warning(f"Heartbeat failed: {result.get('msg', 'Unknown error')}")
                return False
                
        except requests.exceptions.RequestException as e:
            self.logger.warning(f"Failed to send heartbeat: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Heartbeat error: {e}")
            return False
    
    def execute_task(
        self,
        task: str,
        params: Dict[str, Any],
        *,
        latent: bool = False,
        latent_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        タスクを実行（派生クラスでオーバーライド）
        
        Parameters
        ----------
        task : str
            タスク名
        params : Dict[str, Any]
            タスクパラメータ
        latent : bool
            Latent通信モードを使用するか
        latent_payload : Optional[Dict[str, Any]]
            Latentペイロード（latent=Trueの場合）
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        
        Note
        ----
        基底クラスでは基本的な実装のみ提供。
        派生クラスで具体的な処理を実装してください。
        """
        # Latent通信モードの場合
        if latent and latent_payload:
            decoded = self._decode_latent(latent_payload)
            return self._run_from_decoded(decoded, task=task, params=params)
        else:
            return self._run_from_request(task, params)
    
    def _decode_latent(self, latent_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Latentペイロードをデコード
        
        Parameters
        ----------
        latent_payload : Dict[str, Any]
            Latentペイロード
        
        Returns
        -------
        Dict[str, Any]
            デコードされたデータ
        """
        # LatentEncoderを使用してデコード
        try:
            from .zero_token_v2 import LatentEncoder
            encoder = LatentEncoder()
            decoded = encoder.decode(latent_payload)
            return decoded
        except ImportError:
            self.logger.warning("[MiniBase] LatentEncoder not available, returning payload as-is")
            return latent_payload
    
    def _run_from_decoded(
        self,
        decoded: Dict[str, Any],
        task: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        デコードされたデータからタスクを実行
        
        Parameters
        ----------
        decoded : Dict[str, Any]
            デコードされたデータ
        task : Optional[str]
            タスク名（フォールバック）
        params : Optional[Dict[str, Any]]
            パラメータ（フォールバック）
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        # デコードされたデータから task と params を抽出
        task = decoded.get("task", task) or "execute"
        params = decoded.get("params", params) or {}
        
        # 通常の実行フローに戻す
        return self._run_from_request(task, params)
    
    def _run_from_request(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        通常のリクエストからタスクを実行（既存の実装）
        
        Parameters
        ----------
        task : str
            タスク名
        params : Dict[str, Any]
            パラメータ
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        # 既存の実装を呼び出す（派生クラスでオーバーライドされる）
        return {
            "status": "ok",
            "result": f"Task '{task}' executed with params: {params}",
        }
        self.logger.info(f"Task '{task}' received with params: {params}")
        result = {
            "info": "task received",
            "task": task,
            "params": params,
            "message": "Override execute_task() in subclass to implement task logic"
        }
        
        # Self-Check を実行（利用可能な場合）
        if SELF_CHECK_AVAILABLE:
            check_result = self.self_check(result, {"task": task, **params})
            if not check_result.ok:
                self.logger.warning(f"[SelfCheck] Task '{task}' failed self-check: {check_result.message}")
                # リカバリを試行
                result = self._recover_from_failure(result, check_result, {"task": task, **params})
        
        return result
    
    def clarify_needed(self, text: str) -> bool:
        """
        明確化が必要かどうかを判定（stub - 派生クラスで実装）
        
        Parameters
        ----------
        text : str
            判定対象のテキスト
        
        Returns
        -------
        bool
            明確化が必要な場合True
        """
        # 基底クラスでは常にFalseを返す
        return False
    
    def extract_questions(self, text: str) -> List[str]:
        """
        テキストから質問を抽出（stub - 派生クラスで実装）
        
        Parameters
        ----------
        text : str
            質問を抽出するテキスト
        
        Returns
        -------
        List[str]
            抽出された質問のリスト
        """
        # 基底クラスでは空リストを返す
        return []
    
    @staticmethod
    def does_text_have_numbers(text: str) -> bool:
        """
        テキストに数値が含まれているかチェック
        
        Parameters
        ----------
        text : str
            チェック対象のテキスト
        
        Returns
        -------
        bool
            数値が含まれている場合True
        """
        return bool(re.search(r'\d+', text))
    
    @staticmethod
    def normalize_text(text: str) -> str:
        """
        テキストを正規化（スペース整形、小文字化等）
        
        Parameters
        ----------
        text : str
            正規化対象のテキスト
        
        Returns
        -------
        str
            正規化されたテキスト
        """
        # 連続する空白を1つに統一
        text = re.sub(r'\s+', ' ', text)
        # 前後の空白を削除
        text = text.strip()
        return text
    
    def health_check(self) -> Dict[str, Any]:
        """
        自己診断：健康状態をチェック
        
        Returns
        -------
        Dict[str, Any]
            健康状態情報
        """
        try:
            metrics = self._get_system_metrics()
            return {
                "status": "healthy",
                "state": self.state,
                "metrics": metrics,
                "consecutive_failures": self._consecutive_failures,
                "task_port": self.task_port,
                "server_running": self._server_thread is not None and self._server_thread.is_alive()
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e)
            }
    
    def resource_check(self) -> Dict[str, Any]:
        """
        自己診断：リソース使用状況をチェック
        
        Returns
        -------
        Dict[str, Any]
            リソース情報
        """
        try:
            metrics = self._get_system_metrics()
            return {
                "cpu_percent": metrics["cpu"],
                "memory_percent": metrics["memory"],
                "memory_used_mb": metrics["memory_used_mb"],
                "memory_total_mb": metrics["memory_total_mb"],
                "load_score": metrics["cpu"] * 0.7 + metrics["memory"] * 0.3
            }
        except Exception as e:
            self.logger.error(f"Resource check failed: {e}")
            return {"error": str(e)}
    
    def _setup_task_endpoints(self):
        """FastAPIタスクエンドポイントを設定"""
        
        @self.task_app.get("/health")
        async def health():
            """ヘルスチェックエンドポイント（Launcher用）"""
            return {
                "status": "ok",
                "mini_id": self.mini_id,
                "port": self.task_port,
                "state": self.state
            }
        
        @self.task_app.post("/task/execute")
        async def task_execute(req: TaskRequest):
            """タスク実行エンドポイント"""
            self.logger.info(f"Task received: {req.task} with params={req.params}")
            
            try:
                result = self.execute_task(req.task, req.params)
                self.logger.info(f"Task '{req.task}' executed successfully")
                return {"status": "ok", "result": result}
            except Exception as e:
                self.logger.error(f"Task execution error: {e}")
                return {"status": "error", "msg": str(e)}
    
    def start_task_server(self):
        """タスクAPIサーバーをバックグラウンドで起動"""
        if not self.task_port:
            self.logger.error("Cannot start task server: task_port not set")
            return
        
        def run_server():
            try:
                self.logger.info(f"Starting task API server on port {self.task_port}...")
                config = uvicorn.Config(
                    app=self.task_app,
                    host="127.0.0.1",
                    port=self.task_port,
                    log_level="warning"  # uvicornのログを抑制
                )
                server = uvicorn.Server(config)
                server.run()
            except Exception as e:
                self.logger.error(f"Task server error: {e}")
        
        self._server_thread = threading.Thread(target=run_server, daemon=True)
        self._server_thread.start()
        self.logger.info(f"Task API server started in background thread (port={self.task_port})")
    
    def _heartbeat_loop(self):
        """心拍ループ（内部メソッド）"""
        self.logger.info("Starting heartbeat loop...")
        self._consecutive_failures = 0
        
        while self._running:
            try:
                success = self.send_heartbeat(status=self.state)
                
                if success:
                    self._consecutive_failures = 0
                else:
                    self._consecutive_failures += 1
                    if self._consecutive_failures >= self._max_failures:
                        self.logger.error(
                            f"Heartbeat failed {self._consecutive_failures} times, stopping..."
                        )
                        break
                
                # 次の心拍まで待機
                for _ in range(self.heartbeat_interval):
                    if not self._running:
                        break
                    time.sleep(1)
                    
            except KeyboardInterrupt:
                self.logger.info("Keyboard interrupt received")
                break
            except Exception as e:
                self.logger.error(f"Unexpected error in heartbeat loop: {e}")
                self._consecutive_failures += 1
                if self._consecutive_failures >= self._max_failures:
                    break
                time.sleep(1)
    
    def _signal_handler(self, signum, frame):
        """シグナルハンドラ（Ctrl+Cなど）"""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self._running = False
    
    def send_shutdown_signal(self):
        """停止時にHubにshutdownステータスを送信"""
        self.logger.info("Sending shutdown signal to Hub...")
        try:
            self.send_heartbeat(status="shutdown")
            self.logger.info("Shutdown signal sent successfully")
        except Exception as e:
            self.logger.error(f"Failed to send shutdown signal: {e}")
    
    def run(self):
        """
        Miniを起動して実行（メインループ）
        
        このメソッドを呼び出すと、Hubへの登録、タスクサーバーの起動、
        心拍ループの開始を行います。
        """
        # シグナルハンドラを設定
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        self.logger.info("=" * 60)
        self.logger.info(f"NoStall Mini Base Starting: {self.mini_id}")
        self.logger.info(f"Hub API URL: {self.hub_api_url}")
        self.logger.info(f"Heartbeat Interval: {self.heartbeat_interval} seconds")
        self.logger.info(f"Capabilities: {', '.join(self.capabilities)}")
        self.logger.info("=" * 60)
        
        # Hubに登録
        if not self.register_to_hub():
            self.logger.error("Failed to register to Hub. Exiting.")
            sys.exit(1)
        
        self.logger.info(f"Log file: {self.log_file}")
        
        # タスクAPIサーバーをバックグラウンドで起動
        self.start_task_server()
        
        # サーバー起動を少し待つ
        time.sleep(1)
        
        try:
            # 心拍ループを開始
            self._heartbeat_loop()
        except Exception as e:
            self.logger.error(f"Fatal error: {e}")
        finally:
            # 停止処理
            self.logger.info("Shutting down...")
            self.send_shutdown_signal()
            self.state = "shutdown"
            self.logger.info("Mini Base stopped")
            self.logger.info("=" * 60)



