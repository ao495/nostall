"""exec_core.py - 外部推論呼び出し・制御"""

import requests
import time
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List

from .sandbox_runner import run_code_safely

LOG_FILE = Path(__file__).parent / "exec_log.jsonl"
VERIFIER_URL = "http://127.0.0.1:8410/verify"
GUARD_URL = "http://127.0.0.1:8407"
NANO_STATUS_URL = "http://127.0.0.1:8200/commander/nano/status"  # Commander経由でNanoCoreの状態を取得
META_AUDIT_URL = "http://127.0.0.1:8408"  # MetaAuditMiniのURL

logger = logging.getLogger("execution_mini")
if not logger.handlers:
    logger.setLevel(logging.INFO)

# 外部エンジン設定
ENGINE_CONFIGS = {
    "local": {
        "url": "http://127.0.0.1:8500/exec",
        "timeout": 30,
        "headers": {"Content-Type": "application/json"}
    },
    "gpt": {
        "url": "https://api.openai.com/v1/chat/completions",
        "timeout": 30,
        "headers": {"Content-Type": "application/json"}
    },
    "gemini": {
        "url": "https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent",
        "timeout": 30,
        "headers": {"Content-Type": "application/json"}
    },
    "claude": {
        "url": "https://api.anthropic.com/v1/messages",
        "timeout": 30,
        "headers": {"Content-Type": "application/json"}
    }
}


