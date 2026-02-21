"""
zero_token_types.py
Zero-Token Communication Protocol - 型定義

記号ベース通信のリクエスト/レスポンス型を定義
"""
from __future__ import annotations

from typing import Dict, Any, Optional, List, Literal
from pydantic import BaseModel, Field


class ZeroTokenRequest(BaseModel):
    """
    ゼロトークン通信リクエスト
    
    Commander → Mini への記号ベースリクエスト
    """
    op: Literal["clarify", "fix", "check", "generate", "execute", "analyze"] = Field(
        ...,
        description="操作タイプ"
    )
    intent: str = Field(
        ...,
        description="意図・タスクタイプ（例: 'create_mini', 'fix_error'）"
    )
    args: Dict[str, Any] = Field(
        ...,
        description="操作に必要な引数"
    )
    mode: Literal["zero_token", "hybrid", "natural"] = Field(
        default="zero_token",
        description="通信モード"
    )


class ZeroTokenResponse(BaseModel):
    """
    ゼロトークン通信レスポンス
    
    Mini → Commander への記号ベースレスポンス
    """
    result: Literal["ok", "error", "partial", "retry"] = Field(
        ...,
        description="結果ステータス"
    )
    next: Optional[Literal["check", "fix", "generate", "execute", "done", "abort"]] = Field(
        default=None,
        description="次の推奨操作"
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="信頼度（0.0-1.0）"
    )
    residual_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="行動残差スコア（0.0に近いほど理想的な判断、大きいほどズレがある）"
    )
    data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="結果データ（操作タイプによって異なる）"
    )
    error: Optional[Dict[str, Any]] = Field(
        default=None,
        description="エラー情報（result='error'の場合）"
    )


class ZeroTokenRouteResult(BaseModel):
    """
    ルーティング結果
    
    Commander が次の操作を決定した結果
    """
    action: Literal["check", "fix", "generate", "execute", "done", "abort", "fallback_natural"] = Field(
        ...,
        description="次のアクション"
    )
    target_mini: Optional[str] = Field(
        default=None,
        description="対象 Mini 名（action が Mini 操作の場合）"
    )
    reason: str = Field(
        ...,
        description="ルーティング理由"
    )
    confidence: float = Field(
        default=1.0,
        description="ルーティングの信頼度"
    )
    residual_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        description="ルーティング判断の残差スコア（0.0に近いほど理想的な判断）"
    )

