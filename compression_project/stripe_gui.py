"""
Flux Stripe Manager - GUI統合版

stripe_checkout.py と stripe_auto_loader.py を統合したGUIアプリケーション
"""

import os
import sys
import subprocess
import webbrowser
import threading
from pathlib import Path
from datetime import datetime
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import stripe
from dotenv import dotenv_values


class StripeManagerGUI:
    """Stripe Manager GUI メインクラス"""

    def __init__(self, root):
        self.root = root
        self.root.title("Flux Stripe Manager")
        self.root.geometry("640x480")
        self.root.resizable(True, True)

        # モード変数
        self.mode_var = tk.StringVar(value="test")
        self.current_env = {}
        self.plans = {}

        # GUI構築
        self._build_ui()
        self._load_plans()

    def _build_ui(self):
        """UIコンポーネントを構築"""
        # タイトル
        title_frame = tk.Frame(self.root)
        title_frame.pack(fill=tk.X, padx=10, pady=5)
        tk.Label(
            title_frame,
            text="Flux Stripe Manager",
            font=("Segoe UI", 16, "bold"),
            fg="#0078d7"
        ).pack()

        # モード切替（ラジオボタン）
        mode_frame = tk.Frame(self.root)
        mode_frame.pack(fill=tk.X, padx=10, pady=5)
        tk.Label(mode_frame, text="モード:", font=("Segoe UI", 10)).pack(side=tk.LEFT)
        tk.Radiobutton(
            mode_frame,
            text="TEST",
            variable=self.mode_var,
            value="test",
            command=self._on_mode_change,
            font=("Segoe UI", 10)
        ).pack(side=tk.LEFT, padx=10)
        tk.Radiobutton(
            mode_frame,
            text="PROD",
            variable=self.mode_var,
            value="prod",
            command=self._on_mode_change,
            font=("Segoe UI", 10)
        ).pack(side=tk.LEFT, padx=10)

        # プラン選択
        plan_frame = tk.LabelFrame(self.root, text="利用可能なプラン", font=("Segoe UI", 10))
        plan_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Listbox with scrollbar
        listbox_frame = tk.Frame(plan_frame)
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        scrollbar = tk.Scrollbar(listbox_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.plan_listbox = tk.Listbox(
            listbox_frame,
            yscrollcommand=scrollbar.set,
            font=("Consolas", 9),
            selectmode=tk.SINGLE
        )
        self.plan_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.plan_listbox.yview)

        # ボタン行
        button_frame = tk.Frame(self.root)
        button_frame.pack(fill=tk.X, padx=10, pady=5)

        self.sync_button = tk.Button(
            button_frame,
            text="🔄 プラン同期",
            command=self._sync_plans,
            font=("Segoe UI", 10),
            bg="#4CAF50",
            fg="white",
            relief=tk.RAISED,
            padx=10,
            pady=5
        )
        self.sync_button.pack(side=tk.LEFT, padx=5)

        self.checkout_button = tk.Button(
            button_frame,
            text="💳 Checkout開始",
            command=self._start_checkout,
            font=("Segoe UI", 10),
            bg="#2196F3",
            fg="white",
            relief=tk.RAISED,
            padx=10,
            pady=5
        )
        self.checkout_button.pack(side=tk.LEFT, padx=5)

        self.clear_button = tk.Button(
            button_frame,
            text="🧹 ログクリア",
            command=self._clear_log,
            font=("Segoe UI", 10),
            bg="#FF9800",
            fg="white",
            relief=tk.RAISED,
            padx=10,
            pady=5
        )
        self.clear_button.pack(side=tk.LEFT, padx=5)

        # ログ表示
        log_frame = tk.LabelFrame(self.root, text="ログ", font=("Segoe UI", 10))
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=8,
            font=("Consolas", 9),
            wrap=tk.WORD,
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="#ffffff"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # タグ設定（色分け用）
        self.log_text.tag_config("success", foreground="#4CAF50")
        self.log_text.tag_config("warning", foreground="#FFC107")
        self.log_text.tag_config("error", foreground="#F44336")
        self.log_text.tag_config("info", foreground="#2196F3")

    def _log(self, message: str, level: str = "info"):
        """ログを追加（色分け表示）"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_line = f"[{timestamp}] {message}\n"
        
        self.log_text.insert(tk.END, log_line, level)
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def _clear_log(self):
        """ログをクリア"""
        self.log_text.delete(1.0, tk.END)
        self._log("ログをクリアしました", "info")

    def _load_env(self, mode: str) -> dict:
        """環境変数を読み込み"""
        env_file = os.path.join("config", f".env.{mode}")
        
        if not os.path.exists(env_file):
            raise FileNotFoundError(f"{env_file} が見つかりません。")

        env = dotenv_values(env_file)

        if "STRIPE_SECRET_KEY" not in env or not env["STRIPE_SECRET_KEY"]:
            raise ValueError(f"{env_file} に STRIPE_SECRET_KEY が設定されていません。")

        stripe.api_key = env["STRIPE_SECRET_KEY"]
        return env

    def _get_plans(self, env: dict) -> dict:
        """プラン一覧を取得"""
        plans = {}
        for key, value in env.items():
            if key.startswith("PRICE_ID_") and value:
                plan_name = key.replace("PRICE_ID_", "").replace("_", " ").title()
                plans[plan_name] = value
        return plans

    def _load_plans(self):
        """プラン一覧を読み込んで表示"""
        try:
            mode = self.mode_var.get()
            self.current_env = self._load_env(mode)
            self.plans = self._get_plans(self.current_env)

            # Listboxを更新
            self.plan_listbox.delete(0, tk.END)
            for name, price_id in self.plans.items():
                self.plan_listbox.insert(tk.END, f"{name} → {price_id}")

            if self.plans:
                self.plan_listbox.selection_set(0)
                self._log(f"✅ {mode.upper()} モード: {len(self.plans)}件のプランを読み込みました", "success")
            else:
                self._log(f"⚠️ {mode.upper()} モード: プランが見つかりません", "warning")

        except FileNotFoundError as e:
            self._log(f"❌ {str(e)}", "error")
            messagebox.showerror("エラー", str(e))
        except ValueError as e:
            self._log(f"❌ {str(e)}", "error")
            messagebox.showerror("エラー", str(e))
        except Exception as e:
            self._log(f"❌ 予期しないエラー: {e}", "error")
            messagebox.showerror("エラー", f"予期しないエラーが発生しました: {e}")

    def _on_mode_change(self):
        """モード変更時の処理"""
        mode = self.mode_var.get()
        self._log(f"モードを {mode.upper()} に変更しました", "info")
        self._load_plans()

    def _sync_plans(self):
        """プラン同期を実行（別スレッド）"""
        mode = self.mode_var.get()
        
        # ボタンを無効化
        self.sync_button.config(state=tk.DISABLED)
        self.checkout_button.config(state=tk.DISABLED)
        
        self._log(f"🔄 {mode.upper()} モードでプラン同期を開始...", "info")

        def run_sync():
            try:
                # stripe_auto_loader.py を実行
                script_path = os.path.join(os.path.dirname(__file__), "stripe_auto_loader.py")
                if not os.path.exists(script_path):
                    raise FileNotFoundError(f"{script_path} が見つかりません。")

                result = subprocess.run(
                    [sys.executable, script_path, "--mode", mode],
                    cwd=os.path.dirname(__file__),
                    capture_output=True,
                    text=True,
                    timeout=60
                )

                # 出力をログに表示
                if result.stdout:
                    for line in result.stdout.splitlines():
                        if "✅" in line or "success" in line.lower():
                            self._log(line, "success")
                        elif "⚠️" in line or "warning" in line.lower():
                            self._log(line, "warning")
                        elif "❌" in line or "error" in line.lower():
                            self._log(line, "error")
                        else:
                            self._log(line, "info")

                if result.stderr:
                    self._log(f"エラー出力: {result.stderr}", "error")

                if result.returncode == 0:
                    self._log(f"✅ プラン同期が完了しました ({mode.upper()})", "success")
                    # プラン一覧を再読み込み
                    self.root.after(0, self._load_plans)
                else:
                    self._log(f"❌ プラン同期が失敗しました (終了コード: {result.returncode})", "error")

            except subprocess.TimeoutExpired:
                self._log("❌ プラン同期がタイムアウトしました", "error")
            except FileNotFoundError as e:
                self._log(f"❌ {str(e)}", "error")
                messagebox.showerror("エラー", str(e))
            except Exception as e:
                self._log(f"❌ 予期しないエラー: {e}", "error")
                messagebox.showerror("エラー", f"予期しないエラーが発生しました: {e}")
            finally:
                # ボタンを再有効化
                self.root.after(0, lambda: self.sync_button.config(state=tk.NORMAL))
                self.root.after(0, lambda: self.checkout_button.config(state=tk.NORMAL))

        # 別スレッドで実行
        thread = threading.Thread(target=run_sync, daemon=True)
        thread.start()

    def _start_checkout(self):
        """Checkoutセッションを作成"""
        mode = self.mode_var.get()
        selection = self.plan_listbox.curselection()

        if not selection:
            messagebox.showwarning("警告", "プランを選択してください。")
            return

        if not self.plans:
            messagebox.showerror("エラー", "プランが読み込まれていません。")
            return

        # 選択されたプランを取得
        plan_list = list(self.plans.items())
        selected_index = selection[0]
        if selected_index >= len(plan_list):
            messagebox.showerror("エラー", "無効な選択です。")
            return

        plan_name, price_id = plan_list[selected_index]

        # ボタンを無効化
        self.checkout_button.config(state=tk.DISABLED)
        self.sync_button.config(state=tk.DISABLED)

        self._log(f"💳 Checkoutセッションを作成中... ({plan_name})", "info")

        def run_checkout():
            try:
                # 環境変数を再読み込み
                env = self._load_env(mode)
                stripe.api_key = env["STRIPE_SECRET_KEY"]

                # Checkoutセッションを作成
                session = stripe.checkout.Session.create(
                    payment_method_types=["card"],
                    line_items=[{"price": price_id, "quantity": 1}],
                    mode="subscription",
                    success_url="https://example.com/success",
                    cancel_url="https://example.com/cancel",
                )

                checkout_url = session.url

                self._log(f"✅ Checkoutセッションが作成されました", "success")
                self._log(f"🔗 URL: {checkout_url}", "info")

                # ブラウザで自動オープン
                self.root.after(0, lambda: webbrowser.open(checkout_url))
                self.root.after(0, lambda: messagebox.showinfo(
                    "成功",
                    f"Checkoutセッションが作成されました。\n\nプラン: {plan_name}\n\nブラウザで開いています。"
                ))

            except stripe.error.StripeError as e:
                self._log(f"❌ Stripe APIエラー: {e}", "error")
                self.root.after(0, lambda: messagebox.showerror("Stripeエラー", str(e)))
            except Exception as e:
                self._log(f"❌ 予期しないエラー: {e}", "error")
                self.root.after(0, lambda: messagebox.showerror("エラー", f"予期しないエラーが発生しました: {e}"))
            finally:
                # ボタンを再有効化
                self.root.after(0, lambda: self.checkout_button.config(state=tk.NORMAL))
                self.root.after(0, lambda: self.sync_button.config(state=tk.NORMAL))

        # 別スレッドで実行
        thread = threading.Thread(target=run_checkout, daemon=True)
        thread.start()


def main():
    """メインエントリーポイント"""
    root = tk.Tk()
    app = StripeManagerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()

















