from __future__ import annotations

"""
meta_flux_router.py

MetaFluxRouter v1:
Aggregator Mini と Commander のあいだで
「次に動かすべき Mini」を決めるための軽量ルーター。

- AggregatorMini の /next_step を叩いて推薦 Mini を取得
- Commander 側から渡された候補リスト all_minis を考慮して安全に補正
- 簡易な履歴を self.history に蓄積（将来の学習に利用可能）
"""

from datetime import datetime
from typing import List, Dict, Any, Optional

import requests

from .meta_time_policy import TimeAwarePolicy
from no_stall_ai.no_stall.minis.aggregator_mini.transition_tracker import (
    TransitionTracker,
)

# Aggregator Mini のデフォルトURL
AGGREGATOR_URL = "http://127.0.0.1:8320"
COMMANDER_URL_DEFAULT = "http://127.0.0.1:8200"


class MetaFluxRouter:
    """
    Aggregator と Commander のあいだで Mini 経路を調整するルーター。

    v1 ではシンプルに:
      1. AggregatorMini の /next_step から推薦 Mini を取得
      2. Commander 側の候補 all_minis から安全に補正して 1 件を返却
      3. 決定履歴を self.history に蓄積
    """

    def __init__(
        self,
        aggregator_url: str = AGGREGATOR_URL,
        commander_url: str = COMMANDER_URL_DEFAULT,
    ) -> None:
        self.aggregator_url = aggregator_url.rstrip("/")
        self.commander_url = commander_url.rstrip("/")
        self.history: List[Dict[str, Any]] = []
        # 時間軸ポリシー（必要に応じてスコア補正に利用）
        try:
            self.time_policy: Optional[TimeAwarePolicy] = TimeAwarePolicy()
        except Exception as e:
            print(f"[MetaFluxRouter] TimeAwarePolicy init failed: {e}")
            self.time_policy = None
        # 経路学習トラッカー（A->B の成功率を参照）
        try:
            self.transition_tracker: Optional[TransitionTracker] = TransitionTracker()
        except Exception as e:
            print(f"[MetaFluxRouter] TransitionTracker init failed: {e}")
            self.transition_tracker = None

        # 経路回避設定（将来は外部設定ファイルから読み込んでもよい）
        self.route_avoid_config: Dict[str, Any] = {
            "success_threshold": 0.3,  # この成功率未満は危険経路とみなす
            "min_count": 5,            # 評価に必要な最小履歴数
            "penalty_mode": "zero",    # "zero" or "reduce" などに拡張可能
        }

        # Task routing 用のハンドラマップ
        # 例: {"github.publish": self._handle_github_publish}
        self.task_handlers: Dict[str, Any] = {
            "github.create_repo": self._handle_github_create_repo,
            "github.push_local": self._handle_github_push_local,
            "github.setup_actions": self._handle_github_setup_actions,
            "github.publish": self._handle_github_publish,
            "github.create_branch": self._handle_github_create_branch,
            "github.create_issue": self._handle_github_create_issue,
            "github.create_release": self._handle_github_create_release,
            "github.start_feature": self._handle_github_start_feature,
            "github.create_pull_request": self._handle_github_create_pull_request,
        }

    # ---- Task routing API ------------------------------------------------------

    def route(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        シンプルな Task ルーター。

        形式:
            {
              "task": "github.publish",
              ... payload ...
            }

        といった JSON から、適切なハンドラを選んで Commander / Mini に橋渡しする。
        """
        task_name = task.get("task")

        if not isinstance(task_name, str) or not task_name:
            return {
                "status": "error",
                "stage": "meta.route",
                "message": "task フィールドが指定されていません。",
            }

        handler = self.task_handlers.get(task_name)
        if handler is None:
            return {
                "status": "error",
                "stage": "meta.route",
                "message": f"Unknown task '{task_name}'",
            }

        try:
            return handler(task)
        except Exception as e:
            return {
                "status": "error",
                "stage": f"meta.route.{task_name}",
                "message": str(e),
            }

    # ---- Aggregator 呼び出し系 -------------------------------------------------

    def _call_next_step(
        self,
        current_task: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        AggregatorMini の /next_step を呼び出して生のレスポンスを返す。

        Aggregator 側の現在の仕様:
          - GET /next_step?current_task=... で
            {
              "status": "ok",
              "recommended_mini": str | null,
              "recommendation_reason": {...},
              "all_candidates": [ {mini_name, score, ...}, ... ],
              "current_context": {...}
            }
        """
        try:
            params: Dict[str, Any] = {}
            if current_task:
                params["current_task"] = current_task
            if context:
                # クエリで投げる場合は JSON 文字列化
                import json
                params["context"] = json.dumps(context, ensure_ascii=False)

            resp = requests.get(
                f"{self.aggregator_url}/next_step",
                params=params,
                timeout=3,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"[MetaFluxRouter] /next_step 呼び出し失敗: {e}")
            return None

    # ---- Task ハンドラ: GitHub publish ----------------------------------------

    def _handle_github_publish(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/publish を叩いて、
        GitHubMini 経由で create → (actions) → push までを実行する。

        task_payload は Commander 側にそのまま転送する想定。
        """
        url = f"{self.commander_url}/commander/github/publish"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.publish",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.publish",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub create_repo ------------------------------------

    def _handle_github_create_repo(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/create_repo を叩いて
        GitHubMini 経由でリポジトリ作成だけ行う。
        """
        url = f"{self.commander_url}/commander/github/create_repo"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.create_repo",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.create_repo",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub push_local -------------------------------------

    def _handle_github_push_local(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/push_local を叩いて
        ローカルプロジェクトの push だけ行う。
        """
        url = f"{self.commander_url}/commander/github/push_local"
        try:
            resp = requests.post(url, json=task_payload, timeout=120)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.push_local",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.push_local",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub setup_actions ----------------------------------

    def _handle_github_setup_actions(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/setup_actions を叩いて
        CI Workflow 生成だけ行う。
        """
        url = f"{self.commander_url}/commander/github/setup_actions"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.setup_actions",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.setup_actions",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub create_branch ----------------------------------

    def _handle_github_create_branch(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/create_branch を叩いて
        GitHubMini 経由でブランチ作成だけ行う。
        """
        url = f"{self.commander_url}/commander/github/create_branch"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.create_branch",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.create_branch",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub create_issue -----------------------------------

    def _handle_github_create_issue(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/create_issue を叩いて
        GitHubMini 経由で Issue 作成だけ行う。
        """
        url = f"{self.commander_url}/commander/github/create_issue"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.create_issue",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.create_issue",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub create_release ---------------------------------

    def _handle_github_create_release(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/create_release を叩いて
        GitHubMini 経由で Release 作成だけ行う。
        """
        url = f"{self.commander_url}/commander/github/create_release"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.create_release",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.create_release",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub start_feature ----------------------------------

    def _handle_github_start_feature(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/start_feature を叩く合成タスク。
        """
        url = f"{self.commander_url}/commander/github/start_feature"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.start_feature",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.start_feature",
                "error": str(e),
            }

    # ---- Task ハンドラ: GitHub create_pull_request ----------------------------

    def _handle_github_create_pull_request(self, task_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commander の /commander/github/create_pull_request を叩いて
        GitHubMini 経由で PR 作成だけ行う。
        """
        url = f"{self.commander_url}/commander/github/create_pull_request"
        try:
            resp = requests.post(url, json=task_payload, timeout=60)
            resp.raise_for_status()
            return {
                "status": "ok",
                "stage": "meta.github.create_pull_request",
                "commander_response": resp.json(),
            }
        except Exception as e:
            return {
                "status": "error",
                "stage": "meta.github.create_pull_request",
                "error": str(e),
            }

    # ---- パブリックAPI ---------------------------------------------------------

    def choose_next_mini(
        self,
        all_minis: List[str],
        *,
        current_task: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        Aggregator の推薦＋簡易ヒューリスティックで「次に動かすMini」を 1 つ決定する。

        Parameters
        ----------
        all_minis : List[str]
            Commander 側で「候補」として認識している Mini ID 一覧。
            （例: ["clarify_mini", "pattern_detect_mini", "rules_mini"]）
        current_task : Optional[str]
            現在のタスクやロール名など。Aggregator 側へのヒント。
        context : Optional[Dict[str, Any]]
            追加コンテキスト。将来的に Aggregator の意思決定に利用可能。

        Returns
        -------
        Optional[str]
            選ばれた Mini ID。候補が無い場合は None。
        """
        timestamp = datetime.now().isoformat(timespec="seconds")

        if not all_minis:
            # 候補がなければ何もできない
            self.history.append(
                {
                    "time": timestamp,
                    "current_task": current_task,
                    "context": context or {},
                    "all_minis": [],
                    "aggregator_raw": None,
                    "chosen": None,
                    "reason": "no_candidates",
                }
            )
            return None

        # Aggregator から推薦を取得
        agg_raw = self._call_next_step(current_task=current_task, context=context)

        recommended: Optional[str] = None
        candidates_from_agg: List[str] = []

        if agg_raw and agg_raw.get("status") == "ok":
            recommended = agg_raw.get("recommended_mini")
            # all_candidates から mini_name を抽出（Aggregator 側の v1 仕様）
            for c in agg_raw.get("all_candidates", []):
                name = c.get("mini_name")
                if isinstance(name, str):
                    candidates_from_agg.append(name)

        # 1. Aggregator 推薦が all_minis に含まれていればそれを採用
        chosen: Optional[str] = None
        reason = "fallback"

        # 時間軸ポリシーを使って候補ごとのスコアを補正する準備
        def time_score(name: str) -> float:
            if self.time_policy is None:
                return 1.0  # 補正なし
            return self.time_policy.get_time_aware_priority(name)

        # 経路学習（TransitionTracker）を使った補正
        # 「直前に選ばれた Mini -> 候補 Mini」の成功率を参照し、
        # 危険経路（低成功率＋十分な履歴）は自動的に回避する。
        def transition_score(name: str) -> float:
            if self.transition_tracker is None or not self.history:
                return 0.5  # 中立
            prev = self.history[-1].get("chosen")
            if not isinstance(prev, str) or not prev:
                return 0.5

            # Decay込みの成功率
            sr = self.transition_tracker.get_success_rate(prev, name)
            # 生データから履歴・ブロック情報を参照
            rec = self.transition_tracker.data.get(f"{prev}->{name}", {})  # type: ignore[attr-defined]
            count = int(rec.get("count", 0) or 0)
            blocked_until_str = rec.get("blocked_until")

            avoid_th = float(self.route_avoid_config.get("success_threshold", 0.3))
            min_cnt = int(self.route_avoid_config.get("min_count", 5) or 0)
            penalty_mode = self.route_avoid_config.get("penalty_mode", "zero")

            now = datetime.now()
            if blocked_until_str:
                try:
                    blocked_until = datetime.fromisoformat(blocked_until_str)
                    if now < blocked_until:
                        # クールダウン中: 完全ブロック（または強いペナルティ）
                        print(
                            f"[RouteAvoidance] Cooling down: {prev}->{name} "
                            f"until {blocked_until.isoformat(timespec='seconds')}"
                        )
                        if penalty_mode == "zero":
                            return 0.0
                        else:
                            return max(0.0, sr * 0.3)
                    else:
                        # クールダウン終了: 再評価
                        print(
                            f"[RouteRecovery] Transition re-evaluated after cooldown: "
                            f"{prev}->{name}"
                        )
                        rec["blocked_until"] = None
                except Exception:
                    pass

            # 成功率が低く、履歴が十分ある場合は新たにブロックを検討
            if sr < avoid_th and count >= min_cnt:
                print(
                    f"[RouteAvoidance] Blocked low-success transition: "
                    f"{prev}->{name} (sr={sr:.2f}, count={count})"
                )
                # TransitionTracker.record 側が blocked_until をセットするが、
                # 念のためここでも即時反映しておく
                if blocked_until_str is None:
                    try:
                        cooldown_h = 3.0
                        blocked_until = now + timedelta(hours=cooldown_h)
                        rec["blocked_until"] = blocked_until.isoformat(timespec="seconds")
                    except Exception:
                        pass

                if penalty_mode == "zero":
                    return 0.0
                else:
                    return max(0.0, sr * 0.5)

            return sr

        if recommended and recommended in all_minis:
            chosen = recommended
            reason = "aggregator_recommended"
        else:
            # 2. Aggregator の候補群のうち、all_minis に含まれるものを優先し、
            #    時間軸スコア + 経路成功率で重み付けして最良を選ぶ
            valid_candidates = [m for m in candidates_from_agg if m in all_minis]
            if valid_candidates:
                scored: List[tuple[str, float]] = []
                for name in valid_candidates:
                    ts = time_score(name)
                    tr = transition_score(name)
                    # base=時間軸, bonus=経路成功率 (0〜1) を 0.5〜1.0 にスケール
                    final = ts * (0.5 + tr / 2.0)
                    scored.append((name, final))
                # スコアが最大のものを採用
                scored.sort(key=lambda x: x[1], reverse=True)
                chosen = scored[0][0]
                reason = "aggregator_candidates_time_and_transition_weighted"
            else:
                # 3. それでもダメなら all_minis の中から時間軸 + 経路補正で最良を選ぶ
                if len(all_minis) == 1:
                    chosen = all_minis[0]
                    reason = "first_fallback_single"
                else:
                    scored_all: List[tuple[str, float]] = []
                    for name in all_minis:
                        ts = time_score(name)
                        tr = transition_score(name)
                        final = ts * (0.5 + tr / 2.0)
                        scored_all.append((name, final))
                    scored_all.sort(key=lambda x: x[1], reverse=True)
                    chosen = scored_all[0][0]
                    reason = "time_and_transition_fallback"

        # 履歴を記録
        self.history.append(
            {
                "time": timestamp,
                "current_task": current_task,
                "context": context or {},
                "all_minis": list(all_minis),
                "aggregator_raw": agg_raw,
                "chosen": chosen,
                "reason": reason,
            }
        )

        print(
            f"[MetaFluxRouter] next_mini={chosen} (reason={reason}, "
            f"recommended={recommended}, candidates={candidates_from_agg})"
        )
        return chosen

    def summarize_history(self, limit: int = 20) -> Dict[str, Any]:
        """
        直近の決定履歴を要約して返す。
        Commander 側やダッシュボードからの可視化用。
        """
        recent = self.history[-limit:] if limit > 0 else list(self.history)
        total = len(self.history)

        # Mini ごとの選択回数
        counts: Dict[str, int] = {}
        for h in self.history:
            c = h.get("chosen")
            if not c:
                continue
            counts[c] = counts.get(c, 0) + 1

        most_frequent = None
        if counts:
            most_frequent = max(counts, key=counts.get)

        return {
            "total_decisions": total,
            "most_frequent": most_frequent,
            "counts": counts,
            "recent": recent,
        }


