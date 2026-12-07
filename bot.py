"""Bot Telegram pembuat film animasi dengan 20 karakter dan suara berbeda.

Alur:
  1. User kirim /film [nomor karakter] <ide cerita>
     contoh: /film 1 5 12 petualangan mencari harta karun
  2. Naskah dibuat per adegan (siapa bicara + dialog + deskripsi gambar)
  3. Tiap adegan: gambar (Pollinations) + suara karakter (Edge TTS)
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

from characters import CHARACTERS, cast_for_prompt, random_characters
from voices import synthesize, voice_style

load_dotenv()

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
MAX_SCENES = int(os.environ.get("MAX_SCENES", "6"))
MAX_CAST = 4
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
def generate_script(idea: str, cast: list[dict]) -> list[dict]:
    """Minta LLM membuat naskah.

    Hasil: [{"speaker", "char_id", "text", "image_prompt"}]
    """
    names = ", ".join(c["nama"] for c in cast)
    system = (
        "Kamu penulis naskah film animasi pendek. Balas HANYA dengan JSON array "
        f"berisi tepat {MAX_SCENES} objek. Tiap objek punya tiga kunci: "
        f'"speaker" (salah satu dari: {names}, atau "Narator"), '
        '"text" (1-2 kalimat dialog atau narasi dalam bahasa Indonesia, '
        "diucapkan oleh speaker), "
        '"image_prompt" (deskripsi visual adegan dalam bahasa Inggris, gaya '
        "animasi 3D berwarna, tanpa mendeskripsikan wajah tokoh). "
        "Gunakan semua pemeran secara bergantian.\n\nPemeran:\n"
        + cast_for_prompt(cast)
        + "\n\nTanpa teks lain, tanpa markdown."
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
    raw = json.loads(content[start : end + 1])

    by_name = {c["nama"].lower(): c for c in cast}
    scenes = []
    for s in raw[:MAX_SCENES]:
        text = str(s.get("text", "")).strip()
        image_prompt = str(s.get("image_prompt", "")).strip()
        if not text or not image_prompt:
            continue
        char = by_name.get(str(s.get("speaker", "")).strip().lower())
        if char:
            # sisipkan tampilan tokoh agar wajah/pakaian konsisten
            image_prompt += ", " + char["visual"]
        scenes.append(
            {
                "speaker": char["nama"] if char else "Narator",
                "char_id": char["id"] if char else None,
                "text": text,
                "image_prompt": image_prompt,
            }
        )
    if not scenes:
        raise ValueError("Naskah kosong")
    return scenes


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


def make_voice(text: str, char_id, path: Path) -> None:
    try:
        synthesize(text, char_id, path)
    except Exception:
        log.exception("Edge TTS gagal, pakai gTTS sebagai cadangan")
        gTTS(text=text, lang="id").save(str(path))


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


def make_film(idea: str, cast: list[dict], workdir: Path) -> tuple[Path, list[dict]]:
    scenes = generate_script(idea, cast)
    clips = []
    for i, scene in enumerate(scenes, start=1):
        img = workdir / f"scene{i}.jpg"
        voice = workdir / f"scene{i}.mp3"
        download_image(scene["image_prompt"], seed=1000 + i, path=img)
        make_voice(scene["text"], scene["char_id"], voice)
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
        "Halo! Saya bot pembuat film animasi dengan 20 karakter, "
        "masing-masing punya suara sendiri.\n\n"
        "/karakter - lihat daftar karakter dan gaya suaranya\n"
        "/film kucing kecil mencari rumah - karakter dipilih acak\n"
        "/film 1 5 12 petualangan di hutan - pilih karakter nomor 1, 5, 12 "
        f"(maks {MAX_CAST})\n\n"
        "Proses butuh sekitar 1-3 menit."
    )


async def karakter(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lines = [
        f"{c['id']}. {c['nama']} ({c['usia']} th, {c['peran']})\n"
        f"    suara: {voice_style(c['id'])}"
        for c in CHARACTERS
    ]
    await update.message.reply_text("\n".join(lines))


def parse_film_args(args: list[str]) -> tuple[list[dict], str]:
    """Pisahkan nomor karakter di depan dari ide cerita."""
    ids: list[int] = []
    rest = list(args)
    while rest and rest[0].isdigit() and 1 <= int(rest[0]) <= len(CHARACTERS):
        n = int(rest.pop(0))
        if n not in ids:
            ids.append(n)
    cast = [c for c in CHARACTERS if c["id"] in ids][:MAX_CAST]
    if not cast:
        cast = random_characters(3)
    return cast, " ".join(rest).strip()


async def film(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    cast, idea = parse_film_args(context.args)
    if not idea:
        await update.message.reply_text(
            "Tulis idenya, contoh: /film 1 5 robot belajar melukis"
        )
        return
    if user_id in busy_users:
        await update.message.reply_text("Filmmu sebelumnya masih diproses, tunggu sebentar ya.")
        return

    busy_users.add(user_id)
    pemeran = ", ".join(c["nama"] for c in cast)
    status = await update.message.reply_text(
        f"Sedang membuat film... mohon tunggu.\nPemeran: {pemeran}"
    )
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out, scenes = await asyncio.to_thread(make_film, idea, cast, Path(tmp))
            caption = "\n".join(f"{s['speaker']}: {s['text']}" for s in scenes)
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
    app.add_handler(CommandHandler("karakter", karakter))
    app.add_handler(CommandHandler("film", film))
    log.info("Bot berjalan...")
    app.run_polling()


if __name__ == "__main__":
    main()
