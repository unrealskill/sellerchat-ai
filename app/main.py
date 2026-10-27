"""SellerChat AI — FastAPI app: buyer chat panel + seller console."""
import os
import uuid

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent
from .meta_client import MetaClient, MODEL_WONDER

app = FastAPI(title="SellerChat AI")

SESSIONS = {}
CLIENT = None


def get_client():
    global CLIENT
    if CLIENT is None:
        CLIENT = MetaClient(model=MODEL_WONDER)
    return CLIENT


class ChatIn(BaseModel):
    message: str
    session_id: str = "demo"


@app.get("/api/health")
def health():
    return {"status": "ok", "model": MODEL_WONDER}


@app.post("/api/chat")
def chat(payload: ChatIn):
    history = SESSIONS.setdefault(payload.session_id, [])
    try:
        reply, flags, tools_used = agent.run_agent(
            get_client(), history, payload.message
        )
    except Exception as exc:  # surface Meta API errors honestly
        return JSONResponse(
            status_code=502,
            content={"error": "Meta API error: %s" % str(exc)[:300]},
        )
    return {
        "reply": reply,
        "flags": flags,
        "tools_used": tools_used,
        "session_id": payload.session_id,
    }


@app.get("/api/console/flags")
def console_flags():
    return {"flags": agent.FLAGS}


@app.get("/api/console/history")
def console_history(session_id: str = "demo"):
    return {"history": SESSIONS.get(session_id, [])}


STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
