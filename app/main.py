"""SellerChat AI — FastAPI app: buyer chat panel + seller console."""
import os

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, receipt, voice
from .meta_client import MetaClient, MODEL_WONDER

MAX_RECEIPT_BYTES = 5 * 1024 * 1024
MAX_AUDIO_BYTES = 10 * 1024 * 1024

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


@app.post("/api/console/flags/{flag_id}/approve")
def console_approve(flag_id: str):
    flag = agent.decide_flag(flag_id, "approved")
    if flag is None:
        return JSONResponse(status_code=404, content={"error": "Flag tidak ditemukan"})
    return {"flag": flag}


@app.post("/api/console/flags/{flag_id}/reject")
def console_reject(flag_id: str):
    flag = agent.decide_flag(flag_id, "rejected")
    if flag is None:
        return JSONResponse(status_code=404, content={"error": "Flag tidak ditemukan"})
    return {"flag": flag}


@app.post("/api/receipt")
async def receipt_check(order_id: str = Form(...), image: UploadFile = File(...)):
    data = await image.read()
    if len(data) > MAX_RECEIPT_BYTES:
        return JSONResponse(status_code=413, content={"error": "Gambar struk terlalu besar (maks 5 MB)"})
    if image.content_type not in receipt.ALLOWED_MEDIA:
        return JSONResponse(
            status_code=400,
            content={"error": "Format gambar harus PNG/JPEG/WebP, bukan %s" % image.content_type},
        )
    try:
        extracted = receipt.extract_receipt(get_client(), data, image.content_type)
        result, _order = receipt.verify_receipt(order_id, extracted)
    except Exception as exc:
        return JSONResponse(
            status_code=502,
            content={"error": "Verifikasi struk gagal: %s" % str(exc)[:300]},
        )
    if result is None:
        return JSONResponse(
            status_code=404, content={"error": "Nomor order %s tidak ditemukan" % order_id},
        )
    flag = None
    if not result["match"]:
        flag = agent.add_flag(
            "Struk %s tidak cocok: struk %s vs total Rp %d"
            % (order_id, extracted.get("nominal"), result["expected_total"]),
            "Bukti transfer untuk %s" % order_id,
        )
    result["flag"] = flag
    return result


@app.post("/api/voice")
async def voice_transcribe(audio: UploadFile = File(...)):
    data = await audio.read()
    if len(data) > MAX_AUDIO_BYTES:
        return JSONResponse(status_code=413, content={"error": "File audio terlalu besar (maks 10 MB)"})
    api_key = os.environ.get("META_API_KEY", "")
    if not api_key:
        return JSONResponse(status_code=502, content={"error": "META_API_KEY tidak diset di server"})
    try:
        text = voice.transcribe(api_key, data, audio.filename)
    except Exception as exc:
        return JSONResponse(
            status_code=502,
            content={"error": "Transkripsi gagal: %s" % str(exc)[:300]},
        )
    return {"transcript": text}


@app.post("/api/voice-chat")
async def voice_chat(audio: UploadFile = File(...), session_id: str = Form("demo")):
    data = await audio.read()
    if len(data) > MAX_AUDIO_BYTES:
        return JSONResponse(status_code=413, content={"error": "File audio terlalu besar (maks 10 MB)"})
    api_key = os.environ.get("META_API_KEY", "")
    if not api_key:
        return JSONResponse(status_code=502, content={"error": "META_API_KEY tidak diset di server"})
    try:
        text = voice.transcribe(api_key, data, audio.filename)
    except Exception as exc:
        return JSONResponse(
            status_code=502,
            content={"error": "Transkripsi gagal: %s" % str(exc)[:300]},
        )
    history = SESSIONS.setdefault(session_id, [])
    try:
        reply, flags, tools_used = agent.run_agent(get_client(), history, text)
    except Exception as exc:
        return JSONResponse(
            status_code=502,
            content={"error": "Meta API error: %s" % str(exc)[:300]},
        )
    return {
        "transcript": text,
        "reply": reply,
        "flags": flags,
        "tools_used": tools_used,
        "session_id": session_id,
    }


@app.get("/api/console/history")
def console_history(session_id: str = "demo"):
    return {"history": SESSIONS.get(session_id, [])}


STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
