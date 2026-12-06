# 🎬 Telegram Bot Animasi Kartun 1 Menit

Bot Telegram yang mengubah ide cerita jadi video kartun 2D berdurasi **60 detik**
(6 adegan × 10 detik) dengan karakter beranimasi, latar berganti, subtitle, dan narasi suara.

## Cara kerja

1. Pengguna kirim ide, mis. `kucing kecil mencari teman di hutan`
2. `story.py` membuat naskah 6 adegan (via Claude API, atau template jika tanpa API key)
3. `animator.py` menggambar frame (Pillow), menambah suara (gTTS), merender MP4 (MoviePy)
4. Bot mengirim video ke chat

## Instalasi

Butuh Python 3.10+ dan [ffmpeg](https://ffmpeg.org/) (otomatis lewat Docker).

```bash
git clone <url-repo-kamu>
cd <nama-repo>
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # lalu isi TELEGRAM_BOT_TOKEN
python bot.py
```

Token bot didapat dari [@BotFather](https://t.me/BotFather).

## Docker

```bash
docker build -t cartoon-bot .
docker run --env-file .env cartoon-bot
```

## Konfigurasi (`.env`)

| Variabel | Fungsi |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Wajib. Token dari BotFather |
| `ANTHROPIC_API_KEY` | Opsional. Naskah cerita otomatis; tanpa ini pakai template |
| `CLAUDE_MODEL` | Opsional. Default `claude-sonnet-5-5` |
| `TTS_LANG` | Bahasa narasi, default `id` |
| `MAX_CONCURRENT_RENDERS` | Jumlah render bersamaan, default 1 |

## Kustomisasi

- Durasi: ubah `SCENES` di `story.py` dan `SCENE_SEC` di `animator.py`
- Resolusi/FPS: `W`, `H`, `FPS` di `animator.py`
- Tema latar & karakter: `THEME_COLORS` dan `_character()` di `animator.py`

## Catatan

- Narasi gTTS butuh koneksi internet; jika gagal, video tetap dibuat tanpa suara.
- Render memakai CPU, jadi diproses antre satu per satu.
- Untuk video AI "asli" (bukan gambar prosedural), ganti `render_video` dengan panggilan ke API video generatif.
