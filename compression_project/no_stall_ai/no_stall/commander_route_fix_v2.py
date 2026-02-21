# Commander zero_token/route エンドポイントの修正パッチ
# 最初のエンドポイント（3033行目付近）のみを修正

# 修正箇所1: mini_candidates_infoの初期化（3061行目）
# 変更前:
#     mini_names = None
# 変更後:
#     mini_names = None
#     mini_candidates_info = []

# 修正箇所2: 候補情報の構築と保存（3085-3095行目）
# 変更前:
#     if data.get("status") == "ok":
#         candidates = data.get("candidates", [])
#         mini_names = []
#         for candidate in candidates:
#             mini_id = candidate.get("mini_id", "")
#             mini_names.append(mini_id)
# 変更後:
#     if data.get("status") == "ok":
#         candidates = data.get("candidates", [])
#         mini_names = []
#         mini_candidates_info = []
#         for candidate in candidates:
#             mini_id = candidate.get("mini_id", "")
#             port = candidate.get("port")
#             host = candidate.get("host", "127.0.0.1")
#             url = f"http://{host}:{port}"
#             
#             mini_names.append(mini_id)
#             mini_candidates_info.append({
#                 "mini_id": mini_id,
#                 "port": port,
#                 "host": host,
#                 "url": url,
#                 "role": candidate.get("role", ""),
#                 "metadata": candidate.get("metadata", {})
#             })

# 修正箇所3: 統合実行時の候補情報渡し（3099-3106行目）
# 変更前:
#     if mini_names and len(mini_names) > 1:
#         response = _zero_token_router.dispatch_with_integration(
#             request,
#             mini_names=mini_names,
#             integration_strategy=integration_strategy,
#             use_integration=True
#         )
# 変更後:
#     if mini_names and len(mini_names) > 1:
#         _zero_token_router._current_candidates_info = mini_candidates_info
#         try:
#             response = _zero_token_router.dispatch_with_integration(
#                 request,
#                 mini_names=mini_names,
#                 integration_strategy=integration_strategy,
#                 use_integration=True
#             )
#         finally:
#             if hasattr(_zero_token_router, '_current_candidates_info'):
#                 delattr(_zero_token_router, '_current_candidates_info')



