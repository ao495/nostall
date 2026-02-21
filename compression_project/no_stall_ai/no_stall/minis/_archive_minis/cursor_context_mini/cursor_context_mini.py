from fastapi import FastAPI
from pydantic import BaseModel


class CursorContextRequest(BaseModel):
    goal: str
    context: str
    action: str


class CursorContextResponse(BaseModel):
    goal: str
    context: str
    action: str
    cursor_prompt: str


app = FastAPI(title="CursorContextMini", version="0.1.0")


def build_cursor_prompt(goal: str, context: str, action: str) -> str:
    return "\n\n".join(
        [
            "# 目的",
            goal,
            "# 現状",
            context,
            "# 次の作業",
            action,
        ]
    )


@app.post("/generate", response_model=CursorContextResponse)
async def generate(request: CursorContextRequest) -> CursorContextResponse:
    cursor_prompt = build_cursor_prompt(request.goal, request.context, request.action)
    return CursorContextResponse(
        goal=request.goal,
        context=request.context,
        action=request.action,
        cursor_prompt=cursor_prompt,
    )





