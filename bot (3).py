"""Bot Telegram pembuat film animasi serial: 20 karakter, suara berbeda,
dan sutradara yang membuat cerita bikin penasaran.

Alur:
  1. /film [nomor karakter] <ide cerita>   -> episode 1
  2. Penulis membuat naskah mentah, SUTRADARA mengoreksi dan menulis ulang
     (hook di awal, ketegangan naik, twist, cliffhanger di akhir)
  3. Tiap adegan: gambar (Pollinations) + suara karakter (Edge TTS)
  4. Video digabung (moviepy) lalu dikirim beserta teaser episode berikutnya
  5. /lanjut -> episode berikutnya yang menjawab cliffhanger sebelumnya
"""

import asyncio
import logging
import os
import tempfile
import time
import urllib.parse
from pathlib import Path

import PIL.Image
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
from director import (
    API_KEY,
    HEADERS,
    POLLINATIONS_BASE,
    add_episode,
    ask_llm,
    build_context,
    direct,
    extract_json,
    get_series,
    start_series,
)
from voices import synthesize, voice_style

load_dotenv()

# moviepy 1.0.3 memakai PIL.Image.ANTIALIAS yang sudah dihapus di Pillow 10+
# (penyebab umum error saat resize gambar). Tambal agar tetap jalan.
if not hasattr(PIL.Image, "ANTIALIAS"):
    PIL.Image.ANTIALIAS = PIL.Image.LANCZOS

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
# "1" = tampilkan tahap dan penyebab error di chat (matikan dengan 0)
TAMPILKAN_ERROR = os.environ.get("TAMPILKAN_ERROR", "1") == "1"
MAX_SCENES = int(os.environ.get("MAX_SCENES", "6"))
MAX_CAST = 4
VIDEO_W, VIDEO_H = 1024, 576

IMAGE_API = POLLINATIONS_BASE + "/image/"

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)
log = logging.getLogger("animator-bot")

# satu pekerjaan per user pada satu waktu
busy_users: set[int] = set()


# ---------------------------------------------------------------- naskah
def generate_draft(idea: str, cast: list[dict], konteks: str = "") -> list[dict]:
    """Penulis: buat naskah mentah (belum dikoreksi sutradara)."""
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
    user = f"Ide cerita: {idea}" + (f"\n\n{konteks}" if konteks else "")
    return extract_json(ask_llm(system, user, timeout=90), "[")


def normalize_scenes(raw: list[dict], cast: list[dict]) -> list[dict]:
    """Rapikan hasil sutradara: petakan speaker ke karakter, sisipkan tampilan."""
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
    last: Exception | None = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=180)
            r.raise_for_status()
            if not r.headers.get("content-type", "").startswith("image"):
                raise ValueError(
                    f"Layanan gambar tidak mengirim gambar: {r.text[:150]}"
                )
            path.write_bytes(r.content)
            return
        except Exception as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise last  # type: ignore[misc]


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


def make_film(
    idea: str,
    cast: list[dict],
    workdir: Path,
    episode_no: int = 1,
    previous: list[dict] | None = None,
    arahan: str = "",
    state: dict | None = None,
) -> tuple[Path, list[dict], dict]:
    state = state if state is not None else {}
    state["tahap"] = "menulis naskah"
    konteks = build_context(previous, arahan)
    draft = generate_draft(idea, cast, konteks)
    state["tahap"] = "sutradara mengoreksi naskah"
    info = direct(
        idea,
        cast,
        draft,
        episode_no=episode_no,
        previous=previous,
        arahan=arahan,
        max_scenes=MAX_SCENES,
    )
    scenes = normalize_scenes(info["scenes"], cast)

    clips = []
    for i, scene in enumerate(scenes, start=1):
        img = workdir / f"scene{i}.jpg"
        voice = workdir / f"scene{i}.mp3"
        state["tahap"] = f"membuat gambar adegan {i}"
        download_image(scene["image_prompt"], seed=1000 * episode_no + i, path=img)
        state["tahap"] = f"membuat suara adegan {i}"
        make_voice(scene["text"], scene["char_id"], voice)
        state["tahap"] = f"menyusun video adegan {i}"
        clips.append(build_scene_clip(img, voice))
    state["tahap"] = "menggabungkan dan menyimpan video"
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
    return out, scenes, info


