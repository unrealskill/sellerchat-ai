"""SellerChat agent loop: Muse Wonder + store tools + human escalation.

Rules (from docs/DESIGN.md):
- Answer in Indonesian, seller style: polite, relaxed, short, "kak".
- Stock, price, and order status come from tools, never from memory.
- Refund / heavy complaint / low confidence -> call flag_for_human; the
  seller console shows the flag and the buyer gets a "seller will follow up"
  answer. Sensitive actions are never confirmed by the agent alone.
- Assistant blocks are echoed back verbatim in tool loops, including
  encrypted redacted_thinking blocks (they are opaque to us).
"""
import datetime
import uuid

from . import store
from .meta_client import MetaClient, MODEL_WONDER

SYSTEM_PROMPT = (
    "Kamu adalah admin live-chat toko online Indonesia. Gaya bicara: sopan, "
    "santai, singkat, panggil pembeli 'kak'. "
    "Aturan: (1) Stok, harga, dan status pesanan HANYA dari tools "
    "search_products / get_order_status — jangan pernah mengarang angka. "
    "(2) Kalau pembeli minta refund, komplain berat, atau kamu tidak yakin, "
    "panggil tool flag_for_human dengan alasan singkat, lalu jawab pembeli "
    "bahwa seller akan follow up. (3) Jangan pernah mengonfirmasi pembayaran "
    "atau refund sendiri. (4) Jawaban singkat, maksimal 3 kalimat kecuali "
    "pembeli minta detail."
)

TOOLS = [
    {
        "name": "search_products",
        "description": "Cari produk toko berdasarkan kata kunci nama. Mengembalikan harga, stok, dan deskripsi.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Kata kunci nama produk, mis. 'kaos'"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_order_status",
        "description": "Cek status pesanan berdasarkan nomor order, mis. ORD-1001.",
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Nomor order, mis. ORD-1001"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "flag_for_human",
        "description": "Lempar percakapan ke seller manusia (refund, komplain berat, atau tidak yakin).",
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Alasan singkat eskalasi"},
            },
            "required": ["reason"],
        },
    },
]

# In-memory escalation queue (demo scope; the seller console reads this).
# A flag is pending until the seller decides it in the console.
FLAGS = []


def add_flag(reason, last_buyer_message=""):
    flag = {
        "id": uuid.uuid4().hex[:12],
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        "reason": reason,
        "last_buyer_message": last_buyer_message,
        "status": "pending",
    }
    FLAGS.append(flag)
    return flag


def get_flag(flag_id):
    for flag in FLAGS:
        if flag["id"] == flag_id:
            return flag
    return None


def decide_flag(flag_id, status):
    """Seller decision on a flag: 'approved' or 'rejected'. None if unknown."""
    if status not in ("approved", "rejected"):
        raise ValueError("status harus approved atau rejected")
    flag = get_flag(flag_id)
    if flag is None:
        return None
    flag["status"] = status
    return flag


def execute_tool(name, tool_input, context):
    if name == "search_products":
        found = store.search_products(tool_input.get("query", ""))
        if not found:
            return "Produk tidak ditemukan. Coba kata kunci lain."
        lines = []
        for p in found:
            stock = "%d pcs" % p["stock"] if p["stock"] > 0 else "habis"
            lines.append(
                "%s — Rp %d, stok %s. %s"
                % (p["name"], p["price"], stock, p["description"])
            )
        return "\n".join(lines)
    if name == "get_order_status":
        order = store.get_order(tool_input.get("order_id", ""))
        if not order:
            return "Nomor order tidak ditemukan. Minta pembeli cek lagi nomornya."
        items = ", ".join("%s x%d" % (n, q) for n, q in order["items"])
        return (
            "Order %s (%s): %s. Status: %s. Kurir: %s, resi: %s."
            % (order["id"], order["customer"], items, order["status"],
               order["courier"], order["tracking"])
        )
    if name == "flag_for_human":
        flag = add_flag(
            tool_input.get("reason", ""),
            context.get("last_buyer_message", ""),
        )
        return "Flag eskalasi tercatat, seller akan follow up."
    return "Tool tidak dikenal: %s" % name


def run_agent(client, history, user_message, max_iterations=5):
    """One buyer turn. Returns (reply_text, flags_raised, tool_names_used)."""
    if client is None:
        client = MetaClient(model=MODEL_WONDER)
    history.append({"role": "user", "content": user_message})
    flags_before = len(FLAGS)
    tools_used = []
    reply = ""
    for _ in range(max_iterations):
        resp = client.messages(
            history, tools=TOOLS, max_tokens=1024, system=SYSTEM_PROMPT
        )
        blocks = resp.get("content", [])
        history.append({"role": "assistant", "content": blocks})
        tool_uses = [b for b in blocks if b.get("type") == "tool_use"]
        texts = [b.get("text", "") for b in blocks if b.get("type") == "text"]
        if texts:
            reply = "\n".join(texts)
        if not tool_uses:
            break
        results = []
        for tu in tool_uses:
            tools_used.append(tu["name"])
            out = execute_tool(
                tu["name"], tu.get("input", {}),
                {"last_buyer_message": user_message},
            )
            results.append({
                "type": "tool_result",
                "tool_use_id": tu["id"],
                "content": out,
            })
        history.append({"role": "user", "content": results})
    else:
        reply = reply or "Kak, sebentar ya, aku cek dulu ke seller."
    return reply, FLAGS[flags_before:], tools_used
