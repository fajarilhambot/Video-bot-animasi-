"""Render animasi kartun 2D (Pillow + MoviePy) dari naskah adegan."""
import logging
import math
import os
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from story import COLORS, HAIRS, HUMANS, SKINS
from voices import NARRATOR, voice_for

log = logging.getLogger("animator")

W, H = 640, 360
FPS = 12
SCENE_SEC = 10
GROUND_Y = 270
LINE = (40, 40, 40)

# (langit atas, langit bawah, tanah)
THEME_COLORS = {
    "day": ((120, 200, 255), (210, 240, 255), (100, 190, 90)),
    "night": ((15, 20, 60), (50, 60, 110), (40, 90, 70)),
    "sunset": ((250, 120, 80), (255, 200, 120), (120, 150, 70)),
    "forest": ((90, 170, 130), (170, 220, 170), (60, 140, 70)),
    "indoor": ((240, 220, 190), (250, 235, 215), (180, 130, 90)),
}

_FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def _font(size):
    for p in _FONT_PATHS:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


FONT = _font(20)


def _lerp(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- latar

def _background(d: ImageDraw.ImageDraw, theme: str, t: float):
    top, bottom, ground = THEME_COLORS[theme]
    for y in range(GROUND_Y):
        k = y / GROUND_Y
        d.line([(0, y), (W, y)], fill=tuple(int(_lerp(top[i], bottom[i], k)) for i in range(3)))
    d.rectangle([0, GROUND_Y, W, H], fill=ground)

    if theme == "night":
        for i in range(25):  # bintang berkedip
            x, y = (i * 97) % W, (i * 53) % 160
            r = 1 + (math.sin(t * 3 + i) > 0.3)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 220))
        d.ellipse([520, 30, 570, 80], fill=(250, 250, 220))
    elif theme != "indoor":
        sx = 540 if theme == "day" else 120
        sy = 60 if theme == "day" else 190
        d.ellipse([sx - 30, sy - 30, sx + 30, sy + 30], fill=(255, 220, 80))
        for i in range(3):  # awan bergerak
            cx = (i * 260 + t * 20) % (W + 160) - 80
            cy = 50 + i * 28
            for dx, dy, r in [(0, 0, 24), (24, -8, 28), (50, 0, 22)]:
                d.ellipse([cx + dx - r, cy + dy - r, cx + dx + r, cy + dy + r], fill=(255, 255, 255))
    else:
        d.rectangle([60, 60, 180, 160], fill=(170, 220, 255), outline=(120, 80, 50), width=6)
        d.line([(120, 60), (120, 160)], fill=(120, 80, 50), width=4)

    if theme == "forest":
        for x in (40, 230, 400, 600):
            d.rectangle([x - 8, 190, x + 8, GROUND_Y], fill=(110, 75, 45))
            d.ellipse([x - 45, 110, x + 45, 215], fill=(40, 120, 60))


# ---------------------------------------------------------------- wajah

def _face(d, cx, cy, emotion, t, s=1.0):
    """Wajah dengan skala s (1.0 = hewan, ~0.75 = manusia)."""
    blink = (t % 3.0) < 0.12
    lw = max(2, int(3 * s))
    for sign in (-1, 1):
        ex = cx + sign * 16 * s
        ey = cy - 8 * s
        if blink:
            d.line([(ex - 7 * s, ey), (ex + 7 * s, ey)], fill="black", width=lw)
        else:
            r = (11 if emotion == "surprised" else 9) * s
            d.ellipse([ex - r, ey - r, ex + r, ey + r], fill="white", outline="black")
            p = 4 * s
            d.ellipse([ex - p, ey - p, ex + p, ey + p], fill="black")
    if emotion == "happy":
        d.arc([cx - 18 * s, cy + 2 * s, cx + 18 * s, cy + 28 * s], 10, 170, fill="black", width=lw)
    elif emotion == "sad":
        d.arc([cx - 14 * s, cy + 14 * s, cx + 14 * s, cy + 34 * s], 190, 350, fill="black", width=lw)
        d.ellipse([cx + 20 * s, cy + 2 * s, cx + 26 * s, cy + 14 * s], fill=(100, 180, 255))
    elif emotion == "surprised":
        d.ellipse([cx - 8 * s, cy + 10 * s, cx + 8 * s, cy + 30 * s], fill="black")
    else:  # angry
        d.line([(cx - 26 * s, cy - 24 * s), (cx - 8 * s, cy - 16 * s)], fill="black", width=lw + 1)
        d.line([(cx + 26 * s, cy - 24 * s), (cx + 8 * s, cy - 16 * s)], fill="black", width=lw + 1)
        d.line([(cx - 12 * s, cy + 18 * s), (cx + 12 * s, cy + 18 * s)], fill="black", width=lw)


