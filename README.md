# SellerChat AI

Agen live-chat untuk seller online Indonesia — menjawab stok, harga, dan status
pesanan lewat tools beneran (bukan hafalan), memverifikasi bukti transfer,
mentranskrip voice note, dan melempar kasus sulit ke manusia.

Dibuat untuk **Meta Global AI Developer Hackathon 2026** (track Indie Developer /
Build for Your World). Semua kode di repo ini ditulis selama periode building
27 Okt – 4 Nov 2026.

## MVP

1. Chat agent bahasa Indonesia gaya seller (sopan, santai, singkat, "kak").
2. Tools order & produk atas database toko (mock SQLite) — lookup beneran.
3. Verifikasi screenshot bukti transfer (nominal/bank/pengirim vs nominal pesanan).
4. Transkrip voice note pembeli → dijawab seperti chat.
5. Eskalasi + seller console — kasus refund/komplain/keyakinan rendah dirangkum
   ke manusia; aksi sensitif butuh approve seller (human-in-the-loop).

## Non-goals (dijaga ketat)

Integrasi marketplace beneran, pembayaran beneran, multi-seller SaaS, mobile app,
dashboard analitik. Demo memakai aplikasi web sendiri yang mensimulasikan chat toko.

## Tech

| Kebutuhan | Tech |
|---|---|
| Otak agen + tool use | Muse Wonder via Meta Model API |
| Klasifikasi intent / draf cepat | Muse Spark |
| Transkrip voice note | Muse Voice Transcribe |
| Baca screenshot struk | Muse Image |
| Segmentasi area struk | SAM 3.1 |
| Membangun | Muse Code |

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export META_API_KEY="..."   # jangan pernah commit key ke repo
uvicorn app.main:app --reload --port 8000
```

Buka http://localhost:8000 — panel kiri chat pembeli, panel kanan console seller.

## Struktur

```text
app/
  main.py        FastAPI: /api/chat, /api/console/flags, frontend statis
  agent.py       agent loop + definisi tools + eskalasi
  meta_client.py klien Meta Model API (format Anthropic Messages)
  store.py       database toko mock (SQLite) + seed data
  static/        frontend dua panel (buyer chat + seller console)
docs/DESIGN.md   desain final yang disetujui
```

## Demo 3 menit

1. "kak, pesanan saya udah dikirim belum?" → agen cek tools → jawab status.
2. Voice note → tertranskrip → dijawab.
3. Screenshot bukti transfer → nominal dicocokkan → konfirmasi.
4. Kasus refund → eskalasi + ringkasan → seller approve di console.
