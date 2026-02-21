"""reflect_core.py - 再試行・改善制御"""

import requests
import json
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

EXEC_URL = "http://127.0.0.1:8409"
VERIFIER_URL = "http://127.0.0.1:8410"
PATCH_URL = "http://127.0.0.1:8404"
LIFEPACK_URL = "http://127.0.0.1:8404"  # PatchMiniがLifePackを管理
LOG_FILE = Path(__file__).parent / "reflect_log.jsonl"

logger = logging.getLogger("reflect_mini")
if not logger.handlers:
    logger.setLevel(logging.INFO)


def reflect_cycle(
    prompt: str,
    engine: str = "local",
    max_retries: int = 2,
    quality_threshold: float = 70.0,
    api_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    再試行・改善サイクル
    
    Parameters
    ----------
    prompt : str
        推論プロンプト
    engine : str
        エンジン名
    max_retries : int
        最大再試行回数
    quality_threshold : float
        品質スコアの閾値
    api_key : Optional[str]
        APIキー（必要に応じて）
    
    Returns
    -------
    Dict[str, Any]
        再試行結果
    """
    record = {
        "prompt": prompt[:200] + ("..." if len(prompt) > 200 else ""),
        "prompt_length": len(prompt),
        "engine": engine,
        "max_retries": max_retries,
        "quality_threshold": quality_threshold,
        "attempts": [],
        "success": False,
        "best_score": 0,
        "timestamp": datetime.now().isoformat()
    }
    
    best_result = None
    best_score = 0
    
    for attempt in range(1, max_retries + 1):
        start = time.time()
        attempt_record = {
            "attempt": attempt,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            # --- 外部推論呼び出し ---
            exec_payload = {
                "input": prompt,
                "prompt": prompt
            }
            exec_params = {
                "engine": engine,
                "safe_mode": True
            }
            if api_key:
                exec_params["api_key"] = api_key
            
            exec_resp = requests.post(
                f"{EXEC_URL}/execute",
                json=exec_payload,
                params=exec_params,
                timeout=60
            )
            
            if exec_resp.status_code != 200:
                attempt_record.update({
                    "error": f"ExecutionMini HTTP {exec_resp.status_code}",
                    "elapsed": round(time.time() - start, 2)
                })
                record["attempts"].append(attempt_record)
                continue
            
            exec_data = exec_resp.json()
            execution = exec_data.get("execution", {})
            result_text = str(execution.get("result", {}))
            
            # --- VerifierMiniによる評価 ---
            verify_resp = requests.post(
                f"{VERIFIER_URL}/verify",
                json={
                    "content": result_text,
                    "source": f"reflect_cycle_{engine}",
                    "quality_threshold": quality_threshold
                },
                timeout=15
            )
            
            if verify_resp.status_code != 200:
                attempt_record.update({
                    "error": f"VerifierMini HTTP {verify_resp.status_code}",
                    "result_preview": result_text[:200] + ("..." if len(result_text) > 200 else ""),
                    "elapsed": round(time.time() - start, 2)
                })
                record["attempts"].append(attempt_record)
                continue
            
            verify_data = verify_resp.json()
            verification = verify_data.get("verification", {})
            passed = verification.get("passed", False)
            score = verification.get("quality_score", 0)
            
            attempt_record.update({
                "score": score,
                "passed": passed,
                "elapsed": round(time.time() - start, 2),
                "result_preview": result_text[:200] + ("..." if len(result_text) > 200 else ""),
                "result_length": len(result_text),
                "verification": {
                    "safe": verification.get("safe", False),
                    "quality_score": score
                }
            })
            
            record["attempts"].append(attempt_record)
            
            # 最良結果の更新
            if score > best_score:
                best_score = score
                best_result = result_text
                record["best_score"] = best_score
                record["best_attempt"] = attempt
            
            # 成功したら終了
            if passed:
                record["success"] = True
                record["final_result"] = result_text
                break
            
            # --- PatchMiniへ失敗サンプル送信（改善材料として） ---
            if attempt < max_retries:  # 最後の試行でない場合のみ送信
                try:
                    patch_resp = requests.post(
                        f"{PATCH_URL}/learn",
                        json={
                            "category": "low_quality_output",
                            "example": result_text[:1000],  # 長すぎる場合は切り詰め
                            "score": score,
                            "attempt": attempt,
                            "engine": engine,
                            "prompt_preview": prompt[:200]
                        },
                        timeout=10
                    )
                    # エラーは無視（オプショナルな機能）
                except Exception:
                    pass
        
        except requests.exceptions.Timeout as e:
            attempt_record.update({
                "error": f"Timeout: {str(e)}",
                "elapsed": round(time.time() - start, 2)
            })
            record["attempts"].append(attempt_record)
        except Exception as e:
            attempt_record.update({
                "error": str(e),
                "elapsed": round(time.time() - start, 2)
            })
            record["attempts"].append(attempt_record)
    
    # 最終結果の設定
    if not record.get("success") and best_result:
        record["final_result"] = best_result
        record["note"] = "Best result selected despite not meeting threshold"
    
    # ログ記録
    log_reflection(record)
    
    return record


def log_reflection(record: Dict[str, Any]):
    """改善履歴をログに記録"""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def get_reflection_history(count: int = 10) -> List[Dict[str, Any]]:
    """改善履歴を取得"""
    if not LOG_FILE.exists():
        return []
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        history = [json.loads(line) for line in lines[-count:]]
        return history
    except Exception:
        return []


def get_reflection_statistics() -> Dict[str, Any]:
    """改善統計を取得"""
    if not LOG_FILE.exists():
        return {
            "total_reflections": 0,
            "success_count": 0,
            "failure_count": 0,
            "avg_attempts": 0
        }
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        records = [json.loads(line) for line in lines]
        
        total = len(records)
        success_count = sum(1 for r in records if r.get("success", False))
        failure_count = total - success_count
        
        total_attempts = sum(len(r.get("attempts", [])) for r in records)
        avg_attempts = total_attempts / total if total > 0 else 0
        
        # エンジン別統計
        engine_counts = {}
        for record in records:
            engine = record.get("engine", "unknown")
            engine_counts[engine] = engine_counts.get(engine, 0) + 1
        
        # 平均スコア
        best_scores = [r.get("best_score", 0) for r in records if r.get("best_score")]
        avg_best_score = sum(best_scores) / len(best_scores) if best_scores else 0
        
        return {
            "total_reflections": total,
            "success_count": success_count,
            "failure_count": failure_count,
            "success_rate": round(success_count / total * 100, 2) if total > 0 else 0,
            "avg_attempts": round(avg_attempts, 2),
            "avg_best_score": round(avg_best_score, 2),
            "engine_counts": engine_counts
        }
    except Exception as e:
        return {
            "total_reflections": 0,
            "success_count": 0,
            "failure_count": 0,
            "avg_attempts": 0,
            "error": str(e)
        }


def _extract_code(text: str) -> str:
    """```python ... ``` を剥がしてコードだけにする簡易ヘルパー"""
    if "```" not in text:
        return text.strip()
    
    # コードブロックを探す
    parts = text.split("```")
    for i, block in enumerate(parts):
        block_stripped = block.strip()
        # python で始まるブロック
        if block_stripped.startswith("python"):
            return "\n".join(block_stripped.splitlines()[1:]).strip()
        # 言語指定なしだが、コードっぽい（改行がある）
        elif "\n" in block_stripped and i > 0:
            return block_stripped
    
    # フォールバック：最初の非空ブロック
    for block in parts:
        if block.strip():
            return block.strip()
    
    return text.strip()


def external_reflect_cycle(
    prompt: str,
    engine: str = "local",
    max_retries: int = 2,
    quality_threshold: float = 70.0,
    api_key: Optional[str] = None,
    timeout: int = 10,
) -> Dict[str, Any]:
    """
    外部化推論版 ARC：コード生成 → 実行 → 検証 → 再試行
    
    Parameters
    ----------
    prompt : str
        推論プロンプト
    engine : str
        コード生成に使うエンジン
    max_retries : int
        最大再試行回数
    quality_threshold : float
        品質スコアの閾値
    api_key : Optional[str]
        APIキー（必要に応じて）
    timeout : int
        コード実行タイムアウト（秒）
    
    Returns
    -------
    Dict[str, Any]
        外部推論サイクル結果
    """
    attempts: List[Dict[str, Any]] = []
    best_score = 0.0
    best_attempt_idx: Optional[int] = None
    success = False
    final_result = ""
    rar_reused = False
    
    headers = {"Content-Type": "application/json"}
    
    # 0) RAR: 類似コードの検索
    try:
        lp_resp = requests.post(
            f"{LIFEPACK_URL}/lifepack/search_external",
            json={"prompt": prompt, "top_k": 3, "min_score": 0.3},
            timeout=5
        )
        if lp_resp.status_code == 200:
            candidates = lp_resp.json().get("matches", [])
            if candidates:
                best_candidate = candidates[0]
                reasoning_code = best_candidate.get("reasoning_code", "")
                similarity_score = best_candidate.get("similarity_score", 0.0)
                
                if reasoning_code and similarity_score >= 0.3:
                    logger.info(
                        f"[ReflectMini] RAR reuse: Found code from {best_candidate.get('id', 'unknown')} "
                        f"(similarity: {similarity_score:.3f})"
                    )
                    
                    # 再利用コードを実行して検証
                    t0 = time.time()
                    ext_payload = {
                        "prompt": prompt,
                        "reasoning_code": reasoning_code,
                        "timeout": timeout
                    }
                    
                    ext_resp = requests.post(
                        f"{EXEC_URL}/external_reason",
                        json=ext_payload,
                        timeout=timeout + 5,
                        headers=headers
                    )
                    
                    if ext_resp.status_code == 200:
                        ext_data = ext_resp.json().get("external_reasoning", {})
                        result = ext_data.get("result", {})
                        verification = ext_data.get("verification", {}) or {}
                        score = float(verification.get("quality_score", 0.0))
                        passed = bool(verification.get("passed", False)) and score >= quality_threshold
                        elapsed = round(time.time() - t0, 2)
                        
                        attempt_record = {
                            "attempt": 0,  # RAR再利用は0として記録
                            "score": score,
                            "passed": passed,
                            "elapsed": elapsed,
                            "reasoning_code_preview": reasoning_code[:200] + ("..." if len(reasoning_code) > 200 else ""),
                            "exec_result": result,
                            "verification": verification,
                            "rar_reused": True,
                            "rar_similarity": similarity_score,
                            "rar_source_id": best_candidate.get("id")
                        }
                        attempts.append(attempt_record)
                        
                        if passed:
                            success = True
                            best_score = score
                            best_attempt_idx = 0
                            stdout = result.get("stdout", "")
                            if stdout:
                                final_result = stdout
                            rar_reused = True
                            
                            # 成功したのでそのまま終了
                            reflection = {
                                "prompt": prompt,
                                "engine": engine,
                                "max_retries": max_retries,
                                "quality_threshold": quality_threshold,
                                "attempts": attempts,
                                "success": success,
                                "best_score": best_score,
                                "best_attempt": best_attempt_idx,
                                "mode": "external_reason",
                                "rar_reused": rar_reused,
                                "timestamp": datetime.now().isoformat(),
                                "final_result": final_result
                            }
                            log_reflection(reflection)
                            return reflection
                        else:
                            logger.info(
                                f"[ReflectMini] RAR code failed verification (score: {score:.2f}), "
                                "falling back to code generation"
                            )
    except requests.exceptions.RequestException as e:
        logger.warning(f"[ReflectMini] RAR search failed: {e}")
    except Exception as e:
        logger.warning(f"[ReflectMini] RAR reuse failed: {e}")
    
    # RAR再利用が失敗または見つからなかった場合、通常のコード生成ループへ
    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        attempt_record: Dict[str, Any] = {
            "attempt": attempt,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            # 1) コード生成（ExecutionMini /execute を使って「コードだけ出せ」プロンプト）
            gen_prompt = (
                "You are a reasoning engine.\n"
                "User task:\n"
                f"{prompt}\n\n"
                "Return ONLY Python code that solves the task.\n"
                "Do not include explanations or Markdown, no comments.\n"
                "Just the code."
            )
            
            gen_payload = {
                "input": gen_prompt,
                "prompt": gen_prompt
            }
            gen_params = {"engine": engine, "safe_mode": True}
            if api_key:
                gen_params["api_key"] = api_key
            
            gen_resp = requests.post(
                f"{EXEC_URL}/execute",
                json=gen_payload,
                params=gen_params,
                timeout=60,
                headers=headers
            )
            gen_resp.raise_for_status()
            gen_data = gen_resp.json()
            
            # レスポンスからテキストを抽出
            execution_data = gen_data.get("execution", {})
            result_data = execution_data.get("result", {})
            
            # 様々な形式に対応
            if isinstance(result_data, dict):
                raw_text = result_data.get("text", "") or result_data.get("content", "") or str(result_data)
            elif isinstance(result_data, str):
                raw_text = result_data
            else:
                raw_text = str(result_data)
            
            reasoning_code = _extract_code(raw_text)
            
            if not reasoning_code:
                attempt_record.update({
                    "error": "Failed to extract code from LLM response",
                    "raw_response": raw_text[:200],
                    "elapsed": round(time.time() - t0, 2)
                })
                attempts.append(attempt_record)
                continue
            
            attempt_record["reasoning_code_preview"] = reasoning_code[:200] + ("..." if len(reasoning_code) > 200 else "")
            
            # 2) コード実行＋Verifier（/external_reason）
            ext_payload = {
                "prompt": prompt,
                "reasoning_code": reasoning_code,
                "timeout": timeout
            }
            
            ext_resp = requests.post(
                f"{EXEC_URL}/external_reason",
                json=ext_payload,
                timeout=timeout + 5,
                headers=headers
            )
            ext_resp.raise_for_status()
            ext_data = ext_resp.json().get("external_reasoning", {})
            
            result = ext_data.get("result", {})
            verification = ext_data.get("verification", {}) or {}
            score = float(verification.get("quality_score", 0.0))
            passed = bool(verification.get("passed", False)) and score >= quality_threshold
            
            elapsed = round(time.time() - t0, 2)
            
            attempt_record.update({
                "score": score,
                "passed": passed,
                "elapsed": elapsed,
                "exec_result": result,
                "verification": verification
            })
            
            attempts.append(attempt_record)
            
            # ベスト更新
            if score > best_score:
                best_score = score
                best_attempt_idx = attempt
                # ベスト結果のstdoutを保存
                stdout = result.get("stdout", "")
                if stdout:
                    final_result = stdout
            
            # 3) PatchMini にフィードバック（成功/失敗どちらも）
            try:
                feedback = {
                    "mode": "external_reason",
                    "success": passed,
                    "prompt": prompt,
                    "reasoning_code": reasoning_code,
                    "score": score,
                    "exec_result": result,
                    "verification": verification,
                    "attempt": attempt,
                    "category": "external_reason_success" if passed else "external_reason_failure"
                }
                requests.post(f"{PATCH_URL}/learn", json=feedback, timeout=5)
                logger.info(f"[ReflectMini] Sent feedback to PatchMini for attempt {attempt}")
                
                # 成功した場合はLifePackにも直接保存（二重保存を避けるため、/learn経由で保存されるが念のため）
                if passed and score >= quality_threshold:
                    try:
                        requests.post(
                            f"{LIFEPACK_URL}/lifepack/store_external",
                            json={
                                "prompt": prompt,
                                "reasoning_code": reasoning_code,
                                "score": score,
                                "verification": verification
                            },
                            timeout=5
                        )
                    except Exception:
                        pass  # 失敗しても続行
            except Exception as e:
                # 学習失敗しても本体ループは止めない
                logger.warning(f"[ReflectMini] Failed to send feedback to PatchMini: {e}")
            
            if passed:
                success = True
                break
            
        except requests.exceptions.RequestException as e:
            error_msg = f"API request failed: {e}"
            logger.error(f"[ReflectMini] External reflect attempt {attempt} failed: {error_msg}")
            attempt_record.update({
                "error": error_msg,
                "elapsed": round(time.time() - t0, 2)
            })
            attempts.append(attempt_record)
        except Exception as e:
            error_msg = f"Unexpected error: {e}"
            logger.error(f"[ReflectMini] External reflect attempt {attempt} failed: {error_msg}")
            attempt_record.update({
                "error": error_msg,
                "elapsed": round(time.time() - t0, 2)
            })
            attempts.append(attempt_record)
        
        time.sleep(1)  # 次の試行までのクールダウン
    
    reflection = {
        "prompt": prompt,
        "engine": engine,
        "max_retries": max_retries,
        "quality_threshold": quality_threshold,
        "attempts": attempts,
        "success": success,
        "best_score": best_score,
        "best_attempt": best_attempt_idx,
        "mode": "external_reason",
        "rar_reused": rar_reused,
        "timestamp": datetime.now().isoformat(),
        "final_result": final_result
    }
    
    # ログに保存
    log_reflection(reflection)
    
    return reflection

