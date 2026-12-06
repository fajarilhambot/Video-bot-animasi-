"""Membuat naskah 6 adegan (6 x 10 detik = 60 detik) dari ide pengguna.

Memakai Google Gemini (ada tier gratis). Tanpa GEMINI_API_KEY, dipakai naskah template.
"""
import json
import logging
import os
import random
import re
import urllib.request

log = logging.getLogger("story")

SCENES = 6
THEMES = {"day", "night", "sunset", "forest", "indoor"}
HUMANS = {"boy", "girl", "man", "woman"}
ANIMALS = {"cat", "bunny", "bear", "frog"}
CHARACTERS = HUMANS | ANIMALS
AGES = {"child", "adult", "elder"}

# Warna baju (manusia) atau warna badan (hewan)
COLORS = {
    "orange": (255, 165, 60),
    "blue": (90, 160, 255),
    "pink": (255, 130, 180),
    "green": (110, 200, 110),
    "purple": (170, 120, 230),
    "yellow": (250, 215, 70),
    "brown": (170, 120, 80),
    "red": (225, 80, 80),
}
SKINS = {
    "light": (255, 224, 189),
    "tan": (224, 172, 125),
    "brown": (165, 112, 72),
    "dark": (110, 72, 48),
}
HAIRS = {
    "black": (35, 30, 30),
    "brown": (100, 60, 30),
    "blonde": (230, 200, 110),
    "red": (190, 80, 40),
    "gray": (190, 190, 190),
}
EMOTIONS = {"happy", "sad", "surprised", "angry"}
ACTIONS = {"jump", "walk", "wave", "idle"}

SYSTEM = f"""Kamu penulis naskah animasi kartun anak-anak. Dari ide pengguna, buat cerita
pendek tepat {SCENES} adegan dengan SATU tokoh utama. Balas HANYA JSON valid, tanpa teks lain:
{{"character":"boy|girl|man|woman|cat|bunny|bear|frog",
"age":"child|adult|elder",
"color":"orange|blue|pink|green|purple|yellow|brown|red",
"skin":"light|tan|brown|dark","hair":"black|brown|blonde|red|gray",
"scenes":[{{"narration":"...","dialog":"...","theme":"day|night|sunset|forest|indoor",
"emotion":"happy|sad|surprised|angry","action":"jump|walk|wave|idle"}}]}}
Pilih character sesuai tokoh di ide pengguna. Jika tokohnya manusia atau tidak jelas,
pilih manusia (boy/girl/man/woman) dan variasikan skin dan hair. color = warna baju
(atau warna badan jika hewan). age: child untuk boy/girl; untuk man/woman pilih adult
atau elder (jika kakek/nenek/lansia, pakai hair gray).
narration = kalimat narator (orang ketiga), maksimal 15 kata.
dialog = ucapan singkat tokoh utama itu sendiri (orang pertama), maksimal 6 kata,
sesuai emosi adegan.
Aturan: Bahasa Indonesia, ada awal-konflik-akhir yang bahagia, ramah anak."""


def _pick(value, allowed, default):
    return value if value in allowed else default


def _clean(scene: dict, look: dict) -> dict:
    return {
        "narration": str(scene.get("narration", "")).strip()[:150] or "...",
        "dialog": str(scene.get("dialog", "")).strip()[:50],
        "theme": _pick(scene.get("theme"), THEMES, "day"),
        "emotion": _pick(scene.get("emotion"), EMOTIONS, "happy"),
        "action": _pick(scene.get("action"), ACTIONS, "idle"),
        **look,
    }


def _look(data: dict) -> dict:
    character = _pick(data.get("character"), CHARACTERS, "boy")
    age = _pick(data.get("age"), AGES, "adult")
    if character in ("boy", "girl"):
        age = "child"
    return {
        "character": character,
        "age": age,
        "color": _pick(data.get("color"), COLORS, "blue"),
        "skin": _pick(data.get("skin"), SKINS, "tan"),
        "hair": _pick(data.get("hair"), HAIRS, "black"),
    }


def fallback_script(idea: str) -> list[dict]:
    """Naskah sederhana kalau API key tidak ada / gagal."""
    base = [
        (f"Hari yang cerah. Cerita kita tentang {idea}.", "Halo semuanya!", "day", "happy", "wave"),
        ("Tokoh kita memulai petualangan baru.", "Ayo kita berangkat!", "day", "happy", "walk"),
        ("Tiba-tiba ada kejadian tak terduga!", "Wah, apa itu?", "forest", "surprised", "jump"),
        ("Tokoh kita bingung harus berbuat apa.", "Aku harus bagaimana?", "sunset", "sad", "idle"),
        ("Tapi dia tidak menyerah dan mencoba lagi.", "Aku pasti bisa!", "sunset", "angry", "walk"),
        ("Akhirnya berhasil! Semua bahagia. Tamat.", "Hore, berhasil!", "night", "happy", "jump"),
    ]
    look = _look({
        "character": random.choice(sorted(HUMANS)),
        "color": random.choice(list(COLORS)),
        "skin": random.choice(list(SKINS)),
        "hair": random.choice(list(HAIRS)),
        "age": "adult",
    })
    return [
        _clean({"narration": n, "dialog": dlg, "theme": t, "emotion": e, "action": a}, look)
        for n, dlg, t, e, a in base
    ]


def _call_gemini(idea: str, key: str) -> str:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": idea}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    return data["candidates"][0]["content"]["parts"][0]["text"]


def generate_script(idea: str) -> list[dict]:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        log.warning("GEMINI_API_KEY kosong, pakai naskah template")
        return fallback_script(idea)
    try:
        text = _call_gemini(idea, key)
        data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
        look = _look(data)
        scenes = [_clean(s, look) for s in data["scenes"][:SCENES]]
        while len(scenes) < SCENES:
            scenes.append(scenes[-1])
        return scenes
    except Exception:
        log.exception("Gagal membuat naskah via Gemini, pakai template")
        return fallback_script(idea)
