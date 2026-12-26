"""SupportMate as an HTTP service.

Run it from the lab root:

    uv run python -m app.main            # listens on http://127.0.0.1:8000

Endpoints:
- GET  /health  - app version, prompt version, and current run mode
- POST /chat    - {"question": ..., "conversation_id": ..., "run_index": ...}
"""

import os

from fastapi import FastAPI, HTTPException
from openai import APIConnectionError, APIStatusError
from pydantic import BaseModel

from app import config, supportmate
from evalkit import modes

app = FastAPI(title="SupportMate", version=config.APP_VERSION)


class ChatRequest(BaseModel):
    question: str
    conversation_id: str = "adhoc"
    run_index: int = 0


@app.get("/health")
def health():
    return {
        "status": "ok",
        "app_version": config.APP_VERSION,
        "prompt_version": config.PROMPT_VERSION,
        "mode": modes.mode(),
    }


@app.post("/chat")
def chat(req: ChatRequest):
    try:
        return supportmate.answer(req.question, req.conversation_id, req.run_index)
    except APIConnectionError:
        raise HTTPException(
            status_code=502,
            detail=f"cannot reach the model endpoint for mode {modes.mode()!r} - "
                   "in replay mode, is `uv run python -m evalkit.replay` running?",
        ) from None
    except APIStatusError as e:
        raise HTTPException(status_code=502, detail=str(e)) from None


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("SUPPORTMATE_PORT", "8000"))
    print(f"SupportMate {config.APP_VERSION} on http://127.0.0.1:{port} "
          f"(mode: {modes.mode()})", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
