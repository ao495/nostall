from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, List

import requests


@dataclass
class GitHubConfig:
    api_base: str = "https://api.github.com"
    token_path: Path = Path.home() / ".nostall" / "github_token.json"


class GitHubCore:
    def __init__(self, config: Optional[GitHubConfig] = None) -> None:
        self.config = config or GitHubConfig()
        self.config.token_path.parent.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()

    # -----------------------
    # Token 管理
    # -----------------------
    def save_token(self, token: str) -> None:
        data = {"token": token.strip()}
        self.config.token_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def load_token(self) -> str:
        if not self.config.token_path.exists():
            raise RuntimeError(f"GitHub token not found: {self.config.token_path}")
        data = json.loads(self.config.token_path.read_text(encoding="utf-8") or "{}")
        token = data.get("token")
        if not token:
            raise RuntimeError("GitHub token is empty.")
        return token

    def has_token(self) -> bool:
        try:
            _ = self.load_token()
            return True
        except Exception:
            return False

    # -----------------------
    # GitHub API
    # -----------------------
    def _headers(self) -> Dict[str, str]:
        token = self.load_token()
        return {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github+json",
        }

    def create_repo(
        self,
        name: str,
        description: str = "",
        private: bool = False,
        auto_init: bool = False,
    ) -> Dict[str, Any]:
        url = f"{self.config.api_base}/user/repos"
        payload = {
            "name": name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
        }
        resp = self.session.post(url, headers=self._headers(), json=payload, timeout=30)
        if resp.status_code >= 300:
            raise RuntimeError(
                f"GitHub create repo failed ({resp.status_code}): {resp.text}"
            )
        return resp.json()

    # -----------------------
    # git コマンドラッパ
    # -----------------------
    def _run_git(
        self,
        args: list[str],
        cwd: Path,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", *args],
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if check and result.returncode != 0:
            raise RuntimeError(
                f"git {' '.join(args)} failed ({result.returncode}):\n"
                f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
            )
        return result

    def init_and_push(
        self,
        project_path: str | Path,
        repo_url: str,
        default_branch: str = "main",
        commit_message: str = "Initial commit",
    ) -> Dict[str, Any]:
        project_dir = Path(project_path).resolve()
        if not project_dir.exists():
            raise RuntimeError(f"project_path not found: {project_dir}")

        # 1) git init（既にあっても OK）
        self._run_git(["init"], cwd=project_dir, check=False)

        # 2) デフォルトブランチ名を main に
        self._run_git(["branch", "-M", default_branch], cwd=project_dir, check=False)

        # 3) origin をセットし直し
        self._run_git(["remote", "remove", "origin"], cwd=project_dir, check=False)
        self._run_git(["remote", "add", "origin", repo_url], cwd=project_dir, check=False)

        # 4) add
        self._run_git(["add", "."], cwd=project_dir, check=True)

        # 5) commit（何も変化ない時は無視）
        commit_result = self._run_git(
            ["commit", "-m", commit_message], cwd=project_dir, check=False
        )
        if commit_result.returncode != 0:
            # すでに commit 済 or 差分なし → そのまま進む
            pass

        # 6) push
        self._run_git(
            ["push", "-u", "origin", default_branch],
            cwd=project_dir,
            check=True,
        )

        return {
            "project_dir": str(project_dir),
            "repo_url": repo_url,
            "branch": default_branch,
        }

    # -----------------------
    # GitHub Actions workflow 生成
    # -----------------------
    def create_ci_workflow(
        self,
        project_path: str | Path,
        workflow_filename: str = "ci.yml",
        python_version: str = "3.11",
    ) -> Path:
        project_dir = Path(project_path).resolve()
        wf_dir = project_dir / ".github" / "workflows"
        wf_dir.mkdir(parents=True, exist_ok=True)

        wf_path = wf_dir / workflow_filename

        yaml_text = f"""name: CI

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '{python_version}'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install build
          if [ -f requirements.txt ]; then pip install -r requirements.txt; fi

      - name: Build package
        run: |
          python -m build
"""

        wf_path.write_text(yaml_text, encoding="utf-8")
        return wf_path

    # -----------------------
    # 追加 GitHubOps: Branch / Issue / Release
    # -----------------------
    def create_branch(
        self,
        repo_full: str,
        branch: str,
        base_branch: str = "main",
    ) -> Dict[str, Any]:
        """
        repo_full: \"owner/repo\"
        branch:    作成したいブランチ名 (例: \"feature/x\")
        base_branch: 元にするブランチ (例: \"main\")
        """
        if "/" not in repo_full:
            raise ValueError("repo_full must be in 'owner/repo' format")
        owner, repo = repo_full.split("/", 1)
        headers = self._headers()

        # 1) base_branch の SHA を取得
        # GitHub API: GET /repos/{owner}/{repo}/git/refs/heads/{branch}
        ref_url = f"{self.config.api_base}/repos/{owner}/{repo}/git/refs/heads/{base_branch}"
        r = self.session.get(ref_url, headers=headers, timeout=30)
        r.raise_for_status()
        base_sha = r.json()["object"]["sha"]

        # 2) 新しい ref を作成
        create_ref_url = f"{self.config.api_base}/repos/{owner}/{repo}/git/refs"
        payload = {"ref": f"refs/heads/{branch}", "sha": base_sha}
        r2 = self.session.post(create_ref_url, headers=headers, json=payload, timeout=30)
        r2.raise_for_status()
        return r2.json()

    def create_issue(
        self,
        repo_full: str,
        title: str,
        body: str = "",
        labels: Optional[List[str]] = None,
        assignees: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        repo_full: \"owner/repo\"
        title: Issue タイトル
        body: 本文
        labels: ラベル名のリスト
        assignees: 担当者の GitHub ユーザー名リスト
        """
        if "/" not in repo_full:
            raise ValueError("repo_full must be in 'owner/repo' format")
        owner, repo = repo_full.split("/", 1)
        headers = self._headers()

        issue_url = f"{self.config.api_base}/repos/{owner}/{repo}/issues"
        payload: Dict[str, Any] = {"title": title}
        if body:
            payload["body"] = body
        if labels:
            payload["labels"] = labels
        if assignees:
            payload["assignees"] = assignees

        r = self.session.post(issue_url, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()

    def create_release(
        self,
        repo_full: str,
        tag: str,
        name: str,
        body: str = "",
        draft: bool = False,
        prerelease: bool = False,
    ) -> Dict[str, Any]:
        """
        repo_full: \"owner/repo\"
        tag:   \"v0.1.0\" など
        name:  Release 表示名
        body:  Release ノート
        draft / prerelease: GitHub の draft / pre-release フラグ
        """
        if "/" not in repo_full:
            raise ValueError("repo_full must be in 'owner/repo' format")
        owner, repo = repo_full.split("/", 1)
        headers = self._headers()

        release_url = f"{self.config.api_base}/repos/{owner}/{repo}/releases"
        payload: Dict[str, Any] = {
            "tag_name": tag,
            "name": name,
            "draft": draft,
            "prerelease": prerelease,
        }
        if body:
            payload["body"] = body

        r = self.session.post(release_url, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()

    def create_pull_request(
        self,
        repo_full: str,
        title: str,
        body: str,
        head: str,
        base: str = "main",
        draft: bool = False,
    ) -> Dict[str, Any]:
        """
        Pull Request を作成する。

        repo_full: "owner/repo"
        title: PR タイトル
        body:  PR 本文
        head:  "branch-name" または "user:branch-name"
        base:  マージ先ブランチ (例: "main")
        draft: Draft PR として作成するかどうか
        """
        if "/" not in repo_full:
            raise ValueError("repo_full must be in 'owner/repo' format")
        owner, repo = repo_full.split("/", 1)
        headers = self._headers()

        pr_url = f"{self.config.api_base}/repos/{owner}/{repo}/pulls"
        payload: Dict[str, Any] = {
            "title": title,
            "head": head,
            "base": base,
            "body": body,
            "draft": draft,
        }

        r = self.session.post(pr_url, headers=headers, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()