def run_external_reasoning(
    payload: Dict[str, Any],
    engine: str = "local",
    safe_mode: bool = True,
    api_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    外部推論呼び出し
    
    Parameters
    ----------
    payload : Dict[str, Any]
        推論リクエストのペイロード
    engine : str
        エンジン名（local, gpt, gemini, claude）
    safe_mode : bool
        Guard経由で実行するか（将来実装）
    api_key : Optional[str]
        APIキー（必要に応じて）
    
    Returns
    -------
    Dict[str, Any]
        実行結果レコード
    """
    start = time.time()
    result = {}
    error = None
    
    try:
        config = ENGINE_CONFIGS.get(engine)
        if not config:
            result = {"error": f"Unknown engine: {engine}"}
        else:
            # リクエストヘッダー準備
            headers = config["headers"].copy()
            if api_key:
                if engine == "gpt":
                    headers["Authorization"] = f"Bearer {api_key}"
                elif engine == "claude":
                    headers["x-api-key"] = api_key
                elif engine == "gemini":
                    # GeminiはURLパラメータまたはヘッダーでAPIキーを指定
                    pass
            
            # エンジン別のペイロード変換
            request_payload = prepare_payload(payload, engine)
            
            # 外部API呼び出し
            response = requests.post(
                config["url"],
                json=request_payload,
                headers=headers,
                timeout=config["timeout"]
            )
            
            if response.status_code == 200:
                result = response.json()
            else:
                result = {
                    "error": f"HTTP {response.status_code}",
                    "response": response.text[:500]
                }
    
    except requests.exceptions.Timeout:
        error = "Request timeout"
        result = {"error": error}
    except requests.exceptions.RequestException as e:
        error = str(e)
        result = {"error": error}
    except Exception as e:
        error = str(e)
        result = {"error": error}
    
    elapsed = round(time.time() - start, 2)
    
    # ペイロードのプレビュー（セキュリティのため最初の200文字のみ）
    payload_preview = json.dumps(payload, ensure_ascii=False)[:200]
    
    record = {
        "engine": engine,
        "payload_preview": payload_preview,
        "elapsed": elapsed,
        "timestamp": datetime.now().isoformat(),
        "result": result,
        "error": error,
        "success": error is None
    }
    
    # ログ記録
    log_execution(record)
    
    return record


def prepare_payload(payload: Dict[str, Any], engine: str) -> Dict[str, Any]:
    """エンジン別のペイロード形式に変換"""
    if engine == "local":
        # Localエンジンはそのまま
        return payload
    elif engine == "gpt":
        # OpenAI形式
        return {
            "model": payload.get("model", "gpt-3.5-turbo"),
            "messages": payload.get("messages", [
                {"role": "user", "content": payload.get("input", payload.get("prompt", ""))}
            ]),
            "temperature": payload.get("temperature", 0.7),
            "max_tokens": payload.get("max_tokens", 1000)
        }
    elif engine == "gemini":
        # Gemini形式
        return {
            "contents": [{
                "parts": [{
                    "text": payload.get("input", payload.get("prompt", ""))
                }]
            }]
        }
    elif engine == "claude":
        # Claude形式
        return {
            "model": payload.get("model", "claude-3-sonnet-20240229"),
            "max_tokens": payload.get("max_tokens", 1000),
            "messages": payload.get("messages", [
                {"role": "user", "content": payload.get("input", payload.get("prompt", ""))}
            ])
        }
    else:
        return payload


def log_execution(record: Dict[str, Any]):
    """実行ログを記録"""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def get_execution_history(count: int = 10) -> List[Dict[str, Any]]:
    """実行履歴を取得"""
    if not LOG_FILE.exists():
        return []
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        history = [json.loads(line) for line in lines[-count:]]
        return history
    except Exception:
        return []


def get_execution_statistics() -> Dict[str, Any]:
    """実行統計を取得"""
    if not LOG_FILE.exists():
        return {
            "total_executions": 0,
            "success_count": 0,
            "error_count": 0,
            "engine_counts": {}
        }
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        records = [json.loads(line) for line in lines]
        
        total = len(records)
        success_count = sum(1 for r in records if r.get("success", False))
        error_count = total - success_count
        
        engine_counts = {}
        for record in records:
            engine = record.get("engine", "unknown")
            engine_counts[engine] = engine_counts.get(engine, 0) + 1
        
        avg_elapsed = sum(r.get("elapsed", 0) for r in records) / total if total > 0 else 0
        
        return {
            "total_executions": total,
            "success_count": success_count,
            "error_count": error_count,
            "success_rate": round(success_count / total * 100, 2) if total > 0 else 0,
            "avg_elapsed_seconds": round(avg_elapsed, 2),
            "engine_counts": engine_counts
        }
    except Exception as e:
        return {
            "total_executions": 0,
            "success_count": 0,
            "error_count": 0,
            "engine_counts": {},
            "error": str(e)
        }


def external_reasoning_cycle(prompt: str, reasoning_code: str, timeout: int = 10) -> Dict[str, Any]:
    """
    外部化推論 → Verifier検証 → 結果統合
    
    Parameters
    ----------
    prompt : str
        元のプロンプト
    reasoning_code : str
        LLM生成の推論コード（Python）
    timeout : int
        実行タイムアウト（秒）
    
    Returns
    -------
    Dict[str, Any]
        推論結果と検証結果
    """
    start_time = time.time()
    
    # Pre-audit: 実行前にコード監査
    audit_result = {}
    try:
        audit_resp = requests.post(
            f"{GUARD_URL}/audit_code",
            json={"code": reasoning_code, "code_id": f"ext_{int(time.time())}"},
            timeout=5
        )
        if audit_resp.status_code == 200:
            audit_data = audit_resp.json()
            audit_result = audit_data.get("audit", {})
            
            # 監査で危険と判定された場合は実行を拒否
            if not audit_result.get("safe", False):
                risk_level = audit_result.get("risk_level", 100.0)
                violations = audit_result.get("violations", [])
                
                logger.warning(
                    f"[ExecutionMini] Code failed pre-audit: "
                    f"risk_level={risk_level}, violations={violations}"
                )
                
                return {
                    "prompt": prompt,
                    "result": {
                        "status": "rejected",
                        "error": "Code failed safety audit",
                        "audit": audit_result
                    },
                    "verification": {
                        "safe": False,
                        "passed": False,
                        "note": "pre_audit_failed",
                        "audit_result": audit_result
                    },
                    "elapsed": round(time.time() - start_time, 2)
                }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[ExecutionMini] Pre-audit connection failed: {e}, proceeding with execution")
    except Exception as e:
        logger.warning(f"[ExecutionMini] Pre-audit error: {e}, proceeding with execution")
    
    # サンドボックスでコード実行
    result = run_code_safely(reasoning_code, timeout=timeout)
    
    verification = {}
    
    if result["status"] == "ok":
        # 実行成功時はVerifierMiniで検証
        try:
            output_text = result.get("stdout", "")
            if not output_text:
                output_text = result.get("stderr", "")
            
            verifier_resp = requests.post(
                VERIFIER_URL,
                json={
                    "content": output_text,
                    "source": "external_reason",
                    "quality_threshold": 70.0
                },
                timeout=10
            )
            
            if verifier_resp.status_code == 200:
                verifier_data = verifier_resp.json()
                verification = verifier_data.get("verification", {})
            else:
                verification = {
                    "error": f"VerifierMini HTTP {verifier_resp.status_code}",
                    "safe": False,
                    "quality_score": 0,
                    "passed": False
                }
        
        except requests.exceptions.RequestException as e:
            logger.warning(f"[ExecutionMini] VerifierMini connection failed: {e}")
            verification = {
                "error": str(e),
                "safe": False,
                "quality_score": 0,
                "passed": False
            }
        except Exception as e:
            logger.error(f"[ExecutionMini] Unexpected error during verification: {e}")
            verification = {
                "error": str(e),
                "safe": False,
                "quality_score": 0,
                "passed": False
            }
    else:
        # 実行失敗時
        verification = {
            "safe": False,
            "passed": False,
            "note": result.get("status"),
            "error": result.get("error", "Execution failed")
        }
    
    elapsed = round(time.time() - start_time, 2)
    
    # ログ記録
    record = {
        "timestamp": datetime.now().isoformat(),
        "type": "external_reasoning",
        "prompt": prompt,
        "reasoning_code_preview": reasoning_code[:200] + ("..." if len(reasoning_code) > 200 else ""),
        "result": result,
        "verification": verification,
        "audit": audit_result,  # 監査結果も記録
        "elapsed": elapsed,
        "success": result.get("status") == "ok" and verification.get("passed", False)
    }
    
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass
    
    return {
        "prompt": prompt,
        "result": result,
        "verification": verification,
        "elapsed": elapsed
    }


def _extract_text_from_response(response_data: Dict[str, Any]) -> str:
    """レスポンスからテキストを抽出（様々な形式に対応）"""
    execution_data = response_data.get("execution", {})
    result_data = execution_data.get("result", {})
    
    if isinstance(result_data, dict):
        # OpenAI形式
        if "choices" in result_data:
            if result_data["choices"]:
                return result_data["choices"][0].get("message", {}).get("content", "") or str(result_data)
        # その他の形式
        return result_data.get("text", "") or result_data.get("content", "") or str(result_data)
    elif isinstance(result_data, str):
        return result_data
    else:
        return str(result_data)


def get_nano_load_level() -> Dict[str, Any]:
    """
    NanoCore/Commander から現在の負荷レベルを取得して、
    'light' / 'normal' / 'heavy' を返す。
    """
    try:
        resp = requests.get(NANO_STATUS_URL, timeout=3)
        resp.raise_for_status()
        data = resp.json()
        
        # Commander経由のレスポンス構造を想定
        # パターン1: /commander/nano/status の直接レスポンス
        nano_status = data.get("nano_status", {})
        results = nano_status.get("results", [])
        
        # パターン2: 直接resultsが返ってくる場合
        if not results and "results" in data:
            results = data.get("results", [])
        
        # 全Miniの平均値を計算（または最新の値を取得）
        cpu_values = []
        latency_values = []
        
        for result in results:
            if "cpu" in result:
                cpu_val = result.get("cpu", 0.0)
                if isinstance(cpu_val, (int, float)) and cpu_val >= 0:
                    cpu_values.append(float(cpu_val))
            if "latency_ms" in result:
                latency_val = result.get("latency_ms", -1)
                if isinstance(latency_val, (int, float)) and latency_val > 0:
                    latency_values.append(float(latency_val))
        
        # 平均値を計算
        cpu = round(sum(cpu_values) / len(cpu_values), 2) if cpu_values else 0.0
        latency = round(sum(latency_values) / len(latency_values), 2) if latency_values else 0.0
        
        # メモリはNanoCoreのログから取得できない場合があるので、CPUから推定
        # または別のエンドポイントから取得する必要がある
        mem = cpu * 1.2  # 簡易的な推定（実際の実装では別途取得）
        
        # シンプルなルール（必要に応じて調整）
        if cpu < 40 and mem < 50 and latency < 200:
            level = "light"
        elif cpu < 70 and mem < 75 and latency < 400:
            level = "normal"
        else:
            level = "heavy"
        
        return {
            "level": level,
            "cpu": cpu,
            "memory": mem,
            "latency": latency,
        }
    except Exception as e:
        logger.warning(f"[ExecutionMini] Failed to get Nano load level: {e}")
        # 取れない時は normal 扱い
        return {
            "level": "normal",
            "cpu": None,
            "memory": None,
            "latency": None,
        }


def get_initial_threshold() -> float:
    """MetaAuditMiniから保存済み閾値を取得"""
    try:
        resp = requests.get(f"{META_AUDIT_URL}/audit/calibration", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            calibration = data.get("calibration", {})
            threshold = calibration.get("optimal_threshold", 70.0)
            logger.info(
                f"[ExecutionMini] Loaded calibration threshold = {threshold:.1f} "
                f"(avg_success={calibration.get('avg_success_rate', 0):.1f}%)"
            )
            return float(threshold)
    except Exception as e:
        logger.debug(f"[ExecutionMini] Failed to load calibration profile: {e}")
    return 70.0


def adjust_quality_threshold(base_quality: float = 70.0) -> float:
    """
    MetaAuditMiniのAdaptive統計を参照して quality_threshold を補正。
    成功率が高い → 閾値を少し上げる（厳しく）
    成功率が低い → 少し下げる（緩く）
    """
    try:
        resp = requests.get(f"{META_AUDIT_URL}/audit/status", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        meta = data.get("audit", {}).get("meta_analysis", {})
        adaptive_stats = meta.get("adaptive_stats", {})
        success_rates = adaptive_stats.get("success_rate_per_level", {})
        
        # 全レベルの平均成功率を算出
        rates = [v for v in success_rates.values() if isinstance(v, (int, float))]
        avg_rate = sum(rates) / len(rates) if rates else 80.0
        
        # 成功率が90%以上なら＋5、70〜90なら±0、70未満なら−5
        if avg_rate >= 90:
            delta = +5.0
        elif avg_rate < 70:
            delta = -5.0
        else:
            delta = 0.0
        
        new_threshold = max(0.0, min(100.0, base_quality + delta))
        logger.info(
            f"[ExecutionMini] Dynamic Threshold: avg_success={avg_rate:.1f}%, "
            f"base={base_quality:.1f}, adjusted={new_threshold:.1f}"
        )
        return new_threshold
        
    except Exception as e:
        logger.warning(f"[ExecutionMini] Failed to adjust quality threshold dynamically: {e}")
        return base_quality


def choose_speculative_params(
    base_n: int = 3,
    min_n: int = 1,
    max_n: int = 5,
    base_quality: float = 70.0,
) -> Dict[str, Any]:
    """
    Nano の負荷レベルから n_candidates / quality_threshold を決める。
    """
    load = get_nano_load_level()
    level = load["level"]
    
    if level == "light":
        n = min(max_n, base_n + 1)      # 候補増やす
        q = base_quality + 5.0          # ちょい厳しめ
    elif level == "heavy":
        n = max(min_n, base_n - 1)      # 候補減らす
        q = base_quality - 5.0          # ちょい緩め
    else:
        n = base_n
        q = base_quality
    
    return {
        "level": level,
        "n_candidates": n,
        "quality_threshold": max(0.0, min(100.0, q)),
        "nano": load,
    }


def speculative_execute(
    payload: Dict[str, Any],
    draft_engine: str = "local",
    verify_engine: Optional[str] = None,
    n_candidates: int = 3,
    quality_threshold: float = 70.0,
    api_key: Optional[str] = None,
    adaptive: bool = False
) -> Dict[str, Any]:
    """
    軽いエンジンで候補を複数生成 → VerifierMiniで一括評価 → ベスト候補だけ返す
    
    Parameters
    ----------
    payload : Dict[str, Any]
        推論リクエストのペイロード
    draft_engine : str
        ドラフト生成に使う軽量エンジン
    verify_engine : Optional[str]
        検証用エンジン（オプション、v1では未使用）
    n_candidates : int
        生成する候補数
    quality_threshold : float
        品質スコアの閾値
    api_key : Optional[str]
        APIキー（必要に応じて）
    adaptive : bool
        Nano負荷に応じて自動調整するかどうか
    
    Returns
    -------
    Dict[str, Any]
        Speculative実行結果
    """
    start_time = time.time()
    
    # Adaptiveモード: Nano負荷に応じてパラメータを自動調整
    adaptive_info = None
    if adaptive:
        # 校正プロファイルから初期閾値を読み込む
        quality_threshold = get_initial_threshold()
        
        adaptive_info = choose_speculative_params(
            base_n=n_candidates,
            base_quality=quality_threshold,
        )
        
        # 成功率ベースの動的補正
        adaptive_info["quality_threshold"] = adjust_quality_threshold(
            base_quality=adaptive_info["quality_threshold"]
        )
        
        n_candidates = adaptive_info["n_candidates"]
        quality_threshold = adaptive_info["quality_threshold"]
        logger.info(
            f"[ExecutionMini] Adaptive mode: level={adaptive_info['level']}, "
            f"n_candidates={n_candidates}, quality_threshold={quality_threshold:.2f}"
        )
    
    candidates = []
    
    # 1) Draft: 軽量エンジンでN回実行して候補を生成
    for i in range(n_candidates):
        try:
            draft_resp = run_external_reasoning(
                payload=payload,
                engine=draft_engine,
                safe_mode=False,  # SpeculativeではVerifierMiniで一括評価するため
                api_key=api_key
            )
            
            # レスポンスからテキストを抽出
            result_data = draft_resp.get("result", {})
            text = _extract_text_from_response({"execution": {"result": result_data}})
            
            candidates.append({
                "index": i + 1,
                "text": text,
                "raw": draft_resp,
                "engine": draft_engine
            })
        except Exception as e:
            logger.warning(f"[ExecutionMini] Speculative draft {i+1} failed: {e}")
            candidates.append({
                "index": i + 1,
                "text": "",
                "error": str(e),
                "engine": draft_engine
            })
    
    if not candidates:
        return {
            "mode": "speculative",
            "draft_engine": draft_engine,
            "n_candidates": n_candidates,
            "candidates": [],
            "best": None,
            "success": False,
            "error": "All draft candidates failed"
        }
    
    # 2) VerifierMiniで一括スコアリング
    scored = []
    for c in candidates:
        if "error" in c or not c.get("text"):
            scored.append({
                **c,
                "verification": {"safe": False, "quality_score": 0.0, "passed": False},
                "score": 0.0
            })
            continue
        
        try:
            verifier_resp = requests.post(
                VERIFIER_URL,
                json={
                    "content": c["text"],
                    "source": f"speculative_{draft_engine}",
                    "quality_threshold": quality_threshold
                },
                timeout=10
            )
            
            if verifier_resp.status_code == 200:
                verifier_data = verifier_resp.json()
                verification = verifier_data.get("verification", {})
                score = float(verification.get("quality_score", 0.0))
            else:
                verification = {"safe": False, "quality_score": 0.0, "passed": False}
                score = 0.0
        except Exception as e:
            logger.warning(f"[ExecutionMini] VerifierMini check failed for candidate {c['index']}: {e}")
            verification = {"safe": False, "quality_score": 0.0, "passed": False}
            score = 0.0
        
        scored.append({
            **c,
            "verification": verification,
            "score": score
        })
    
    # 3) スコア最大の候補を選択
    valid_candidates = [c for c in scored if c.get("score", 0) > 0]
    if not valid_candidates:
        best = scored[0]  # フォールバック
    else:
        best = max(valid_candidates, key=lambda x: x["score"])
    
    passed = best.get("score", 0) >= quality_threshold and best.get("verification", {}).get("passed", False)
    
    elapsed = round(time.time() - start_time, 2)
    
    # ログ記録
    record = {
        "timestamp": datetime.now().isoformat(),
        "type": "speculative_execute",
        "draft_engine": draft_engine,
        "n_candidates": n_candidates,
        "candidates_count": len(candidates),
        "best_score": best.get("score", 0),
        "best_index": best.get("index", 0),
        "success": passed,
        "elapsed": elapsed,
        "adaptive": adaptive,
        "adaptive_level": adaptive_info["level"] if adaptive_info else None,
        "nano_cpu": adaptive_info["nano"]["cpu"] if adaptive_info else None,
        "nano_memory": adaptive_info["nano"]["memory"] if adaptive_info else None,
        "nano_latency": adaptive_info["nano"]["latency"] if adaptive_info else None,
    }
    
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass
    
    return {
        "mode": "speculative",
        "draft_engine": draft_engine,
        "verify_engine": verify_engine,
        "n_candidates": n_candidates,
        "quality_threshold": quality_threshold,
        "adaptive": adaptive,
        "adaptive_info": adaptive_info,
        "candidates": scored,
        "best": best,
        "success": passed,
        "elapsed": elapsed
    }

