"""
llm_optimizer_mini.py
LLM最適化レコメンドMini

検出されたLLMに基づいて最適化レコメンドを生成するMiniサービス
- LLM性能評価
- 使用シナリオ別の推奨
- 設定最適化提案
- 統合方法の提案
"""

import json
from typing import Dict, List, Optional, Any
from datetime import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging

from ..mini_base import MiniBase

logger = logging.getLogger("llm_optimizer.mini")

app = FastAPI(title="LLM Optimizer Mini")


class OptimizationRequest(BaseModel):
    """最適化レコメンドリクエスト"""
    detected_llms: List[Dict[str, Any]]
    use_case: str = "general"  # general, code, analysis, chat, etc.
    priority: str = "performance"  # performance, cost, quality


class OptimizationRecommendation(BaseModel):
    """最適化レコメンド"""
    recommended_llm: Dict[str, Any]
    alternative_llms: List[Dict[str, Any]]
    optimization_settings: Dict[str, Any]
    integration_guide: Dict[str, Any]
    reasoning: List[str]


class LLMOptimizerMini(MiniBase):
    """
    LLM最適化レコメンドMini
    
    検出されたLLMに基づいて最適化レコメンドを生成
    """
    
    def __init__(
        self,
        mini_id: str = "llm_optimizer_001",
        hub_api_url: str = "http://127.0.0.1:8100",
        heartbeat_interval: int = 10,
    ):
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "optimize", "recommend"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="optimization",
        )
        
        # 使用シナリオ別の推奨設定
        self.use_case_configs = {
            "general": {
                "temperature": 0.7,
                "max_tokens": 2048,
                "priority_models": ["deepseek-chat", "llama", "mistral"],
            },
            "code": {
                "temperature": 0.2,
                "max_tokens": 4096,
                "priority_models": ["deepseek-coder", "codellama", "starcoder"],
            },
            "analysis": {
                "temperature": 0.1,
                "max_tokens": 4096,
                "priority_models": ["deepseek-chat", "llama", "mistral"],
            },
            "chat": {
                "temperature": 0.8,
                "max_tokens": 1024,
                "priority_models": ["deepseek-chat", "llama", "mistral"],
            },
        }
        
        logger.info("LLMOptimizerMini initialized")
    
    def generate_recommendations(
        self,
        detected_llms: List[Dict[str, Any]],
        use_case: str = "general",
        priority: str = "performance",
    ) -> Dict[str, Any]:
        """
        最適化レコメンドを生成
        
        Parameters
        ----------
        detected_llms : List[Dict[str, Any]]
            検出されたLLMリスト
        use_case : str
            使用シナリオ
        priority : str
            優先度（performance, cost, quality）
        
        Returns
        -------
        Dict[str, Any]
            最適化レコメンド
        """
        if not detected_llms:
            return {
                "recommended_llm": None,
                "alternative_llms": [],
                "optimization_settings": {},
                "integration_guide": {},
                "reasoning": ["LLMが検出されませんでした"],
            }
        
        # 利用可能なLLMをフィルタ
        available_llms = [llm for llm in detected_llms if llm.get("status") == "available"]
        
        if not available_llms:
            return {
                "recommended_llm": None,
                "alternative_llms": [],
                "optimization_settings": {},
                "integration_guide": {},
                "reasoning": ["利用可能なLLMが見つかりませんでした"],
            }
        
        # 使用シナリオ設定を取得
        use_case_config = self.use_case_configs.get(use_case, self.use_case_configs["general"])
        
        # 最適なLLMを選択
        recommended_llm = self._select_best_llm(available_llms, use_case_config, priority)
        
        # 代替LLMを選択
        alternative_llms = [
            llm for llm in available_llms
            if llm["endpoint"] != recommended_llm["endpoint"]
        ][:3]  # 上位3つ
        
        # 最適化設定を生成
        optimization_settings = self._generate_optimization_settings(
            recommended_llm,
            use_case_config,
            priority,
        )
        
        # 統合ガイドを生成
        integration_guide = self._generate_integration_guide(recommended_llm)
        
        # 推奨理由を生成
        reasoning = self._generate_reasoning(
            recommended_llm,
            use_case_config,
            priority,
        )
        
        return {
            "recommended_llm": recommended_llm,
            "alternative_llms": alternative_llms,
            "optimization_settings": optimization_settings,
            "integration_guide": integration_guide,
            "reasoning": reasoning,
            "use_case": use_case,
            "priority": priority,
            "timestamp": datetime.now().isoformat(),
        }
    
    def _select_best_llm(
        self,
        available_llms: List[Dict[str, Any]],
        use_case_config: Dict[str, Any],
        priority: str,
    ) -> Dict[str, Any]:
        """最適なLLMを選択"""
        # スコアを計算
        scored_llms = []
        
        for llm in available_llms:
            score = 0.0
            
            # レイテンシスコア（低いほど良い）
            latency = llm.get("latency_ms", 1000)
            if latency:
                latency_score = max(0, 100 - latency / 10)  # 100ms = 90点、1000ms = 0点
                score += latency_score * 0.3
            
            # モデル数スコア（多いほど良い）
            models = llm.get("models", [])
            model_score = min(len(models) * 10, 50)  # 5モデル以上で50点
            score += model_score * 0.2
            
            # 使用シナリオ適合スコア
            priority_models = use_case_config.get("priority_models", [])
            matching_models = [m for m in models if any(pm in m.lower() for pm in priority_models)]
            match_score = len(matching_models) * 20  # 1モデルマッチで20点
            score += match_score * 0.3
            
            # プロバイダースコア
            provider = llm.get("provider", "")
            if provider == "ollama":
                score += 20  # Ollamaは使いやすい
            elif provider in ["vllm", "openai_compatible"]:
                score += 15  # 互換性が高い
            
            # ステータススコア
            if llm.get("status") == "available":
                score += 10
            
            scored_llms.append((score, llm))
        
        # スコアでソート
        scored_llms.sort(key=lambda x: x[0], reverse=True)
        
        return scored_llms[0][1] if scored_llms else available_llms[0]
    
    def _generate_optimization_settings(
        self,
        llm: Dict[str, Any],
        use_case_config: Dict[str, Any],
        priority: str,
    ) -> Dict[str, Any]:
        """最適化設定を生成"""
        settings = {
            "temperature": use_case_config.get("temperature", 0.7),
            "max_tokens": use_case_config.get("max_tokens", 2048),
            "timeout": 60,
        }
        
        # プロバイダー別の設定
        provider = llm.get("provider", "")
        
        if provider == "ollama":
            settings.update({
                "base_url": f"{llm['endpoint']}/api/generate",
                "model": self._select_best_model(llm.get("models", []), use_case_config),
                "stream": False,
            })
        elif provider in ["vllm", "openai_compatible", "lm_studio"]:
            settings.update({
                "base_url": f"{llm['endpoint']}/v1",
                "model": self._select_best_model(llm.get("models", []), use_case_config),
                "api_type": "open_ai",
            })
        
        # 優先度に応じた調整
        if priority == "performance":
            settings["temperature"] *= 0.9  # 少し低めにして高速化
            settings["max_tokens"] = min(settings["max_tokens"], 1536)  # トークン数を制限
        elif priority == "quality":
            settings["temperature"] *= 1.1  # 少し高めにして創造性向上
            settings["max_tokens"] = min(settings["max_tokens"] * 1.5, 4096)
        
        return settings
    
    def _select_best_model(
        self,
        models: List[str],
        use_case_config: Dict[str, Any],
    ) -> str:
        """最適なモデルを選択"""
        if not models:
            return "default"
        
        priority_models = use_case_config.get("priority_models", [])
        
        # 優先モデルから選択
        for priority_model in priority_models:
            for model in models:
                if priority_model.lower() in model.lower():
                    return model
        
        # 優先モデルが見つからない場合は最初のモデル
        return models[0]
    
    def _generate_integration_guide(self, llm: Dict[str, Any]) -> Dict[str, Any]:
        """統合ガイドを生成"""
        provider = llm.get("provider", "")
        endpoint = llm.get("endpoint", "")
        
        guide = {
            "provider": provider,
            "endpoint": endpoint,
            "code_example": "",
            "config_example": {},
        }
        
        if provider == "ollama":
            guide["code_example"] = f"""
from no_stall_ai.no_stall.minis.deepseek_worker_core import DeepSeekWorkerCore

worker = DeepSeekWorkerCore(
    base_url="{endpoint}/api/generate",
    model_name="{self._select_best_model(llm.get('models', []), self.use_case_configs['general'])}",
    timeout=60,
)
"""
            guide["config_example"] = {
                "base_url": f"{endpoint}/api/generate",
                "model_name": self._select_best_model(llm.get("models", []), self.use_case_configs["general"]),
            }
        
        elif provider in ["vllm", "openai_compatible", "lm_studio"]:
            guide["code_example"] = f"""
from openai import OpenAI

client = OpenAI(
    base_url="{endpoint}/v1",
    api_key="not-needed",
)
"""
            guide["config_example"] = {
                "base_url": f"{endpoint}/v1",
                "api_key": "not-needed",
            }
        
        return guide
    
    def _generate_reasoning(
        self,
        llm: Dict[str, Any],
        use_case_config: Dict[str, Any],
        priority: str,
    ) -> List[str]:
        """推奨理由を生成"""
        reasoning = []
        
        provider = llm.get("provider", "")
        latency = llm.get("latency_ms")
        models = llm.get("models", [])
        
        reasoning.append(f"プロバイダー: {provider} - 互換性と使いやすさを考慮")
        
        if latency:
            if latency < 100:
                reasoning.append(f"レイテンシ: {latency:.1f}ms - 非常に高速")
            elif latency < 500:
                reasoning.append(f"レイテンシ: {latency:.1f}ms - 高速")
            else:
                reasoning.append(f"レイテンシ: {latency:.1f}ms - やや遅いが利用可能")
        
        if models:
            reasoning.append(f"利用可能モデル数: {len(models)}個")
            best_model = self._select_best_model(models, use_case_config)
            reasoning.append(f"推奨モデル: {best_model}")
        
        if priority == "performance":
            reasoning.append("優先度: パフォーマンス重視の設定を適用")
        elif priority == "quality":
            reasoning.append("優先度: 品質重視の設定を適用")
        
        return reasoning
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """タスクを実行"""
        if task == "optimize":
            result = self.generate_recommendations(
                detected_llms=params.get("detected_llms", []),
                use_case=params.get("use_case", "general"),
                priority=params.get("priority", "performance"),
            )
            return {
                "status": "ok",
                "result": result,
            }
        else:
            return super().execute_task(task, params)


# FastAPIエンドポイント

@app.post("/api/optimize", response_model=OptimizationRecommendation)
async def generate_recommendations(request: OptimizationRequest):
    """最適化レコメンドを生成"""
    optimizer = LLMOptimizerMini()
    result = optimizer.generate_recommendations(
        detected_llms=request.detected_llms,
        use_case=request.use_case,
        priority=request.priority,
    )
    return result


@app.get("/api/status")
async def get_status():
    """ステータスを取得"""
    return {
        "status": "ok",
        "mini_id": "llm_optimizer_001",
        "capabilities": ["optimize", "recommend"],
    }












