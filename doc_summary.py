#!/usr/bin/env python3
"""
Ringkas dokumen (PDF/MD/TXT) dengan model lokal Ollama.

Dokumen panjang dipecah, tiap bagian diringkas, lalu digabung jadi ringkasan akhir.
Bisa langsung dikirim ke Telegram.

Contoh:
  python doc_summary.py laporan.pdf
  python doc_summary.py catatan.md --out ringkasan.txt
  python doc_summary.py laporan.pdf --send-telegram --telegram-token X --telegram-chat 123
"""
import argparse
import json
import os
import sys
import urllib.request

DEFAULT_OLLAMA = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434')
DEFAULT_TG_BASE = os.environ.get('TELEGRAM_API_BASE', 'https://api.telegram.org')
CHUNK_SIZE = 3000


# ------------------------------------------------------------------ ekstraksi
def extract_text(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.pdf':
        try:
            from pypdf import PdfReader  # type: ignore
        except ImportError:
            try:
                from PyPDF2 import PdfReader  # type: ignore
            except ImportError:
                raise SystemExit('PDF butuh pypdf:  pip install pypdf')
        reader = PdfReader(path)
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or '')
            except Exception:  # noqa: BLE001
                continue
        return '\n'.join(pages)

    with open(path, 'rb') as fh:
        raw = fh.read()
    for enc in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('utf-8', 'replace')


def chunk_text(text, size=CHUNK_SIZE):
    text = text.strip()
    if not text:
        return []
    parts = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = max(text.rfind('\n', start + size // 2, end), text.rfind('. ', start + size // 2, end))
            if cut > start:
                end = cut + 1
        parts.append(text[start:end].strip())
        start = end
    return [p for p in parts if p]


# ------------------------------------------------------------------ ollama
def ollama_models(base):
    try:
        with urllib.request.urlopen(base.rstrip('/') + '/api/tags', timeout=5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        return [m.get('name', '') for m in data.get('models', []) if m.get('name')]
    except Exception:  # noqa: BLE001
        return []


def ollama_generate(base, model, prompt, timeout=600):
    payload = json.dumps({'model': model, 'prompt': prompt, 'stream': False,
                          'options': {'temperature': 0.2}}).encode('utf-8')
    req = urllib.request.Request(base.rstrip('/') + '/api/generate', data=payload,
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    return (data.get('response') or '').strip()


def summarize(text, base, model):
    parts = chunk_text(text)
    if not parts:
        raise SystemExit('Dokumen kosong.')
    notes = []
    for i, part in enumerate(parts, 1):
        prompt = ('Ringkas bagian %d dari %d dokumen berikut. Tulis poin penting saja, '
                  'bahasa Indonesia, maksimal 5 kalimat:\n\n%s' % (i, len(parts), part))
        notes.append(ollama_generate(base, model, prompt))
    combined = '\n'.join(n for n in notes if n)
    if len(parts) > 1:
        final = ollama_generate(base, model,
                                'Gabungkan ringkasan bagian berikut menjadi satu ringkasan akhir yang runut, '
                                'bahasa Indonesia, maksimal 10 kalimat:\n\n' + combined)
    else:
        final = combined
    return final, notes


# ------------------------------------------------------------------ telegram
def send_telegram(api_base, token, chat_id, text):
    payload = json.dumps({'chat_id': chat_id, 'text': text}).encode('utf-8')
    req = urllib.request.Request('%s/bot%s/sendMessage' % (api_base.rstrip('/'), token),
                                 data=payload, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode('utf-8'))


# ------------------------------------------------------------------ main
def main():
    parser = argparse.ArgumentParser(description='Ringkas dokumen dengan model lokal')
    parser.add_argument('file', help='PDF/MD/TXT')
    parser.add_argument('--model', default='')
    parser.add_argument('--ollama', default=DEFAULT_OLLAMA)
    parser.add_argument('--out', default='', help='simpan ringkasan ke file')
    parser.add_argument('--send-telegram', action='store_true')
    parser.add_argument('--telegram-token', default=os.environ.get('TELEGRAM_BOT_TOKEN', ''))
    parser.add_argument('--telegram-chat', default=os.environ.get('TELEGRAM_CHAT_ID', ''))
    parser.add_argument('--telegram-base', default=DEFAULT_TG_BASE)
    args = parser.parse_args()

    if not os.path.isfile(args.file):
        raise SystemExit('File tidak ditemukan: %s' % args.file)

    text = extract_text(args.file)
    if not text.strip():
        raise SystemExit('Tidak ada teks yang bisa dibaca dari dokumen.')

    models = [args.model] if args.model else ollama_models(args.ollama)
    if not models:
        raise SystemExit('Tidak ada model Ollama. Jalankan "ollama serve" dan pasang model.')
    model = models[0]

    print('Meringkas %d karakter dengan %s …' % (len(text), model), file=sys.stderr)
    final, notes = summarize(text, args.ollama, model)

    header = 'Ringkasan: %s' % os.path.basename(args.file)
    output = header + '\n' + ('-' * len(header)) + '\n' + final
    print(output)

    if args.out:
        with open(args.out, 'w', encoding='utf-8') as fh:
            fh.write(output + '\n')
        print('\nTersimpan:', args.out, file=sys.stderr)

    if args.send_telegram:
        if not args.telegram_token or not args.telegram_chat:
            print('Token/chat Telegram belum diisi - tidak dikirim.', file=sys.stderr)
            return 1
        send_telegram(args.telegram_base, args.telegram_token, args.telegram_chat, output[:4000])
        print('Terkirim ke Telegram.', file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main())
