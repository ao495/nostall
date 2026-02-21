"""
NoStall & Mini Services GUI Manager (CustomTkinter版)
モダンなデスクトップアプリケーション
"""

import customtkinter as ctk
import requests
import subprocess
import json
import threading
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk

# CustomTkinterの設定
ctk.set_appearance_mode("dark")  # "light" or "dark"
ctk.set_default_color_theme("blue")  # "blue", "green", "dark-blue"

HUB_URL = "http://127.0.0.1:8100"
MINI_MANAGER_PATH = Path(__file__).parent / "no_stall_ai" / "no_stall" / "mini_manager.py"
NOSTALL_LAB_PATH = Path(__file__).parent.parent.parent / "nostall-lab" / "controller.py"

class NoStallMiniGUI(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("🚀 NoStall & Mini Services Manager")
        self.geometry("1200x800")
        
        # レイアウト
        self.create_widgets()
        
        # 自動更新
        self.auto_refresh = True
        self.refresh_interval = 5000  # ミリ秒
        self.update_status()
        
    def create_widgets(self):
        # メインフレーム
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # タイトル
        title_label = ctk.CTkLabel(
            main_frame,
            text="NoStall & Mini Services Manager",
            font=ctk.CTkFont(size=24, weight="bold")
        )
        title_label.pack(pady=10)
        
        # Hub APIステータス
        hub_frame = ctk.CTkFrame(main_frame)
        hub_frame.pack(fill="x", padx=10, pady=5)
        
        ctk.CTkLabel(hub_frame, text="📊 Hub API ステータス", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=10, pady=5)
        
        self.hub_status_label = ctk.CTkLabel(hub_frame, text="確認中...", font=ctk.CTkFont(size=12))
        self.hub_status_label.pack(anchor="w", padx=20, pady=5)
        
        # Miniサービスステータス
        mini_frame = ctk.CTkFrame(main_frame)
        mini_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        ctk.CTkLabel(mini_frame, text="🔧 Mini サービス ステータス", font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=10, pady=5)
        
        # 統計情報
        stats_frame = ctk.CTkFrame(mini_frame)
        stats_frame.pack(fill="x", padx=10, pady=5)
        
        self.total_label = ctk.CTkLabel(stats_frame, text="総数: -", font=ctk.CTkFont(size=14))
        self.total_label.pack(side="left", padx=20)
        
        self.active_label = ctk.CTkLabel(stats_frame, text="アクティブ: -", font=ctk.CTkFont(size=14))
        self.active_label.pack(side="left", padx=20)
        
        self.idle_label = ctk.CTkLabel(stats_frame, text="アイドル: -", font=ctk.CTkFont(size=14))
        self.idle_label.pack(side="left", padx=20)
        
        self.stale_label = ctk.CTkLabel(stats_frame, text="異常: -", font=ctk.CTkFont(size=14))
        self.stale_label.pack(side="left", padx=20)
        
        # Miniサービス一覧（Treeview）
        list_frame = ctk.CTkFrame(mini_frame)
        list_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Treeview用のフレーム
        tree_frame = tk.Frame(list_frame)
        tree_frame.pack(fill="both", expand=True)
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(tree_frame)
        scrollbar.pack(side="right", fill="y")
        
        # Treeview
        self.mini_tree = ttk.Treeview(
            tree_frame,
            columns=("status", "last_heartbeat", "delay", "uptime"),
            show="tree headings",
            yscrollcommand=scrollbar.set
        )
        scrollbar.config(command=self.mini_tree.yview)
        
        self.mini_tree.heading("#0", text="Mini ID")
        self.mini_tree.heading("status", text="ステータス")
        self.mini_tree.heading("last_heartbeat", text="最終ハートビート")
        self.mini_tree.heading("delay", text="遅延(秒)")
        self.mini_tree.heading("uptime", text="稼働時間(時)")
        
        self.mini_tree.column("#0", width=200)
        self.mini_tree.column("status", width=100)
        self.mini_tree.column("last_heartbeat", width=150)
        self.mini_tree.column("delay", width=100)
        self.mini_tree.column("uptime", width=100)
        
        self.mini_tree.pack(fill="both", expand=True)
        
        # 操作ボタン
        button_frame = ctk.CTkFrame(main_frame)
        button_frame.pack(fill="x", padx=10, pady=10)
        
        ctk.CTkButton(
            button_frame,
            text="🔄 更新",
            command=self.update_status,
            width=100
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            button_frame,
            text="▶️ Mini起動",
            command=self.start_minis,
            width=120
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            button_frame,
            text="⏹️ Mini停止",
            command=self.stop_minis,
            width=120
        ).pack(side="left", padx=5)
        
        ctk.CTkButton(
            button_frame,
            text="🚀 NoStall起動",
            command=self.start_nostall,
            width=120
        ).pack(side="left", padx=5)
        
        # 自動更新チェックボックス
        self.auto_refresh_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckbox(
            button_frame,
            text="自動更新",
            variable=self.auto_refresh_var,
            command=self.toggle_auto_refresh
        ).pack(side="right", padx=10)
        
    def check_hub_status(self):
        """Hub APIのステータスを確認"""
        try:
            response = requests.get(f"{HUB_URL}/api/status", timeout=2)
            if response.status_code == 200:
                return True, response.json()
            return False, None
        except:
            return False, None
    
    def get_mini_status(self):
        """Miniサービスのステータスを取得"""
        try:
            response = requests.get(f"{HUB_URL}/api/minis/status", timeout=2)
            if response.status_code == 200:
                return response.json()
            return None
        except:
            return None
    
    def update_status(self):
        """ステータスを更新"""
        # Hub APIステータス
        hub_ok, hub_data = self.check_hub_status()
        if hub_ok:
            self.hub_status_label.configure(
                text=f"✅ Hub API は稼働中 (ポート 8100)",
                text_color="green"
            )
        else:
            self.hub_status_label.configure(
                text="❌ Hub API に接続できません (ポート 8100)",
                text_color="red"
            )
        
        # Miniサービスステータス
        mini_data = self.get_mini_status()
        if mini_data and mini_data.get("minis"):
            minis = mini_data["minis"]
            
            # 統計情報を更新
            active_count = sum(1 for m in minis.values() if m.get("status") == "active")
            idle_count = sum(1 for m in minis.values() if m.get("status") == "idle")
            stale_count = sum(1 for m in minis.values() if m.get("status") == "stale")
            
            self.total_label.configure(text=f"総数: {len(minis)}")
            self.active_label.configure(text=f"アクティブ: {active_count}")
            self.idle_label.configure(text=f"アイドル: {idle_count}")
            self.stale_label.configure(text=f"異常: {stale_count}")
            
            # Treeviewを更新
            self.mini_tree.delete(*self.mini_tree.get_children())
            
            for mini_id, mini_info in minis.items():
                status = mini_info.get("status", "unknown")
                status_color = {
                    "active": "green",
                    "idle": "yellow",
                    "stale": "red"
                }.get(status, "gray")
                
                self.mini_tree.insert(
                    "",
                    "end",
                    text=mini_id,
                    values=(
                        status,
                        mini_info.get("last_heartbeat", "-"),
                        f"{mini_info.get('delay_sec', 0):.2f}",
                        f"{mini_info.get('uptime_hours', 0):.2f}"
                    ),
                    tags=(status_color,)
                )
            
            # タグの色設定
            self.mini_tree.tag_configure("green", foreground="green")
            self.mini_tree.tag_configure("yellow", foreground="orange")
            self.mini_tree.tag_configure("red", foreground="red")
            self.mini_tree.tag_configure("gray", foreground="gray")
        
        # 自動更新をスケジュール
        if self.auto_refresh:
            self.after(self.refresh_interval, self.update_status)
    
    def toggle_auto_refresh(self):
        """自動更新のトグル"""
        self.auto_refresh = self.auto_refresh_var.get()
        if self.auto_refresh:
            self.update_status()
    
    def start_minis(self):
        """Miniサービスを起動"""
        def run():
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "no_stall_ai.no_stall.mini_manager", "start"],
                    cwd=Path(__file__).parent,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    self.show_message("成功", "Miniサービスを起動しました")
                else:
                    self.show_message("エラー", f"起動に失敗しました: {result.stderr}")
            except Exception as e:
                self.show_message("エラー", f"起動に失敗しました: {str(e)}")
        
        threading.Thread(target=run, daemon=True).start()
        self.update_status()
    
    def stop_minis(self):
        """Miniサービスを停止"""
        def run():
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "no_stall_ai.no_stall.mini_manager", "stop"],
                    cwd=Path(__file__).parent,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    self.show_message("成功", "Miniサービスを停止しました")
                else:
                    self.show_message("エラー", f"停止に失敗しました: {result.stderr}")
            except Exception as e:
                self.show_message("エラー", f"停止に失敗しました: {str(e)}")
        
        threading.Thread(target=run, daemon=True).start()
        self.update_status()
    
    def start_nostall(self):
        """NoStallを起動"""
        def run():
            try:
                subprocess.Popen(
                    [sys.executable, str(NOSTALL_LAB_PATH), "--auto-cycle", "--loops", "3"],
                    cwd=NOSTALL_LAB_PATH.parent,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                self.show_message("成功", "NoStallを起動しました")
            except Exception as e:
                self.show_message("エラー", f"起動に失敗しました: {str(e)}")
        
        threading.Thread(target=run, daemon=True).start()
    
    def show_message(self, title, message):
        """メッセージダイアログを表示"""
        dialog = ctk.CTkToplevel(self)
        dialog.title(title)
        dialog.geometry("400x200")
        
        ctk.CTkLabel(dialog, text=message, font=ctk.CTkFont(size=14)).pack(pady=20)
        ctk.CTkButton(dialog, text="OK", command=dialog.destroy).pack(pady=10)

if __name__ == "__main__":
    app = NoStallMiniGUI()
    app.mainloop()












