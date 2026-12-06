"""Membuat naskah 6 adegan (6 x 10 detik = 60 detik) dari ide pengguna."""
import json
import logging
import os
import re

log = logging.getLogger("story")

SCENES = 6
THEMES = {"day", "night", "sunset", "forest", "indoor"}
COLORS = {
    "orange": (255, 165, 60),
    "blue": (90, 160, 255),
    "pink": (255, 130, 180),
    "green": (110, 200, 110),
    "purple": (170, 120, 230),
    "yellow": (250, 215, 70),
}
EMOTIONS = {"happy", "sad", "surprised", "angry"}
ACTIONS = {"jump", "walk", "wave", "idle"}

SYSTEM = f"""Kamu penulis naskah animasi kartun anak-anak. Dari ide pengguna, buat cerita
pendek tepat {SCENES} adegan. Balas HANYA JSON valid, tanpa teks lain:
{{"scenes":[{{"narration":"...","theme":"day|night|sunset|forest|indoor",
"color":"orange|blue|pink|green|purple|yellow",
"emotion":"happy|sad|surprised|angry","action":"jump|walk|wave|idle"}}]}}
Aturan: narasi Bahasa Indonesia, maksimal 22 kata per adegan, ada awal-konflik-akhir
yang bahagia, ramah anak."""


def _clean(scene: dict) -> dict:
    theme = scene.get("theme", "day")
    color = scene.get("color", "orange")
    emotion = scene.get("emotion", "happy")
    action = scene.get("action", "idle")
    return {
        "narration": str(scene.get("narration", "")).strip()[:220] or "...",
        "theme": theme if theme in THEMES else "day",
        "color": color if color in COLORS else "orange",
        "emotion": emotion if emotion in EMOTIONS else "happy",
        "action": action if action in ACTIONS else "idle",
    }


def fallback_script(idea: str) -> list[dict]:
    """Naskah sederhana kalau API key tidak ada / gagal."""
    base = [
        (f"Hari yang cerah. Cerita kita hari ini tentang {idea}.", "day", "happy", "wave"),
        ("Suatu hari, tokoh kita memulai petualangan baru.", "day", "happy", "walk"),
        ("Tiba-tiba ada sesuatu yang tak terduga terjadi!", "forest", "surprised", "jump"),
        ("Tokoh kita sedikit sedih dan bingung harus berbuat apa.", "sunset", "sad", "idle"),
        ("Tapi dia tidak menyerah dan mencoba sekali lagi.", "sunset", "angry", "walk"),
        ("Akhirnya berhasil! Semua senang dan bahagia. Tamat.", "night", "happy", "jump"),
    ]
    return [
        _clean({"narration": n, "theme": t, "emotion": e, "action": a,
                "color": list(COLORS)[i % len(COLORS)]})
        for i, (n, t, e, a) in enumerate(base)
    ]


def generate_script(idea: str) -> list[dict]:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        log.warning("ANTHROPIC_API_KEY kosong, pakai naskah fallback")
        return fallback_script(idea)
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=key)
        msg = client.messages.create(
            model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"),
            max_tokens=1500,
            system=SYSTEM,
            messages=[{"role": "user", "content": idea}],
        )
        text = msg.content[0].text
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        scenes = [_clean(s) for s in data["scenes"][:SCENES]]
        while len(scenes) < SCENES:
            scenes.append(scenes[-1])
        return scenes
    except Exception:
        log.exception("Gagal membuat naskah via API, pakai fallback")
        return fallback_script(idea)
