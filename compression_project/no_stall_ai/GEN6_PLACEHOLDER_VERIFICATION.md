# Gen-6 Placeholder Application 修正の確認ガイド

## 現状

```
✗ Tracker が空 (success_rates: 0 entries)
✗ Gen-7 は confidence_updates = 0
✗ Mutations だけ生成される (実は Gen-4, Gen-5 同様)
```

## 確認すべき項目

### 1. Gen-6 実装で placeholder が追加されているか？

[gen6_law_application.py](gen6_law_application.py) をチェック：

- [ ] "placeholder" という文字列が存在するか
- [ ] law が見つかったが condition=no の場合に tracker.record() が呼ばれているか  
- [ ] success_rate が 0 ではなく微小正値（例：0.05）で記録されているか

**確認コマンド:**
```powershell
Select-String "placeholder\|record\|success_rate" gen6_law_application.py
```

### 2. run_observation_cycle.py が実際に Gen-6 を呼び出しているか？

[run_observation_cycle.py](run_observation_cycle.py) をチェック：

- [ ] Gen6LawApplicationEngine がインスタンス化されているか
- [ ] apply() または同等メソッドが呼ばれているか

### 3. Tracker 記録メカニズムが機能しているか？

[law_applicator.py](law_applicator.py) (LawApplicationTracker クラス) をチェック：

- [ ] `record()` メソッドが存在するか
- [ ] success_rate が辞書に保存されているか（0 ではなく）
- [ ] JSON ファイルに persist されているか

## 次のステップ

以下の順で確認してください：

1. **gen6_law_application.py の差分を見る**
   ```powershell
   git diff gen6_law_application.py
   ```

2. **tracker record 呼び出しを確認**
   ```powershell
   Select-String "\.record\(" gen6_law_application.py
   ```

3. **一度だけ run_observation_cycle.py を実行して tracker 状態を確認**
   - run_observation_cycle は timeout 傾向があるため、バックグラウンド実行後に tracker を確認するのが良い
   
   ```powershell
   # バックグラウンド開始
   Start-Process -NoNewWindow -FilePath python -ArgumentList "run_observation_cycle.py"
   
   # 60秒待機
   Start-Sleep -Seconds 60
   
   # Tracker 確認
   $t = Get-Content 'nostall_os/state/law_application_tracker.json' | ConvertFrom-Json
   $t.success_rates.Count
   ```

4. **tracker に data が入った場合**
   ```powershell
   python light_gen7_check.py
   ```
   を再実行 → confidence_updates が 0 ではなくなるはず

## トラブルシューティング

**Q: run_observation_cycle.py が遅い / timeout する**
A: nostall_parallel_runner が重い可能性。軽量版の observation cycle スクリプトを作成したい場合は共有してください。

**Q: Tracker が更新されない場合**
A: Gen-6 の placeholder 実装を確認し、record() 呼び出しが実際に実行されているかログ出力を追加してください。

**Q: Success_rate が全て 0 の場合**
A: Placeholder success_rate の値（現在 0.05 想定）が記録されているか確認してください。
