"""
Dummy policy utilities used by the PDCA auto-cycle sandbox.

🎯 目的:
DummyPolicy に default_route 属性と簡易 get_route() メソッドを追加。
router._run_internal 内のルーティング参照を安全に通す。
"""


class DummyPolicy:
    """
    PDCAルートの制御ポリシーを模倣するダミークラス。
    現時点では固定ルート "default" のみを返す。
    """

    def __init__(self) -> None:
        # デフォルトルートとスコア下限を定義
        self.default_route = "default"
        self.score_floor = 0.3  # 0〜1の範囲で安全値
        self.last_route: str | None = None

    def get_route(self, prompt=None, metadata=None) -> str:
        """
        ダミーのルーティング判定関数。常に 'default' を返す。
        """
        self.last_route = self.default_route
        print(f"[DummyPolicy] Routing via '{self.default_route}' (score_floor={self.score_floor})")
        return self.default_route

    def choose(self, score: float = None, looped: bool = False, *args, **kwargs) -> str:
        """
        SwitchPolicyのインターフェースに合わせたchoose()メソッド。
        scoreとloopedを受け取り、常にdefault_routeを返す。
        引数が不正でも必ず文字列を返す。
        """
        try:
            # scoreとloopedが正しく渡された場合の処理
            if score is not None:
                print(f"[DummyPolicy] choose(score={score:.3f}, looped={looped}) -> '{self.default_route}'")
            else:
                # 後方互換性のため、古い呼び出し方にも対応
                options = args[0] if args else None
                if options and isinstance(options, (list, tuple)):
                    choice = options[0] if options else self.default_route
                    print(f"[DummyPolicy] choose(options={options}) -> '{choice}' (legacy mode)")
                    return choice
                print(f"[DummyPolicy] choose() -> '{self.default_route}' (fallback)")
            return self.default_route
        except Exception as e:
            print(f"[DummyPolicy] Error in choose(): {e} -> fallback to '{self.default_route}'")
            return self.default_route

    def reset(self) -> None:
        """
        内部状態のリセット。
        """
        self.last_route = None
        print("[DummyPolicy] Reset complete.")


