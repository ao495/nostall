"""
github_release_mini.py
GitHub Release Mini - GitHubリリース自動生成システム

GitHubリリースを自動生成・公開するMini
"""
from __future__ import annotations

import subprocess
import logging
import re
from pathlib import Path
from typing import Dict, Any, Optional, List
import requests
import os
from datetime import datetime

logger = logging.getLogger("github_release_mini")


class GitHubReleaseMini:
    """
    GitHubリリース自動生成Mini
    
    GitHubリリースを自動生成・公開
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        
        self.base_dir = Path(base_dir)
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.github_repository = os.getenv("GITHUB_REPOSITORY")
    
    def _check_git_repo(self, repo_path: Path) -> bool:
        """
        Gitリポジトリかどうかを確認
        
        Parameters
        ----------
        repo_path : Path
            リポジトリのパス
        
        Returns
        -------
        bool
            Gitリポジトリかどうか
        """
        git_dir = repo_path / ".git"
        return git_dir.exists() or git_dir.is_dir()
    
    def _get_latest_tag(self, repo_path: Path) -> Optional[str]:
        """
        最新のタグを取得
        
        Parameters
        ----------
        repo_path : Path
            リポジトリのパス
        
        Returns
        -------
        Optional[str]
            最新のタグ（存在しない場合はNone）
        """
        try:
            result = subprocess.run(
                ["git", "describe", "--tags", "--abbrev=0"],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            if result.returncode == 0:
                return result.stdout.strip()
            return None
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return None
    
    def _get_commits_since_tag(
        self,
        repo_path: Path,
        since_tag: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """
        指定タグ以降のコミットを取得
        
        Parameters
        ----------
        repo_path : Path
            リポジトリのパス
        since_tag : Optional[str]
            基準タグ（指定しない場合は全コミット）
        
        Returns
        -------
        List[Dict[str, str]]
            コミットリスト
        """
        try:
            if since_tag:
                cmd = ["git", "log", f"{since_tag}..HEAD", "--oneline", "--no-decorate"]
            else:
                cmd = ["git", "log", "-20", "--oneline", "--no-decorate"]
            
            result = subprocess.run(
                cmd,
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                return []
            
            commits = []
            for line in result.stdout.strip().split("\n"):
                if not line:
                    continue
                # コミットハッシュとメッセージを分離
                parts = line.split(" ", 1)
                if len(parts) == 2:
                    commits.append({
                        "hash": parts[0],
                        "message": parts[1]
                    })
            
            return commits
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []
    
    def _read_changelog_file(self, repo_path: Path) -> Optional[str]:
        """
        CHANGELOG.mdファイルを読み取る
        
        Parameters
        ----------
        repo_path : Path
            リポジトリのパス
        
        Returns
        -------
        Optional[str]
            CHANGELOG内容（存在しない場合はNone）
        """
        changelog_path = repo_path / "CHANGELOG.md"
        if changelog_path.exists():
            try:
                with open(changelog_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as e:
                logger.warning(f"[GitHubReleaseMini] Failed to read CHANGELOG.md: {e}")
        return None
    
    def create_tag(
        self,
        repo_path: Path,
        tag_name: str,
        message: Optional[str] = None,
        push: bool = True
    ) -> Dict[str, Any]:
        """
        Gitタグを作成
        
        Parameters
        ----------
        repo_path : Path
            リポジトリのパス
        tag_name : str
            タグ名（例: "v1.0.0"）
        message : Optional[str]
            タグメッセージ
        push : bool
            リモートにプッシュするか
        
        Returns
        -------
        Dict[str, Any]
            タグ作成結果
        """
        try:
            # Gitリポジトリか確認
            if not self._check_git_repo(repo_path):
                return {
                    "status": "error",
                    "message": "Not a git repository",
                    "error_type": "not_git_repo"
                }
            
            # タグが既に存在するか確認
            result = subprocess.run(
                ["git", "tag", "-l", tag_name],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if tag_name in result.stdout:
                return {
                    "status": "error",
                    "message": f"Tag '{tag_name}' already exists",
                    "error_type": "tag_exists"
                }
            
            # タグを作成
            tag_message = message or f"Release {tag_name}"
            result = subprocess.run(
                ["git", "tag", "-a", tag_name, "-m", tag_message],
                cwd=repo_path,
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode != 0:
                return {
                    "status": "error",
                    "message": f"Failed to create tag: {result.stderr}",
                    "error_type": "tag_creation_failed"
                }
            
            logger.info(f"[GitHubReleaseMini] Tag created: {tag_name}")
            
            # リモートにプッシュ
            if push:
                push_result = subprocess.run(
                    ["git", "push", "origin", tag_name],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                
                if push_result.returncode != 0:
                    return {
                        "status": "warning",
                        "message": f"Tag created but push failed: {push_result.stderr}",
                        "tag_name": tag_name,
                        "error_type": "tag_push_failed"
                    }
                
                logger.info(f"[GitHubReleaseMini] Tag pushed: {tag_name}")
            
            return {
                "status": "ok",
                "message": f"Tag '{tag_name}' created successfully",
                "tag_name": tag_name
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "message": "Tag creation timeout",
                "error_type": "timeout"
            }
        except Exception as e:
            logger.error(f"[GitHubReleaseMini] Tag creation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Tag creation error: {str(e)}",
                "error_type": "tag_error"
            }
    
    def generate_changelog(
        self,
        repo_path: Path,
        version: str,
        since_tag: Optional[str] = None,
        changelog_type: str = "auto"
    ) -> Dict[str, Any]:
        """
        CHANGELOGを生成
        
        Parameters
        ----------
        repo_path : Path
            リポジトリのパス
        version : str
            バージョン
        since_tag : Optional[str]
            基準タグ（指定しない場合は最新タグ）
        changelog_type : str
            CHANGELOG生成方法（"auto" | "file" | "manual"）
        
        Returns
        -------
        Dict[str, Any]
            CHANGELOG生成結果
        """
        try:
            # CHANGELOG.mdファイルから読み取り
            if changelog_type == "file":
                changelog_content = self._read_changelog_file(repo_path)
                if changelog_content:
                    # バージョンセクションを抽出
                    version_pattern = rf"##\s+\[?{re.escape(version)}\]?"
                    match = re.search(version_pattern, changelog_content, re.IGNORECASE)
                    if match:
                        # 次のバージョンセクションまで抽出
                        start = match.start()
                        next_match = re.search(r"##\s+\[?[\d.]+", changelog_content[start + 1:])
                        if next_match:
                            changelog = changelog_content[start:start + next_match.start() + 1]
                        else:
                            changelog = changelog_content[start:]
                        return {
                            "status": "ok",
                            "changelog": changelog.strip(),
                            "source": "file"
                        }
            
            # 自動生成（git logから）
            if since_tag is None:
                since_tag = self._get_latest_tag(repo_path)
            
            commits = self._get_commits_since_tag(repo_path, since_tag)
            
            if not commits:
                # コミットがない場合は基本テンプレート
                changelog = f"## [{version}]\n\n- Release {version}\n"
            else:
                # コミットリストからCHANGELOGを生成
                changelog_lines = [f"## [{version}] - {datetime.now().strftime('%Y-%m-%d')}\n"]
                
                # コミットを分類（feat, fix, docs等）
                categories = {
                    "feat": [],
                    "fix": [],
                    "docs": [],
                    "refactor": [],
                    "other": []
                }
                
                for commit in commits:
                    message = commit["message"].lower()
                    if message.startswith("feat"):
                        categories["feat"].append(commit["message"])
                    elif message.startswith("fix"):
                        categories["fix"].append(commit["message"])
                    elif message.startswith("docs"):
                        categories["docs"].append(commit["message"])
                    elif message.startswith("refactor"):
                        categories["refactor"].append(commit["message"])
                    else:
                        categories["other"].append(commit["message"])
                
                # カテゴリごとに出力
                if categories["feat"]:
                    changelog_lines.append("\n### Added")
                    for msg in categories["feat"][:10]:  # 最大10件
                        changelog_lines.append(f"- {msg}")
                
                if categories["fix"]:
                    changelog_lines.append("\n### Fixed")
                    for msg in categories["fix"][:10]:
                        changelog_lines.append(f"- {msg}")
                
                if categories["docs"]:
                    changelog_lines.append("\n### Documentation")
                    for msg in categories["docs"][:5]:
                        changelog_lines.append(f"- {msg}")
                
                if categories["other"]:
                    changelog_lines.append("\n### Other Changes")
                    for msg in categories["other"][:5]:
                        changelog_lines.append(f"- {msg}")
                
                changelog = "\n".join(changelog_lines)
            
            return {
                "status": "ok",
                "changelog": changelog,
                "source": "auto",
                "commits_count": len(commits)
            }
            
        except Exception as e:
            logger.error(f"[GitHubReleaseMini] Changelog generation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Changelog generation error: {str(e)}",
                "error_type": "changelog_error"
            }
    
    def publish_release(
        self,
        repository: str,
        tag_name: str,
        release_title: str,
        body: str,
        target_commitish: str = "main",
        prerelease: bool = False,
        draft: bool = False,
        assets: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        GitHub APIでリリースを作成
        
        Parameters
        ----------
        repository : str
            リポジトリ名（例: "nostall/nostall-cli"）
        tag_name : str
            タグ名（例: "v1.0.0"）
        release_title : str
            リリースタイトル
        body : str
            リリース本文（CHANGELOG）
        target_commitish : str
            対象コミット（デフォルト: "main"）
        prerelease : bool
            プレリリースか
        draft : bool
            下書きか
        assets : Optional[List[Dict[str, str]]]
            アセットリスト（将来拡張用）
        
        Returns
        -------
        Dict[str, Any]
            リリース作成結果
        """
        try:
            # GitHubトークンの確認
            if not self.github_token:
                github_token = os.getenv("GITHUB_TOKEN")
                if not github_token:
                    return {
                        "status": "error",
                        "message": "GITHUB_TOKEN environment variable not set",
                        "error_type": "authentication_error"
                    }
                self.github_token = github_token
            
            # API URL
            api_url = f"https://api.github.com/repos/{repository}/releases"
            
            # リクエストペイロード
            payload = {
                "tag_name": tag_name,
                "name": release_title,
                "body": body,
                "target_commitish": target_commitish,
                "draft": draft,
                "prerelease": prerelease
            }
            
            # ヘッダー
            headers = {
                "Authorization": f"token {self.github_token}",
                "Accept": "application/vnd.github.v3+json"
            }
            
            logger.info(f"[GitHubReleaseMini] Creating release: {tag_name} in {repository}")
            
            # リリース作成
            response = requests.post(
                api_url,
                json=payload,
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 201:
                release_data = response.json()
                logger.info(f"[GitHubReleaseMini] Release created: {release_data.get('html_url')}")
                
                return {
                    "status": "ok",
                    "message": "Release created successfully",
                    "release_id": release_data.get("id"),
                    "release_url": release_data.get("html_url"),
                    "tag_name": tag_name,
                    "version": tag_name.lstrip("v")
                }
            elif response.status_code == 422:
                # タグが既に存在する場合
                error_data = response.json()
                return {
                    "status": "error",
                    "message": f"Release already exists: {error_data.get('message', 'Unknown error')}",
                    "error_type": "release_exists",
                    "details": error_data
                }
            else:
                error_data = response.json() if response.content else {}
                return {
                    "status": "error",
                    "message": f"Failed to create release: {response.status_code}",
                    "error_type": "github_api_error",
                    "status_code": response.status_code,
                    "details": error_data
                }
            
        except requests.RequestException as e:
            logger.error(f"[GitHubReleaseMini] Release creation request error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Release creation request error: {str(e)}",
                "error_type": "request_error"
            }
        except Exception as e:
            logger.error(f"[GitHubReleaseMini] Release creation error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Release creation error: {str(e)}",
                "error_type": "release_error"
            }
    
    def create_release(
        self,
        repository: str,
        version: str,
        tag_name: Optional[str] = None,
        release_title: Optional[str] = None,
        changelog: str = "auto",
        changelog_content: Optional[str] = None,
        target_commitish: str = "main",
        prerelease: bool = False,
        draft: bool = False,
        assets: Optional[List[Dict[str, str]]] = None,
        auto_increment_version: bool = False,
        repo_path: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        GitHubリリースを作成（一括実行）
        
        Parameters
        ----------
        repository : str
            リポジトリ名（例: "nostall/nostall-cli"）
        version : str
            バージョン（例: "1.0.0"）
        tag_name : Optional[str]
            タグ名（指定しない場合は自動生成）
        release_title : Optional[str]
            リリースタイトル（指定しない場合は自動生成）
        changelog : str
            CHANGELOG生成方法（"auto" | "file" | "manual"）
        changelog_content : Optional[str]
            手動CHANGELOG内容（changelog="manual"の場合）
        target_commitish : str
            対象コミット（デフォルト: "main"）
        prerelease : bool
            プレリリースか
        draft : bool
            下書きか
        assets : Optional[List[Dict[str, str]]]
            アセットリスト
        auto_increment_version : bool
            バージョンを自動incrementするか（将来拡張用）
        repo_path : Optional[Path]
            リポジトリのパス（指定しない場合はbase_dir）
        
        Returns
        -------
        Dict[str, Any]
            リリース作成結果
        """
        repo_path = repo_path or self.base_dir
        
        # タグ名を決定
        if not tag_name:
            tag_name = f"v{version}" if not version.startswith("v") else version
        
        # リリースタイトルを決定
        if not release_title:
            release_title = f"Release {tag_name}"
        
        # CHANGELOGを生成
        if changelog == "manual" and changelog_content:
            changelog_body = changelog_content
        elif changelog == "file":
            changelog_result = self.generate_changelog(repo_path, version, changelog_type="file")
            if changelog_result.get("status") == "ok":
                changelog_body = changelog_result.get("changelog", "")
            else:
                # フォールバック: 自動生成
                changelog_result = self.generate_changelog(repo_path, version, changelog_type="auto")
                changelog_body = changelog_result.get("changelog", f"Release {tag_name}")
        else:
            # 自動生成
            changelog_result = self.generate_changelog(repo_path, version, changelog_type="auto")
            changelog_body = changelog_result.get("changelog", f"Release {tag_name}")
        
        # タグを作成
        tag_result = self.create_tag(repo_path, tag_name, push=True)
        if tag_result.get("status") not in ["ok", "warning"]:
            return {
                "status": "error",
                "message": "Failed to create tag",
                "tag_result": tag_result
            }
        
        # リリースを作成
        release_result = self.publish_release(
            repository=repository,
            tag_name=tag_name,
            release_title=release_title,
            body=changelog_body,
            target_commitish=target_commitish,
            prerelease=prerelease,
            draft=draft,
            assets=assets
        )
        
        return {
            **release_result,
            "tag": tag_result,
            "changelog": {
                "source": changelog_result.get("source", "auto"),
                "commits_count": changelog_result.get("commits_count", 0)
            }
        }



