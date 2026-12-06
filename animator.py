"""Render animasi kartun 2D (Pillow + MoviePy) dari naskah adegan."""
import logging
import math
import os
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from story import COLORS

log = logging.getLogger("animator")

W, H = 640, 360
FPS = 12
SCENE_SEC = 10
GROUND_Y = 270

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


def _face(d, cx, cy, emotion, t):
    blink = (t % 3.0) < 0.12
    for ex in (-16, 16):
        if blink:
            d.line([(cx + ex - 7, cy - 8), (cx + ex + 7, cy - 8)], fill="black", width=3)
        else:
            r = 11 if emotion == "surprised" else 9
            d.ellipse([cx + ex - r, cy - 8 - r, cx + ex + r, cy - 8 + r], fill="white", outline="black")
            d.ellipse([cx + ex - 4, cy - 12, cx + ex + 4, cy - 4], fill="black")
    if emotion == "happy":
        d.arc([cx - 18, cy + 2, cx + 18, cy + 28], 10, 170, fill="black", width=3)
    elif emotion == "sad":
        d.arc([cx - 14, cy + 14, cx + 14, cy + 34], 190, 350, fill="black", width=3)
        d.ellipse([cx + 20, cy + 2, cx + 26, cy + 14], fill=(100, 180, 255))
    elif emotion == "surprised":
        d.ellipse([cx - 8, cy + 10, cx + 8, cy + 30], fill="black")
    else:  # angry
        d.line([(cx - 26, cy - 24), (cx - 8, cy - 16)], fill="black", width=4)
        d.line([(cx + 26, cy - 24), (cx + 8, cy - 16)], fill="black", width=4)
        d.line([(cx - 12, cy + 18), (cx + 12, cy + 18)], fill="black", width=3)


def _character(d, scene, lt):
    body = COLORS[scene["color"]]
    action, emotion = scene["action"], scene["emotion"]
    x, y = W / 2, GROUND_Y
    arm_up = 0.0

    if action == "walk":
        x = _lerp(110, W - 110, lt / SCENE_SEC)
        y -= abs(math.sin(lt * 6)) * 8
    elif action == "jump":
        y -= abs(math.sin(math.pi * lt * 0.9)) * 70
    elif action == "wave":
        arm_up = math.sin(lt * 8)
    else:
        y -= math.sin(lt * 2) * 3  # napas

    # bayangan
    shadow_w = 55 - (GROUND_Y - y) * 0.25
    d.ellipse([x - shadow_w, GROUND_Y - 6, x + shadow_w, GROUND_Y + 10], fill=(0, 0, 0, 70))
    # kaki
    swing = math.sin(lt * 8) * 8 if action == "walk" else 0
    for dx, s in ((-18, swing), (18, -swing)):
        d.line([(x + dx, y - 20), (x + dx + s, y)], fill=(60, 40, 40), width=8)
    # badan + kepala (blob besar)
    d.ellipse([x - 55, y - 140, x + 55, y - 10], fill=body, outline=(40, 40, 40), width=3)
    # telinga
    for dx in (-38, 38):
        d.polygon([(x + dx - 14, y - 125), (x + dx, y - 160), (x + dx + 14, y - 125)],
                  fill=body, outline=(40, 40, 40))
    # lengan
    ay = y - 70
    d.line([(x - 52, ay), (x - 82, ay + 20 - 40 * max(0, arm_up))], fill=body, width=10)
    d.line([(x + 52, ay), (x + 82, ay + 20)], fill=body, width=10)
    # perut
    d.ellipse([x - 28, y - 60, x + 28, y - 18], fill=tuple(min(255, c + 40) for c in body))
    _face(d, x, y - 95, emotion, lt)


def _subtitle(img: Image.Image, text: str) -> Image.Image:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    lines = textwrap.wrap(text, 46)[:3]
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
        img = _subtitle(img, scene["narration"])
        # fade in/out tiap adegan
        fade = min(1.0, lt / 0.4, (SCENE_SEC - lt) / 0.4)
        arr = np.array(img.convert("RGB"), dtype=np.float32)
        return (arr * max(0.0, fade)).astype(np.uint8)

    return make_frame


def _build_audio(scenes, tmpdir):
    """Narasi per adegan via gTTS. Return None kalau gagal (video tetap dibuat tanpa suara)."""
    try:
        from gtts import gTTS
        from moviepy.editor import AudioFileClip, CompositeAudioClip

        lang = os.getenv("TTS_LANG", "id")
        clips = []
        for i, s in enumerate(scenes):
            path = os.path.join(tmpdir, f"narasi_{i}.mp3")
            gTTS(text=s["narration"], lang=lang).save(path)
            c = AudioFileClip(path)
            if c.duration > SCENE_SEC - 0.5:
                c = c.subclip(0, SCENE_SEC - 0.5)
            clips.append(c.set_start(i * SCENE_SEC + 0.3))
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
