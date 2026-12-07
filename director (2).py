"""Sutradara: mengoreksi naskah, membuat penonton penasaran, dan mengatur
kelanjutan cerita antar episode.

Tugas sutradara:
  1. Koreksi: logika alur, konsistensi tokoh, dialog natural dan singkat
  2. Adegan 1 = pancingan (hook) yang langsung menarik perhatian
  3. Ketegangan naik tiap adegan, ada kejutan (twist) menjelang akhir
  4. Adegan terakhir = cliffhanger, berhenti di momen paling genting
  5. Episode lanjutan: menjawab cliffhanger sebelumnya lalu membuka misteri baru
  6. Menyimpan ringkasan tiap episode supaya /lanjut nyambung
"""

import json
import logging
import os
import re
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()  # agar .env terbaca sebelum konstanta di bawah dibuat

log = logging.getLogger("director")

# Pollinations kini memakai endpoint gen.pollinations.ai dan wajib API key
POLLINATIONS_BASE = os.environ.get(
    "POLLINATIONS_BASE", "https://gen.pollinations.ai"
).rstrip("/")
TEXT_API = POLLINATIONS_BASE + "/v1/chat/completions"
TEXT_MODEL = os.environ.get("TEXT_MODEL", "openai")
API_KEY = os.environ.get("POLLINATIONS_API_KEY", "").strip()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; film-bot)"}
if API_KEY:
    HEADERS["Authorization"] = f"Bearer {API_KEY}"
DATA_FILE = Path(os.environ.get("DATA_DIR", "data")) / "series.json"


