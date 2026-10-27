# SellerChat AI — Desain Final

**Hackathon:** Meta Global AI Developer Hackathon, track Indie Developer / Build for Your World
**Periode building:** 27 Okt – 4 Nov 2026 (kode ditulis mulai 27 Okt — patuh aturan "new work only")
**Submit:** paling lambat 5 Nov 2026 09:00 WIB (4 Nov 21:00 ET). Target internal: submit 4 Nov siang WIB.
**Tim:** solo. **Repo:** publik (dibuat 27 Okt). **Demo:** video 3 menit, screen recording + voiceover, tanpa tampil muka.

## Masalah

Seller online Indonesia kebanjiran chat pembeli: tanya stok, harga, status pesanan,
kirim screenshot bukti transfer, kirim voice note. Balas manual lambat dan tidak
scalable (pengalaman Strix: live chat CS sampai ~1.200 chat/shift). Bot yang ada
umumnya rule-based / FAQ-only — bukan agen.

## Solusi

Agen live-chat yang **bertindak**, bukan sekadar menjawab:

1. **Chat agent bahasa Indonesia** dengan gaya seller (sopan, santai, singkat,
   "kak") — menjawab stok, harga, status pesanan dan pengiriman.
2. **Tools order & produk** — agen mengecek database toko (mock): produk, stok,
   pesanan, status kirim. Bukan hafalan, tapi lookup beneran.
3. **Verifikasi bukti transfer** — pembeli upload screenshot struk → agen membaca
   nominal, bank, pengirim → dicocokkan dengan nominal pesanan → konfirmasi atau
   flag kalau tidak cocok.
4. **Transkrip voice note** — voice note pembeli diubah jadi teks, lalu dijawab
   agen seperti chat biasa.
5. **Eskalasi + seller console** — kalau keyakinan rendah, atau soal refund /
   komplain berat, agen merangkum dan melempar ke manusia. Untuk aksi sensitif
   (konfirmasi pembayaran, refund), draf agen harus di-approve seller dulu
   (human-in-the-loop).

## Yang TIDAK masuk scope (dijaga ketat)

- Integrasi marketplace beneran (Shopee/Tokopedia/WA Business API) — demo pakai
  aplikasi web sendiri yang mensimulasikan chat toko.
- Pembayaran beneran, multi-seller SaaS, aplikasi mobile, dashboard analitik.

## Arsitektur

- **Frontend web (satu app, dua panel):** panel chat pembeli + panel console seller
  (antrean eskalasi, approve draf, riwayat).
- **Backend FastAPI:** agent loop + definisi tools + endpoint voice & image.
- **Database mock SQLite:** produk, pesanan, pengiriman — cukup realistis buat demo.
- **Model via Meta Model API** (kredit $150, spend alert Rp 2.723.850 sudah di-set).

## Mapping required tech

| Kebutuhan | Tech |
|---|---|
| Otak agen + tool use | Muse Wonder |
| Klasifikasi intent / draf cepat | Muse Spark |
| Transkrip voice note | Muse Voice Transcribe |
| Baca screenshot struk | Muse Image |
| Segmentasi area struk | SAM 3.1 |
| Membangun | Muse Code |

Stretch goal (hanya kalau inti selesai): varian open-weight (Glimmer / Spark Open)
untuk bonus Best Build on Meta Open Weight Models. Bukan prioritas.

## Alur demo 3 menit (tanpa muka, screen + voiceover)

1. Pembeli: "kak, pesanan saya udah dikirim belum?" → agen cek tools → jawab status.
2. Pembeli kirim voice note → tertranskrip → dijawab.
3. Pembeli upload screenshot bukti transfer → agen baca nominal → cocok → konfirmasi.
4. Kasus sulit (refund) → agen eskalasi + ringkasan → seller approve di console.

## Timeline

- **27 Okt:** repo publik + skeleton + koneksi Meta API (cek kredit $150 di Billing).
- **28–29 Okt:** agen chat inti + tools order/produk.
- **30 Okt:** verifikasi struk (image).
- **31 Okt:** voice transcribe + eskalasi + seller console.
- **1 Nov:** poles tone Indonesia + uji end-to-end.
- **2 Nov:** naskah + rekam demo 3 menit.
- **3 Nov:** README, buffer, persiapan submit.
- **4 Nov:** submit (target siang WIB).

## Risiko & mitigasi

- Kredit $150 belum mendarat saat mulai → cek Billing 27 Okt pagi; tanpa kredit,
  jangan panggil API (nanti ditagih ke kartu).
- Akurasi baca struk tidak 100% → desainnya flag ketidakcocokan ke manusia,
  bukan nebak.
- Scope creep → daftar non-goal di atas mengikat; fitur baru masuk backlog, bukan MVP.
