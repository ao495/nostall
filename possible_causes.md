# CLI AccessViolationException の考えられる原因

1. Windows OS 側の COM インターフェイス変更
   - `VirtualDesktop11.cs` は特定ビルドに依存。最新の `IVirtualDesktopManagerInternal` と不一致があると `CreateDesktop()` が落ちる。
   - 特に Windows 11 の 22H2 / 23H2 / 24H2 は GUID や内部実装が変わりやすい。

2. 非インタラクティブ環境での実行
   - サービス・リモートセッション・バックグラウンドなど GUI のない環境では COM が利用できず `AccessViolationException` が発生しやすい。

3. サードパーティ製仮想デスクトップツール・セキュリティ製品の干渉
   - 他のツールが同じ COM を操作している場合、競合で落ちることがある。
   - 標準ユーザーやセキュリティソフト、グループポリシーが仮想デスクトップ API をブロックすることもある。

4. 権限不足・COM サービス無効
   - 実行ユーザーに必要な権限がない、または関連サービスが停止している。

5. 旧ラッパー DLL の使用
   - 古い `VirtualDesktop11` を使うと最新 OS と合わない。

6. COM 初期化が不適切 (STA/MTA)
   - `Program.Main` に `[STAThread]` 属性が付いていないと仮想デスクトップ操作でクラッシュする場合がある。

7. 仮想デスクトップ COM 呼び出しが非 GUI セッションで行われている
   - ローカル GUI セッションで実行する必要がある。