# ---------------------------------------------------------------- gerak

def _motion(scene, lt):
    action = scene["action"]
    x, y = W / 2, GROUND_Y
    arm_up = 0.0
    swing = 0.0
    if action == "walk":
        x = _lerp(110, W - 110, lt / SCENE_SEC)
        y -= abs(math.sin(lt * 6)) * 8
        swing = math.sin(lt * 8) * 8
    elif action == "jump":
        y -= abs(math.sin(math.pi * lt * 0.9)) * 70
    elif action == "wave":
        arm_up = math.sin(lt * 8)
    else:
        y -= math.sin(lt * 2) * 3  # napas
    return x, y, arm_up, swing


# ---------------------------------------------------------------- hewan

def _ears(d, x, y, body, kind):
    for dx in (-38, 38):
        if kind == "bunny":
            d.ellipse([x + dx - 12, y - 195, x + dx + 12, y - 118], fill=body, outline=LINE, width=3)
            d.ellipse([x + dx - 5, y - 185, x + dx + 5, y - 130], fill=(255, 190, 200))
        elif kind == "bear":
            d.ellipse([x + dx - 17, y - 152, x + dx + 17, y - 118], fill=body, outline=LINE, width=3)
            d.ellipse([x + dx - 8, y - 144, x + dx + 8, y - 126], fill=(230, 180, 150))
        elif kind == "frog":
            d.ellipse([x + dx - 18, y - 158, x + dx + 18, y - 122], fill=body, outline=LINE, width=3)
        else:  # cat
            d.polygon([(x + dx - 14, y - 125), (x + dx, y - 160), (x + dx + 14, y - 125)],
                      fill=body, outline=LINE)


def _extras(d, cx, cy, kind):
    """Hidung, kumis, gigi, dll. sesuai jenis hewan."""
    if kind == "cat":
        d.polygon([(cx - 5, cy + 4), (cx + 5, cy + 4), (cx, cy + 11)], fill=(255, 120, 150))
        for s in (-1, 1):
            d.line([(cx + s * 22, cy + 6), (cx + s * 50, cy)], fill="black", width=2)
            d.line([(cx + s * 22, cy + 12), (cx + s * 50, cy + 14)], fill="black", width=2)
    elif kind == "bunny":
        d.ellipse([cx - 5, cy + 2, cx + 5, cy + 9], fill=(255, 120, 150))
        d.rectangle([cx - 5, cy + 26, cx + 5, cy + 36], fill="white", outline="black")
    elif kind == "bear":
        d.ellipse([cx - 20, cy + 2, cx + 20, cy + 30], fill=(235, 200, 160), outline=LINE)
        d.ellipse([cx - 6, cy + 5, cx + 6, cy + 13], fill=(60, 40, 30))
    elif kind == "frog":
        for s in (-1, 1):
            d.ellipse([cx + s * 30 - 5, cy + 10, cx + s * 30 + 5, cy + 20], fill=(255, 150, 150))


def _animal(d, scene, x, y, arm_up, swing, lt):
    body = COLORS[scene["color"]]
    kind = scene["character"]
    for dx, s in ((-18, swing), (18, -swing)):
        d.line([(x + dx, y - 20), (x + dx + s, y)], fill=(60, 40, 40), width=8)
    d.ellipse([x - 55, y - 140, x + 55, y - 10], fill=body, outline=LINE, width=3)
    _ears(d, x, y, body, kind)
    ay = y - 70
    d.line([(x - 52, ay), (x - 82, ay + 20 - 40 * max(0, arm_up))], fill=body, width=10)
    d.line([(x + 52, ay), (x + 82, ay + 20)], fill=body, width=10)
    d.ellipse([x - 28, y - 60, x + 28, y - 18], fill=tuple(min(255, c + 40) for c in body))
    _face(d, x, y - 95, scene["emotion"], lt)
    _extras(d, x, y - 95, kind)


