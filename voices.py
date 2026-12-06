"""Profil suara per karakter (edge-tts).

edge-tts hanya punya 2 suara Indonesia (Ardi = pria, Gadis = wanita), jadi variasi
usia/jenis karakter dibuat lewat pitch (Hz) dan kecepatan (%).
"""
import os

ARDI = "id-ID-ArdiNeural"
GADIS = "id-ID-GadisNeural"

# karakter: (suara, pitch Hz, kecepatan %)
PROFILES = {
    "boy": (ARDI, 45, 8),      # anak laki-laki: tinggi & lincah
    "girl": (GADIS, 35, 8),    # anak perempuan: tinggi & ceria
    "man": (ARDI, 0, 0),
    "woman": (GADIS, 0, 0),
    "cat": (GADIS, 40, 10),
    "bunny": (GADIS, 50, 12),
    "bear": (ARDI, -25, -8),   # berat & lambat
    "frog": (ARDI, 20, 5),
}

# Narator selalu sama di semua adegan
NARRATOR = (
    os.getenv("NARRATOR_VOICE", ARDI),
    "-15Hz",
    "-5%",
)


def voice_for(scene: dict) -> tuple[str, str, str]:
    """Return (suara, pitch, rate) untuk dialog tokoh pada adegan ini."""
    kind = scene.get("character", "woman")
    voice, pitch, rate = PROFILES.get(kind, PROFILES["woman"])
    if kind in ("man", "woman") and scene.get("age") == "elder":
        pitch -= 20  # lansia: lebih berat & pelan
        rate -= 12
    return voice, f"{pitch:+d}Hz", f"{rate:+d}%"
