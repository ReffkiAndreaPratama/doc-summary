# Ringkasan Dokumen AI

Ringkas dokumen panjang (PDF/MD/TXT) dengan model lokal Ollama - dokumen dipecah,
tiap bagian diringkas, lalu digabung. Bisa langsung dikirim ke Telegram.

## Pakai

```powershell
python doc_summary.py laporan.pdf
python doc_summary.py catatan.md --out ringkasan.txt
python doc_summary.py laporan.pdf --send-telegram --telegram-token <token> --telegram-chat <id>
```

Opsi: `--model`, `--ollama` (default http://127.0.0.1:11434), `--telegram-base`.

PDF butuh `pip install pypdf`.

## Cara kerja

1. Ekstrak teks (pypdf untuk PDF).
2. Potong per ±3000 karakter.
3. Ringkas tiap bagian dengan model lokal (maks 5 kalimat).
4. Gabungkan ringkasan (maks 10 kalimat).

## Sudah diuji

- TXT catatan proyek: 7 poin penting dihasilkan model lokal.
- PDF satu halaman: teks terekstrak, 4 poin ringkasan.
- Pengiriman Telegram ke mock server: pesan 519 karakter diterima.
- Tanpa model/token: pesan error yang jelas.

## Batasan

- Kualitas tergantung model lokal (model kecil bisa melewatkan detail).
- Dokumen sangat besar memerlukan banyak panggilan model (lambat di CPU).
