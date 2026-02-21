from __future__ import annotations

from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .github_core import GitHubCore, GitHubConfig


app = FastAPI(title="GitHubMini", version="1.1.0")
_core = GitHubCore(GitHubConfig())


class TokenBody(BaseModel):
    token: str = Field(..., description="GitHub Personal Access Token")


class CreateRepoBody(BaseModel):
    name: str
    description: str = ""
    private: bool = False
    auto_init: bool = False


class PushLocalBody(BaseModel):
    project_path: str
    repo_url: str
    default_branch: str = "main"
    commit_message: str = "Initial commit"


class SetupActionsBody(BaseModel):
    project_path: str
    workflow_filename: str = "ci.yml"
    python_version: str = "3.11"


class BranchRequest(BaseModel):
    repo_full: str
    branch: str
    base_branch: str = "main"


class IssueRequest(BaseModel):
    repo_full: str
    title: str
    body: Optional[str] = ""
    labels: Optional[List[str]] = None
    assignees: Optional[List[str]] = None


class ReleaseRequest(BaseModel):
    repo_full: str
    tag: str
    name: str
    body: Optional[str] = ""
    draft: bool = False
    prerelease: bool = False


class PullRequestBody(BaseModel):
    repo_full: str
    title: str
    body: Optional[str] = ""
    head: str
    base: str = "main"
    draft: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "mini": "github_mini"}


# -----------------------
# Token
# -----------------------
@app.post("/github/set_token")
def set_token(body: TokenBody):
    try:
        _core.save_token(body.token)
        return {"ok": True, "message": "GitHub token saved."}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/github/check_token")
def check_token():
    return {"has_token": _core.has_token()}


# -----------------------
# Repo 作成
# -----------------------
@app.post("/github/create_repo")
def create_repo(body: CreateRepoBody):
    try:
        repo = _core.create_repo(
            name=body.name,
            description=body.description,
            private=body.private,
            auto_init=body.auto_init,
        )
        return {
            "ok": True,
            "repo_full_name": repo.get("full_name"),
            "html_url": repo.get("html_url"),
            "ssh_url": repo.get("ssh_url"),
            "clone_url": repo.get("clone_url"),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# -----------------------
# ローカル → push
# -----------------------
@app.post("/github/push_local")
def push_local(body: PushLocalBody):
    try:
        result = _core.init_and_push(
            project_path=body.project_path,
            repo_url=body.repo_url,
            default_branch=body.default_branch,
            commit_message=body.commit_message,
        )
        return {"ok": True, **result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# -----------------------
# Actions workflow 生成
# -----------------------
@app.post("/github/setup_actions")
def setup_actions(body: SetupActionsBody):
    try:
        path = _core.create_ci_workflow(
            project_path=body.project_path,
            workflow_filename=body.workflow_filename,
            python_version=body.python_version,
        )
        return {"ok": True, "workflow_path": str(path)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# -----------------------
# Branch / Issue / Release
# -----------------------
@app.post("/github/create_branch")
def github_create_branch(req: BranchRequest) -> Dict[str, Any]:
    try:
        result = _core.create_branch(
            repo_full=req.repo_full,
            branch=req.branch,
            base_branch=req.base_branch,
        )
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/github/create_issue")
def github_create_issue(req: IssueRequest) -> Dict[str, Any]:
    try:
        result = _core.create_issue(
            repo_full=req.repo_full,
            title=req.title,
            body=req.body or "",
            labels=req.labels or [],
            assignees=req.assignees or [],
        )
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/github/create_release")
def github_create_release(req: ReleaseRequest) -> Dict[str, Any]:
    try:
        result = _core.create_release(
            repo_full=req.repo_full,
            tag=req.tag,
            name=req.name,
            body=req.body or "",
            draft=req.draft,
            prerelease=req.prerelease,
        )
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/github/create_pull_request")
def github_create_pull_request(req: PullRequestBody) -> Dict[str, Any]:
    try:
        result = _core.create_pull_request(
            repo_full=req.repo_full,
            title=req.title,
            body=req.body or "",
            head=req.head,
            base=req.base,
            draft=req.draft,
        )
        return {"status": "ok", "result": result}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# 直接 uvicorn で起動する用
def run(host: str = "127.0.0.1", port: int = 8412):
    import uvicorn

    uvicorn.run("no_stall.minis.github_mini.service:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    run()


