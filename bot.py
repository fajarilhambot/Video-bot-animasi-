"""Bot Telegram pembuat film animasi sederhana.

Alur:
  1. User kirim /film <ide cerita>
  2. Naskah dibuat per adegan (narasi + deskripsi gambar)
  3. Tiap adegan: gambar (Pollinations) + suara narasi (gTTS)
  4. Semua adegan digabung jadi satu video MP4 (moviepy) lalu dikirim
"""

import asyncio
import json
import logging
import os
import re
import tempfile
import urllib.parse
from pathlib import Path

import requests
from dotenv import load_dotenv
from gtts import gTTS
from moviepy.editor import (
    AudioFileClip,
    CompositeVideoClip,
    ImageClip,
    concatenate_videoclips,
)
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

load_dotenv()

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
MAX_SCENES = int(os.environ.get("MAX_SCENES", "5"))
LANG = os.environ.get("NARRATION_LANG", "id")
VIDEO_W, VIDEO_H = 1024, 576

TEXT_API = "https://text.pollinations.ai/openai"
IMAGE_API = "https://image.pollinations.ai/prompt/"

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
log = logging.getLogger("animator-bot")

# satu pekerjaan per user pada satu waktu
busy_users: set[int] = set()


# ---------------------------------------------------------------- naskah
def generate_script(idea: str) -> list[dict]:
    """Minta LLM membuat naskah. Hasil: [{"narration": ..., "image_prompt": ...}]"""
    system = (
        "Kamu penulis naskah film animasi pendek. Balas HANYA dengan JSON array "
        f"berisi tepat {MAX_SCENES} objek. Tiap objek punya dua kunci: "
        '"narration" (1-2 kalimat narasi dalam bahasa Indonesia) dan '
        '"image_prompt" (deskripsi visual adegan dalam bahasa Inggris, gaya '
        "animasi 3D berwarna, tokoh dan suasana konsisten antar adegan). "
        "Tanpa teks lain, tanpa markdown."
    )
    payload = {
        "model": "openai",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": f"Ide cerita: {idea}"},
        ],
    }
    r = requests.post(TEXT_API, json=payload, timeout=90)
    r.raise_for_status()
    content = r.json()["choices"][0]["message"]["content"].strip()
    content = re.sub(r"^```(?:json)?|```$", "", content, flags=re.MULTILINE).strip()
    start, end = content.find("["), content.rfind("]")
    scenes = json.loads(content[start : end + 1])
    cleaned = []
    for s in scenes[:MAX_SCENES]:
        narration = str(s.get("narration", "")).strip()
        image_prompt = str(s.get("image_prompt", "")).strip()
        if narration and image_prompt:
            cleaned.append({"narration": narration, "image_prompt": image_prompt})
    if not cleaned:
        raise ValueError("Naskah kosong")
    return cleaned


# ---------------------------------------------------------------- aset
def download_image(prompt: str, seed: int, path: Path) -> None:
    url = (
        IMAGE_API
        + urllib.parse.quote(prompt)
        + f"?width={VIDEO_W}&height={VIDEO_H}&nologo=true&seed={seed}"
    )
    r = requests.get(url, timeout=180)
    r.raise_for_status()
    path.write_bytes(r.content)


def make_voice(text: str, path: Path) -> None:
    gTTS(text=text, lang=LANG).save(str(path))


# ---------------------------------------------------------------- video
def build_scene_clip(image_path: Path, audio_path: Path) -> CompositeVideoClip:
    audio = AudioFileClip(str(audio_path))
    duration = audio.duration + 0.6
    clip = (
        ImageClip(str(image_path))
        .set_duration(duration)
        .resize((VIDEO_W, VIDEO_H))
    )
    # efek zoom pelan (Ken Burns)
    zoomed = clip.resize(lambda t: 1 + 0.05 * (t / duration))
    scene = CompositeVideoClip(
        [zoomed.set_position("center")], size=(VIDEO_W, VIDEO_H)
    ).set_duration(duration)
    return scene.set_audio(audio)


def make_film(idea: str, workdir: Path) -> tuple[Path, list[dict]]:
    scenes = generate_script(idea)
    clips = []
    for i, scene in enumerate(scenes, start=1):
        img = workdir / f"scene{i}.jpg"
        voice = workdir / f"scene{i}.mp3"
        download_image(scene["image_prompt"], seed=1000 + i, path=img)
        make_voice(scene["narration"], voice)
        clips.append(build_scene_clip(img, voice))
    film = concatenate_videoclips(clips, method="compose")
    out = workdir / "film.mp4"
    film.write_videofile(
        str(out),
        fps=24,
        codec="libx264",
        audio_codec="aac",
        preset="veryfast",
        logger=None,
    )
    for c in clips:
        c.close()
    film.close()
    return out, scenes


# ---------------------------------------------------------------- handler
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Halo! Saya bot pembuat film animasi.\n\n"
        "Kirim ide cerita dengan format:\n"
        "/film kucing kecil mencari rumah baru di kota besar\n\n"
        "Proses butuh sekitar 1-3 menit."
    )


async def film(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    idea = " ".join(context.args).strip()
    if not idea:
        await update.message.reply_text("Tulis idenya, contoh: /film robot belajar melukis")
        return
    if user_id in busy_users:
        await update.message.reply_text("Filmmu sebelumnya masih diproses, tunggu sebentar ya.")
        return

    busy_users.add(user_id)
    status = await update.message.reply_text("Sedang membuat film... mohon tunggu.")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out, scenes = await asyncio.to_thread(make_film, idea, Path(tmp))
            caption = "\n".join(f"{i}. {s['narration']}" for i, s in enumerate(scenes, 1))
            with open(out, "rb") as f:
                await update.message.reply_video(
                    video=f, caption=caption[:1000], supports_streaming=True
                )
        await status.delete()
    except Exception:
        log.exception("Gagal membuat film")
        await status.edit_text("Maaf, gagal membuat film. Coba lagi dengan ide yang lain.")
    finally:
        busy_users.discard(user_id)


def main() -> None:
    if not TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN belum diisi (lihat .env.example).")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("film", film))
    log.info("Bot berjalan...")
    app.run_polling()


if __name__ == "__main__":
    main()