# ---------------------------------------------------------------- handler
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Halo! Saya bot pembuat film animasi serial. Ada 20 karakter dengan "
        "suara masing-masing, dan sutradara yang menjaga ceritanya tetap seru.\n\n"
        "/karakter - daftar karakter dan gaya suaranya\n"
        "/film kucing kecil mencari rumah - episode 1, karakter dipilih acak\n"
        "/film 1 5 12 petualangan di hutan - pilih karakter nomor 1, 5, 12 "
        f"(maks {MAX_CAST})\n"
        "/lanjut - episode berikutnya (boleh tambah arahan, misalnya "
        "/lanjut munculkan musuh baru)\n\n"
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


async def run_episode(
    update: Update,
    idea: str,
    cast: list[dict],
    episode_no: int,
    previous: list[dict],
    arahan: str = "",
) -> None:
    user_id = update.effective_user.id
    if user_id in busy_users:
        await update.message.reply_text("Filmmu sebelumnya masih diproses, tunggu sebentar ya.")
        return

    busy_users.add(user_id)
    pemeran = ", ".join(c["nama"] for c in cast)
    status = await update.message.reply_text(
        f"Sutradara sedang menulis dan mengoreksi cerita Episode {episode_no}...\n"
        f"Pemeran: {pemeran}\nMohon tunggu."
    )
    state = {"tahap": "memulai"}
    try:
        with tempfile.TemporaryDirectory() as tmp:
            out, scenes, info = await asyncio.to_thread(
                make_film, idea, cast, Path(tmp), episode_no, previous, arahan, state
            )
            if episode_no == 1:
                start_series(user_id, idea, [c["id"] for c in cast])
            add_episode(user_id, info["judul"], info["ringkasan"], info["teaser"])

            caption = (
                f"\U0001F3AC {info['judul']} (Episode {episode_no})\n\n"
                f"Selanjutnya: {info['teaser']}\n\n"
                "Ketik /lanjut untuk episode berikutnya."
            )
            with open(out, "rb") as f:
                await update.message.reply_video(
                    video=f, caption=caption[:1000], supports_streaming=True
                )

        naskah = "\n".join(f"{s['speaker']}: {s['text']}" for s in scenes)
        pesan = f"Naskah Episode {episode_no}:\n{naskah}"
        if info["catatan"]:
            pesan += f"\n\nCatatan sutradara: {info['catatan']}"
        await update.message.reply_text(pesan[:3900])
        await status.delete()
    except Exception as e:
        log.exception("Gagal membuat film pada tahap: %s", state["tahap"])
        pesan = "Maaf, gagal membuat film."
        if TAMPILKAN_ERROR:
            pesan += (
                f"\nTahap: {state['tahap']}"
                f"\nPenyebab: {type(e).__name__}: {str(e)[:300]}"
            )
        else:
            pesan += " Coba lagi dengan ide yang lain."
        await status.edit_text(pesan)
    finally:
        busy_users.discard(user_id)


async def film(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    cast, idea = parse_film_args(context.args)
    if not idea:
        await update.message.reply_text(
            "Tulis idenya, contoh: /film 1 5 robot belajar melukis"
        )
        return
    await run_episode(update, idea, cast, episode_no=1, previous=[])


async def lanjut(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    series = get_series(update.effective_user.id)
    if not series or not series.get("episodes"):
        await update.message.reply_text(
            "Belum ada serial. Mulai dulu dengan /film, contoh: /film 1 5 petualangan di hutan"
        )
        return
    ids = set(series.get("cast_ids", []))
    cast = [c for c in CHARACTERS if c["id"] in ids] or random_characters(3)
    previous = series["episodes"]
    await run_episode(
        update,
        series["idea"],
        cast,
        episode_no=len(previous) + 1,
        previous=previous,
        arahan=" ".join(context.args).strip(),
    )


def main() -> None:
    if not TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN belum diisi (lihat .env.example).")
    if not API_KEY:
        log.warning(
            "POLLINATIONS_API_KEY kosong: pembuatan naskah dan gambar kemungkinan "
            "ditolak (ambil key di https://enter.pollinations.ai)."
        )
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("karakter", karakter))
    app.add_handler(CommandHandler("film", film))
    app.add_handler(CommandHandler("lanjut", lanjut))
    log.info("Bot berjalan...")
    app.run_polling()


if __name__ == "__main__":
    main()
