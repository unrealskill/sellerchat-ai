"""Voice-note transcription via Muse Voice Transcribe.

Model id muse-voice-transcribe-1.0, HTTP batch endpoint
POST https://api.meta.ai/v1/asr/transcribe (multipart upload). The endpoint
shape is third-party-reported, not yet confirmed against Meta's own docs —
the test run is the decider: on any non-2xx or unparseable response this
raises, and the API layer surfaces it honestly instead of inventing text.
"""
import json
import urllib.error
import urllib.request
import uuid

ASR_URL = "https://api.meta.ai/v1/asr/transcribe"
MODEL = "muse-voice-transcribe-1.0"

MIME_BY_EXT = {
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "oga": "audio/ogg",
    "m4a": "audio/mp4",
    "webm": "audio/webm",
    "flac": "audio/flac",
}


def _mime_for(filename):
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    return MIME_BY_EXT.get(ext, "application/octet-stream")


def _multipart_body(request_json, file_field, filename, file_bytes, mime):
    """Multipart with a JSON 'request' part + an 'audio' file part.

    The ASR endpoint requires exactly these two parts (400 otherwise).
    """
    boundary = "----sellerchat-" + uuid.uuid4().hex
    parts = []
    parts.append(
        ("--" + boundary + "\r\n"
         'Content-Disposition: form-data; name="request"\r\n'
         "Content-Type: application/json\r\n\r\n"
         + request_json + "\r\n").encode()
    )
    parts.append(
        ("--" + boundary + "\r\n"
         'Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
         "Content-Type: %s\r\n\r\n" % (file_field, filename, mime)).encode()
    )
    parts.append(file_bytes)
    parts.append(("\r\n--" + boundary + "--\r\n").encode())
    return b"".join(parts), boundary


def _extract_text(doc):
    if isinstance(doc, dict):
        for key in ("text", "transcript", "transcription"):
            if isinstance(doc.get(key), str) and doc[key].strip():
                return doc[key].strip()
        segments = doc.get("segments")
        if isinstance(segments, list):
            texts = [s.get("text", "") for s in segments if isinstance(s, dict)]
            joined = " ".join(t for t in texts if t).strip()
            if joined:
                return joined
    return None


def transcribe(api_key, audio_bytes, filename):
    """Upload audio, return transcript text. Raises on any failure."""
    body, boundary = _multipart_body(
        json.dumps({"model": MODEL}), "audio", filename or "voice-note",
        audio_bytes, _mime_for(filename),
    )
    req = urllib.request.Request(
        ASR_URL, data=body, method="POST",
        headers={
            "Content-Type": "multipart/form-data; boundary=%s" % boundary,
            "x-api-key": api_key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw = resp.read().decode()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            "ASR HTTP %s: %s" % (exc.code, exc.read().decode()[:300])
        )
    try:
        doc = json.loads(raw)
    except Exception:
        raise RuntimeError("ASR respons bukan JSON: %s" % raw[:300])
    text = _extract_text(doc)
    if not text:
        raise RuntimeError("ASR tidak mengembalikan teks: %s" % raw[:300])
    return text
