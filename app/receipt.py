"""Receipt verification: transfer-proof screenshot -> structured fields -> order match.

Design (docs/DESIGN.md point 3): the agent reads the amount / bank / sender
from the screenshot and matches it against the order total from the store
tools. It never settles a payment: a match returns a confirmation-ready
result, a mismatch raises an escalation flag for the human seller.

Vision call uses the same Messages API surface as the chat agent, with an
image content block (Anthropic-compatible format). If the model cannot read
the image, the endpoint returns a 502 with the provider error, never a
guessed amount.
"""
import base64
import json
import re

from . import store

ALLOWED_MEDIA = {"image/png", "image/jpeg", "image/webp"}

EXTRACT_PROMPT = (
    "Ini foto bukti transfer bank Indonesia. Baca dan kembalikan HANYA JSON "
    "tanpa teks lain: {\"nominal\": <angka rupiah tanpa titik/koma, atau null>, "
    "\"bank\": <nama bank atau null>, \"pengirim\": <nama pengirim atau null>, "
    "\"tanggal\": <tanggal atau null>}. Kalau suatu field tidak terbaca, isi null. "
    "Jangan menebak nominal."
)


def _normalize_nominal(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^0-9]", "", str(value))
    return int(digits) if digits else None


def extract_receipt(client, image_bytes, media_type):
    """Call the vision model; returns dict nominal/bank/pengirim/tanggal.

    Parsing is field-wise, not whole-JSON-only: Wonder sometimes returns the
    JSON with trailing prose or cuts off after the first fields, so each
    field is extracted independently and a missing field becomes null
    instead of failing the whole read.
    """
    b64 = base64.b64encode(image_bytes).decode()
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": EXTRACT_PROMPT},
            {"type": "image", "source": {
                "type": "base64", "media_type": media_type, "data": b64,
            }},
        ],
    }]
    resp = client.messages(messages, max_tokens=1024)
    text = "".join(
        str(b.get("text", "")) for b in resp.get("content", [])
        if isinstance(b, dict) and "text" in b
    )
    data = {}
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
        except Exception:
            data = {}
    if not data:
        nominal = re.search(r'"nominal"\s*:\s*"?([0-9][0-9.,]*)"?', text)
        bank = re.search(r'"bank"\s*:\s*"([^"]*)"', text)
        pengirim = re.search(r'"pengirim"\s*:\s*"([^"]*)"', text)
        tanggal = re.search(r'"tanggal"\s*:\s*"([^"]*)"', text)
        data = {
            "nominal": nominal.group(1) if nominal else None,
            "bank": bank.group(1) if bank else None,
            "pengirim": pengirim.group(1) if pengirim else None,
            "tanggal": tanggal.group(1) if tanggal else None,
        }
    if data.get("nominal") is None and not text.strip():
        raise ValueError("Model tidak mengembalikan teks sama sekali")
    return {
        "nominal": _normalize_nominal(data.get("nominal")),
        "bank": data.get("bank"),
        "pengirim": data.get("pengirim"),
        "tanggal": data.get("tanggal"),
    }


def verify_receipt(order_id, extracted):
    """Compare extracted nominal against the store order total.

    Returns (result_dict, order_or_None). result_dict always carries
    expected_total so the UI can show both numbers side by side.
    """
    order = store.order_total(order_id)
    if order is None:
        return None, None
    expected = order["total"]
    nominal = extracted.get("nominal")
    match = nominal is not None and nominal == expected
    if nominal is None:
        message = (
            "Nominal di struk tidak terbaca — lempar ke seller untuk cek manual."
        )
    elif match:
        message = (
            "Cocok, Kak. Nominal struk Rp %d sama dengan total %s. "
            "Siap dikonfirmasi seller." % (nominal, order["id"])
        )
    else:
        message = (
            "Tidak cocok, Kak: struk Rp %d, total %s Rp %d. "
            "Kasus ini dilempar ke seller." % (nominal, order["id"], expected)
        )
    return {
        "order_id": order["id"],
        "customer": order["customer"],
        "expected_total": expected,
        "extracted": extracted,
        "match": match,
        "message": message,
    }, order
