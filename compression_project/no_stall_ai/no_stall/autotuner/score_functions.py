"""
score_functions.py

Clarify と Commit のデフォルト評価係数を正式採用した "公式版" スコアロジック
ロール別スコア関数（Reviewer, Optimizer）も追加

TODO: 今後 drift_score を正則化項に入れる予定
- drift_score が大きい（意味がズレている）Mini にペナルティをかける
- 例: score = base_score - (drift_score * penalty_weight)
"""


def score_clarify(success_rate: float, error_rate: float, avg_latency: float, avg_drift: float = 0.0, lambda_drift: float = 0.0) -> float:
    """
    Clarify Mini のスコアを計算
    
    Parameters
    ----------
    success_rate : float
        成功率（0.0 〜 1.0）
    error_rate : float
        エラー率（0.0 〜 1.0）
    avg_latency : float
        平均レイテンシ（ミリ秒）
    avg_drift : float
        平均 drift_score（0.0 〜 1.0、デフォルト: 0.0）
    lambda_drift : float
        drift 正則化係数（デフォルト: 0.0 = 無効）
    
    Returns
    -------
    float
        計算されたスコア
    """
    base_score = (
        (success_rate * 1.6)
        - (error_rate * 3.5)
        - (avg_latency / 250.0)
    )
    # Drift 正則化項を追加
    effective_score = base_score - lambda_drift * avg_drift
    return round(effective_score, 4)


def score_commit(success_rate: float, error_rate: float, avg_latency: float, avg_drift: float = 0.0, lambda_drift: float = 0.0) -> float:
    """
    Commit Mini のスコアを計算
    
    Parameters
    ----------
    success_rate : float
        成功率（0.0 〜 1.0）
    error_rate : float
        エラー率（0.0 〜 1.0）
    avg_latency : float
        平均レイテンシ（ミリ秒）
    avg_drift : float
        平均 drift_score（0.0 〜 1.0、デフォルト: 0.0）
    lambda_drift : float
        drift 正則化係数（デフォルト: 0.0 = 無効）
    
    Returns
    -------
    float
        計算されたスコア
    
    Note
    ----
    Commit の評価を強めにしてある
    latency 係数は Clarify → Commit の重さに合わせて変えてある
    どちらも "経験則＋PoC向け設計" のバランスになってる
    """
    base_score = (
        (success_rate * 2.3)
        - (error_rate * 6.0)
        - (avg_latency / 180.0)
    )
    # Drift 正則化項を追加
    effective_score = base_score - lambda_drift * avg_drift
    return round(effective_score, 4)


def score_reviewer(success_rate: float, error_rate: float, avg_latency: float, avg_drift: float = 0.0, lambda_drift: float = 0.0) -> float:
    """
    Reviewer Mini のスコアを計算
    
    Parameters
    ----------
    success_rate : float
        成功率（0.0 〜 1.0）
    error_rate : float
        エラー率（0.0 〜 1.0）
    avg_latency : float
        平均レイテンシ（ミリ秒）
    avg_drift : float
        平均 drift_score（0.0 〜 1.0、デフォルト: 0.0）
    lambda_drift : float
        drift 正則化係数（デフォルト: 0.0 = 無効）
    
    Returns
    -------
    float
        計算されたスコア
    
    Note
    ----
    Reviewerは品質重視なので、エラー率のペナルティを強めに設定
    """
    # quality_signalは現時点では1.0固定（将来的に拡張可能）
    quality_signal = 1.0
    
    base_score = (
        (success_rate * 1.8)
        - (error_rate * 4.0)
        - (avg_latency / 300.0)
        + (quality_signal * 0.7)
    )
    # Drift 正則化項を追加
    effective_score = base_score - lambda_drift * avg_drift
    return round(effective_score, 4)


def score_optimizer(success_rate: float, error_rate: float, avg_latency: float, avg_drift: float = 0.0, lambda_drift: float = 0.0) -> float:
    """
    Optimizer Mini のスコアを計算
    
    Parameters
    ----------
    success_rate : float
        成功率（0.0 〜 1.0）
    error_rate : float
        エラー率（0.0 〜 1.0）
    avg_latency : float
        平均レイテンシ（ミリ秒）
    avg_drift : float
        平均 drift_score（0.0 〜 1.0、デフォルト: 0.0）
    lambda_drift : float
        drift 正則化係数（デフォルト: 0.0 = 無効）
    
    Returns
    -------
    float
        計算されたスコア
    
    Note
    ----
    Optimizerは速度と品質のバランス重視
    compression_ratioは現時点では0.5固定（将来的に拡張可能）
    """
    # compression_ratioは現時点では0.5固定（将来的に拡張可能）
    compression_ratio = 0.5
    
    base_score = (
        (success_rate * 1.5)
        - (error_rate * 3.0)
        - (avg_latency / 250.0)
        + (compression_ratio * 0.6)
    )
    # Drift 正則化項を追加
    effective_score = base_score - lambda_drift * avg_drift
    return round(effective_score, 4)


# ロール別スコア関数のマッピング
ROLE_SCORERS = {
    "clarify": score_clarify,
    "commit": score_commit,
    "reviewer": score_reviewer,
    "optimizer": score_optimizer,
}