# ---------------------------------------------------------------- LLM
def ask_llm(system: str, user: str, timeout: int = 120) -> str:
    payload = {
        "model": TEXT_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    last: Exception | None = None
    for attempt in range(3):
        try:
            r = requests.post(
                TEXT_API, json=payload, headers=HEADERS, timeout=timeout
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        except Exception as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise last  # type: ignore[misc]


def extract_json(text: str, opener: str = "["):
    """Ambil JSON array ('[') atau object ('{') dari balasan LLM."""
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    closer = "]" if opener == "[" else "}"
    start, end = text.find(opener), text.rfind(closer)
    if start == -1 or end == -1 or end < start:
        raise ValueError("JSON tidak ditemukan pada balasan")
    return json.loads(text[start : end + 1])


# ---------------------------------------------------------------- konteks serial
def build_context(previous: list[dict] | None, arahan: str = "") -> str:
    """Teks konteks episode-episode sebelumnya untuk prompt naskah."""
    parts = []
    if previous:
        parts.append("Ringkasan episode sebelumnya:")
        for i, ep in enumerate(previous[-3:], start=max(1, len(previous) - 2)):
            parts.append(f"- Episode {i} ({ep.get('judul', '')}): {ep.get('ringkasan', '')}")
        parts.append(
            "Cliffhanger episode terakhir yang harus dijawab: "
            + str(previous[-1].get("teaser", ""))
        )
    if arahan:
        parts.append(f"Permintaan penonton untuk episode ini: {arahan}")
    return "\n".join(parts)


# ---------------------------------------------------------------- sutradara
def direct(
    idea: str,
    cast: list[dict],
    draft: list[dict],
    episode_no: int = 1,
    previous: list[dict] | None = None,
    arahan: str = "",
    max_scenes: int = 6,
) -> dict:
    """Perbaiki naskah mentah.

    Hasil: {"judul", "ringkasan", "teaser", "catatan", "scenes"}
    `scenes` berformat sama dengan draft: speaker, text, image_prompt.
    """
    names = ", ".join(c["nama"] for c in cast)
    system = (
        "Kamu SUTRADARA film animasi serial yang berpengalaman. Tugasmu "
        "mengoreksi naskah mentah lalu menulis ulang versi final yang membuat "
        "penonton terpaku dan tidak sabar menunggu episode berikutnya.\n\n"
        "Aturan sutradara:\n"
        "1. KOREKSI: perbaiki alur yang tidak logis, kontradiksi, pengulangan, "
        "dan dialog yang kaku. Dialog natural, singkat (maksimal 25 kata per adegan). "
        "Sikap tiap tokoh harus sesuai kepribadiannya.\n"
        "2. HOOK: adegan pertama harus langsung menarik: kejadian aneh, bahaya, "
        "atau pertanyaan yang memancing rasa ingin tahu. Jangan buka dengan "
        "perkenalan yang membosankan.\n"
        "3. KETEGANGAN: konflik jelas dan makin naik di setiap adegan. Sisipkan "
        "satu kejutan (twist) menjelang akhir.\n"
        "4. CLIFFHANGER: adegan terakhir berhenti di momen paling genting atau "
        "berupa pertanyaan besar. Jangan diselesaikan.\n"
        "5. SERIAL: jika ada episode sebelumnya, 1-2 adegan awal menjawab "
        "cliffhanger lama secara singkat, lalu buka misteri baru.\n"
        "6. Cerita ramah semua umur: tanpa kekerasan grafis atau konten dewasa.\n\n"
        f"Pemeran (gunakan nama persis): {names}. Narator boleh dipakai dengan "
        'nama "Narator".\n\n'
        "Balas HANYA dengan JSON object (tanpa markdown) berisi kunci:\n"
        '"judul" (judul episode yang memancing penasaran, maksimal 6 kata),\n'
        '"ringkasan" (ringkasan episode 2-3 kalimat, termasuk akhir cliffhanger),\n'
        '"teaser" (1 kalimat pancingan untuk episode berikutnya, tanpa membocorkan jawaban),\n'
        '"catatan" (1-2 kalimat: apa saja yang kamu koreksi atau tingkatkan),\n'
        f'"scenes" (array tepat {max_scenes} objek; tiap objek berisi "speaker", '
        '"text" bahasa Indonesia, dan "image_prompt" deskripsi visual bahasa '
        "Inggris gaya animasi 3D berwarna tanpa mendeskripsikan wajah tokoh)."
    )
    konteks = build_context(previous, arahan)
    user = (
        f"Ide cerita: {idea}\nEpisode ke-{episode_no}\n"
        + (konteks + "\n" if konteks else "")
        + "\nNaskah mentah:\n"
        + json.dumps(draft, ensure_ascii=False)
    )
    try:
        data = extract_json(ask_llm(system, user), "{")
        scenes = data.get("scenes")
        if not isinstance(scenes, list) or not scenes:
            raise ValueError("scenes kosong")
        return {
            "judul": str(data.get("judul") or f"Episode {episode_no}").strip(),
            "ringkasan": str(data.get("ringkasan") or "").strip(),
            "teaser": str(data.get("teaser") or "").strip()
            or "Apa yang akan terjadi selanjutnya? Nantikan episode berikutnya!",
            "catatan": str(data.get("catatan") or "").strip(),
            "scenes": scenes[:max_scenes],
        }
    except Exception:
        log.exception("Sutradara gagal, memakai naskah mentah")
        return {
            "judul": f"Episode {episode_no}",
            "ringkasan": " ".join(str(s.get("text", "")) for s in draft)[:300],
            "teaser": "Apa yang akan terjadi selanjutnya? Nantikan episode berikutnya!",
            "catatan": "",
            "scenes": draft,
        }


# ---------------------------------------------------------------- memori serial
def _load() -> dict:
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data: dict) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_series(user_id: int) -> dict | None:
    return _load().get(str(user_id))


def start_series(user_id: int, idea: str, cast_ids: list[int]) -> None:
    data = _load()
    data[str(user_id)] = {"idea": idea, "cast_ids": cast_ids, "episodes": []}
    _save(data)


def add_episode(user_id: int, judul: str, ringkasan: str, teaser: str) -> int:
    """Simpan episode; mengembalikan nomor episode yang tersimpan."""
    data = _load()
    series = data.setdefault(
        str(user_id), {"idea": "", "cast_ids": [], "episodes": []}
    )
    series["episodes"].append(
        {"judul": judul, "ringkasan": ringkasan, "teaser": teaser}
    )
    _save(data)
    return len(series["episodes"])