# ---------------------------------------------------------------- manusia

def _human(d, scene, x, y, arm_up, swing, lt):
    kind = scene["character"]
    outfit = COLORS[scene["color"]]
    skin = SKINS[scene.get("skin", "tan")]
    hair = HAIRS[scene.get("hair", "black")]
    kid = kind in ("boy", "girl")
    female = kind in ("girl", "woman")
    r = 30 if kid else 26  # anak: kepala lebih besar
    hx, hy = x, y - 138
    pants = (55, 65, 110)
    shoe = (50, 40, 40)

    # rambut panjang (di belakang kepala & badan)
    if female:
        d.rounded_rectangle([hx - r - 5, hy - r, hx + r + 5, hy + r + 30], 18,
                            fill=hair, outline=LINE, width=2)

    # kaki
    hip = y - (45 if female else 55)
    for dx, s in ((-11, swing), (11, -swing)):
        fx = x + dx + s
        d.line([(x + dx, hip), (fx, y - 8)], fill=skin if female else pants, width=11)
        d.ellipse([fx - 12, y - 10, fx + 12, y + 3], fill=shoe)

    # badan
    if female:  # gaun
        d.polygon([(x - 26, y - 112), (x + 26, y - 112), (x + 42, y - 42), (x - 42, y - 42)],
                  fill=outfit, outline=LINE)
    else:
        d.rounded_rectangle([x - 27, y - 112, x + 27, y - 52], 10, fill=outfit, outline=LINE, width=2)

    # lengan + tangan
    lh = (x - 42 - swing, y - 62)
    rh = (x + 42 + swing, y - 62)
    if scene["action"] == "wave":
        rh = (x + 48 + 10 * arm_up, y - 142)
    for (sx, hand) in ((x - 26, lh), (x + 26, rh)):
        d.line([(sx, y - 104), hand], fill=outfit, width=11)
        d.ellipse([hand[0] - 7, hand[1] - 7, hand[0] + 7, hand[1] + 7], fill=skin, outline=LINE)

    # leher, kepala, telinga
    d.rectangle([x - 6, y - 118, x + 6, y - 106], fill=skin)
    for s in (-1, 1):
        d.ellipse([hx + s * r - 5, hy - 3, hx + s * r + 5, hy + 9], fill=skin, outline=LINE)
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=skin, outline=LINE, width=2)

    # pipi merona
    for s in (-1, 1):
        d.ellipse([hx + s * 18 - 6, hy + 8, hx + s * 18 + 6, hy + 17], fill=(255, 130, 130, 110))

    # rambut atas (poni)
    start, end = (192, 348) if female else (200, 340)
    d.chord([hx - r - 2, hy - r - 3, hx + r + 2, hy + r + 1], start, end, fill=hair, outline=LINE, width=2)
    if kind == "girl":  # pita
        d.ellipse([hx + r - 16, hy - r - 6, hx + r + 4, hy - r + 8], fill=(255, 100, 150), outline=LINE)
    elif kind == "woman":  # sanggul
        d.ellipse([hx - 11, hy - r - 16, hx + 11, hy - r + 3], fill=hair, outline=LINE, width=2)

    fy = hy + 5
    _face(d, hx, fy, scene["emotion"], lt, s=0.75)

    if kind == "man":  # kacamata
        for s in (-1, 1):
            cx = hx + s * 12
            d.ellipse([cx - 9, fy - 15, cx + 9, fy + 3], outline=LINE, width=2)
        d.line([(hx - 3, fy - 7), (hx + 3, fy - 7)], fill=LINE, width=2)


# ---------------------------------------------------------------- karakter

def _character(d, scene, lt):
    x, y, arm_up, swing = _motion(scene, lt)
    shadow_w = 55 - (GROUND_Y - y) * 0.25
    d.ellipse([x - shadow_w, GROUND_Y - 6, x + shadow_w, GROUND_Y + 10], fill=(0, 0, 0, 70))
    if scene.get("character") in HUMANS:
        _human(d, scene, x, y, arm_up, swing, lt)
    else:
        _animal(d, scene, x, y, arm_up, swing, lt)


