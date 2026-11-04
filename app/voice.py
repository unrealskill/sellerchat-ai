"""Voice-note transcription via Muse Voice Transcribe (realtime WebSocket).

Why WebSocket, not the REST one-shot endpoint: the REST endpoint
POST https://api.meta.ai/v1/asr/transcribe rejects this account's key
with 401 invalid_api_key under both x-api-key and Bearer auth, but the
realtime endpoint wss://api.meta.ai/v1/asr/realtime accepts the SAME key
when it rides inside the JSON handshake (verified 2026-11-02: session
ack + a real transcript). The HTTP Authorization header is ignored on
the realtime endpoint, so the credential MUST be in-band.

Protocol (Meta cookbook + corroborating client recipes):
  handshake (first frame, within 10 s): authorization.accessToken
    ("Bearer <key>", prefix included), audioEncoding PCM_16KHZ,
    model muse-voice-transcribe-1.0, mode PUSH_TO_TALK,
    partialMode CUMULATIVE.
  ack: {"sessionId": "..."} (the only server frame with no "type").
  audio: raw signed 16-bit LE mono PCM binary frames, paced at realtime
    (never >5 s ahead, never slower than realtime, or 1008 closes).
  end: {"type":"endStream"} -> server flushes and closes 1000.
  transcript events are cumulative partials; the final:true one is the
  completion signal for PUSH_TO_TALK.

Audio uploads (mp3/wav/...) are converted to mono 16-bit 16 kHz PCM
with ffmpeg when available; a WAV already in exactly that shape passes
through via the stdlib wave module. Nothing is ever faked: any failure
raises, and the API layer surfaces it honestly.

Environment note: the realtime endpoint needs a host whose egress
supports WebSocket upgrades. It works from the Oracle VPS (direct
egress) but NOT from the Muse agent VM, whose sandbox forward proxy
answers the WS handshake with `Connection: close` (and direct egress
fails TLS there). Run the demo server on the VPS (or any normal host),
not on the agent VM.
"""
import asyncio
import io
import json
import subprocess
import threading
import wave

WS_URL = "wss://api.meta.ai/v1/asr/realtime"
MODEL = "muse-voice-transcribe-1.0"
CHUNK = 3200  # 100 ms of audio at 16 kHz mono s16


def _to_pcm16k(audio_bytes, filename):
    """Convert any uploaded audio to mono 16-bit 16 kHz PCM bytes."""
    if filename and filename.lower().endswith(".wav"):
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as w:
                if (w.getsampwidth() == 2 and w.getnchannels() == 1
                        and w.getframerate() == 16000):
                    return w.readframes(w.getnframes())
        except Exception:
            pass  # fall through to ffmpeg
    try:
        proc = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", "pipe:0",
             "-ac", "1", "-ar", "16000", "-sample_fmt", "s16",
             "-f", "s16le", "pipe:1"],
            input=audio_bytes, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=180)
    except FileNotFoundError:
        raise RuntimeError(
            "ffmpeg tidak tersedia dan audio bukan WAV 16 kHz mono")
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(
            "ffmpeg gagal mengonversi audio: %s" % proc.stderr.decode()[:200])
    return proc.stdout


async def _transcribe_async(api_key, pcm):
    from websockets.asyncio.client import connect
    from websockets.exceptions import ConnectionClosed

    finals = []
    last_partial = None

    def absorb(ev):
        nonlocal last_partial
        if not isinstance(ev, dict):
            return
        etype = ev.get("type")
        if etype == "error":
            raise RuntimeError("ASR error: %s" % json.dumps(ev)[:300])
        if etype == "transcript":
            text = ev.get("transcript", "")
            if text:
                last_partial = text
                if ev.get("final") is True:
                    finals.append(text)

    async def drain():
        while True:
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=0.01)
            except asyncio.TimeoutError:
                return
            if isinstance(msg, str):
                try:
                    absorb(json.loads(msg))
                except (ValueError, RuntimeError):
                    raise
                except Exception:
                    continue

    async with connect(WS_URL, max_size=4 * 1024 * 1024) as ws:
        await ws.send(json.dumps({
            "authorization": {"accessToken": "Bearer " + api_key},
            "audioEncoding": "PCM_16KHZ",
            "model": MODEL,
            "mode": "PUSH_TO_TALK",
            "partialMode": "CUMULATIVE",
            "emitAudioProgress": True,
        }))
        try:
            ack = await asyncio.wait_for(ws.recv(), timeout=15)
        except asyncio.TimeoutError:
            raise RuntimeError("ASR tidak menjawab handshake (timeout 15 dtk)")
        ack_doc = None
        if isinstance(ack, str):
            try:
                ack_doc = json.loads(ack)
            except ValueError:
                ack_doc = None
        if (not isinstance(ack_doc, dict) or "sessionId" not in ack_doc
                or "type" in ack_doc):
            raise RuntimeError(
                "ASR handshake ditolak: %s"
                % (ack[:300] if isinstance(ack, str) else "frame biner"))
        loop = asyncio.get_running_loop()
        t0 = loop.time()
        chunks = [pcm[i:i + CHUNK] for i in range(0, len(pcm), CHUNK)]
        for i, c in enumerate(chunks):
            delay = (t0 + i * 0.1) - loop.time()
            if delay > 0:
                await asyncio.sleep(delay)
            await ws.send(c)
            await drain()
        await ws.send(json.dumps({"type": "endStream"}))
        try:
            while True:
                msg = await asyncio.wait_for(ws.recv(), timeout=60)
                if isinstance(msg, str):
                    try:
                        absorb(json.loads(msg))
                    except ValueError:
                        continue
        except asyncio.TimeoutError:
            raise RuntimeError("ASR tidak menutup sesi setelah endStream")
        except ConnectionClosed:
            pass
    if finals:
        return finals[-1].strip()
    if last_partial:
        return last_partial.strip()
    raise RuntimeError("ASR tidak mengembalikan teks")


def transcribe(api_key, audio_bytes, filename):
    """Upload audio, return transcript text. Raises on any failure.

    Sync API (the FastAPI endpoints call it directly). The async
    WebSocket session runs in a worker thread with its own event loop,
    so this is safe from sync or async callers alike.
    """
    pcm = _to_pcm16k(audio_bytes, filename)
    if not pcm:
        raise RuntimeError("Audio kosong setelah konversi")
    result, error = [], []

    def run():
        try:
            result.append(asyncio.run(_transcribe_async(api_key, pcm)))
        except Exception as exc:  # noqa: BLE001 - re-raised below
            error.append(exc)

    th = threading.Thread(target=run, daemon=True)
    th.start()
    th.join(timeout=900)
    if th.is_alive():
        raise RuntimeError("Transkripsi timeout (15 menit)")
    if error:
        raise error[0]
    return result[0]