def _caption(scene: dict) -> str:
    text = scene["narration"]
    if scene.get("dialog"):
        text += f' - "{scene["dialog"]}"'
    return text


def _subtitle(img: Image.Image, text: str) -> Image.Image:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    lines = textwrap.wrap(text, 46)[:4]
    h = 12 + 26 * len(lines)
    d.rectangle([0, H - h, W, H], fill=(0, 0, 0, 150))
    for i, line in enumerate(lines):
        tw = d.textlength(line, font=FONT)
        d.text(((W - tw) / 2, H - h + 8 + 26 * i), line, font=FONT, fill="white")
    return Image.alpha_composite(img, overlay)


def make_frame_factory(scenes):
    n = len(scenes)

    def make_frame(t):
        i = min(int(t // SCENE_SEC), n - 1)
        lt = t - i * SCENE_SEC
        scene = scenes[i]
        img = Image.new("RGBA", (W, H))
        d = ImageDraw.Draw(img, "RGBA")
        _background(d, scene["theme"], t)
        _character(d, scene, lt)
        img = _subtitle(img, _caption(scene))
        # fade in/out tiap adegan
        fade = min(1.0, lt / 0.4, (SCENE_SEC - lt) / 0.4)
        arr = np.array(img.convert("RGB"), dtype=np.float32)
        return (arr * max(0.0, fade)).astype(np.uint8)

    return make_frame


# ---------------------------------------------------------------- suara

def _tts(text: str, path: str, profile: tuple):
    """Suara neural Microsoft Edge (gratis). Kalau gagal, pakai gTTS."""
    voice, pitch, rate = profile
    try:
        import asyncio

        import edge_tts

        asyncio.run(edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(path))
        if os.path.getsize(path) > 0:
            return
    except Exception:
        log.warning("edge-tts gagal, pakai gTTS", exc_info=True)
    from gtts import gTTS

    gTTS(text=text, lang=os.getenv("TTS_LANG", "id")).save(path)


def _build_audio(scenes, tmpdir):
    """Narasi per adegan. Return None kalau gagal (video tetap dibuat tanpa suara)."""
    try:
        from moviepy.editor import AudioFileClip, CompositeAudioClip

        clips = []
        for i, s in enumerate(scenes):
            start = i * SCENE_SEC + 0.3
            end = (i + 1) * SCENE_SEC - 0.3
            # 1) narator membacakan cerita
            p1 = os.path.join(tmpdir, f"narasi_{i}.mp3")
            _tts(s["narration"], p1, NARRATOR)
            c1 = AudioFileClip(p1)
            c1 = c1.subclip(0, min(c1.duration, end - start))
            clips.append(c1.set_start(start))
            # 2) tokoh mengucapkan dialog dengan suaranya sendiri
            dialog = (s.get("dialog") or "").strip()
            t2 = start + c1.duration + 0.3
            if dialog and t2 < end - 0.8:
                p2 = os.path.join(tmpdir, f"dialog_{i}.mp3")
                _tts(dialog, p2, voice_for(s))
                c2 = AudioFileClip(p2)
                c2 = c2.subclip(0, min(c2.duration, end - t2))
                clips.append(c2.set_start(t2))
        return CompositeAudioClip(clips).set_duration(len(scenes) * SCENE_SEC)
    except Exception:
        log.exception("Narasi suara gagal dibuat, lanjut tanpa audio")
        return None


def render_video(scenes: list[dict], out_path: str, tmpdir: str) -> str:
    from moviepy.editor import VideoClip

    duration = len(scenes) * SCENE_SEC
    clip = VideoClip(make_frame_factory(scenes), duration=duration)
    audio = _build_audio(scenes, tmpdir)
    if audio is not None:
        clip = clip.set_audio(audio)
    clip.write_videofile(
        out_path,
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        preset="ultrafast",
        ffmpeg_params=["-pix_fmt", "yuv420p"],  # kompatibel dengan Telegram
        logger=None,
    )
    return out_path
