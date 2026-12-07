"""Pengisi suara untuk 20 karakter (characters.py) + narator.

Microsoft Edge TTS hanya punya 2 suara bahasa Indonesia:
  - id-ID-ArdiNeural  (pria)
  - id-ID-GadisNeural (wanita)
Supaya tiap karakter terdengar berbeda, setiap karakter diberi kombinasi
nada (pitch, Hz), kecepatan (rate, %), dan volume (%) sendiri-sendiri.

Format profil: (suara, pitch_Hz, rate_persen, volume_persen, gaya)
"""

import asyncio
from pathlib import Path

import edge_tts

PRIA = "id-ID-ArdiNeural"
WANITA = "id-ID-GadisNeural"

VOICES = {
    1: (PRIA, 8, 8, 0, "remaja pria, nada agak tinggi, bersemangat"),
    2: (WANITA, 6, 4, 0, "remaja wanita, jernih, cerdas"),
    3: (PRIA, -4, 0, 10, "pria dewasa, santai, lantang"),
    4: (WANITA, -4, -4, 0, "wanita dewasa, tenang, menenangkan"),
    5: (PRIA, -20, -22, 0, "kakek, berat dan pelan"),
    6: (WANITA, -12, -12, 5, "ibu tua, hangat, cerewet"),
    7: (PRIA, 0, -6, -5, "pria muda, datar, agak mengantuk"),
    8: (WANITA, 10, 10, 0, "gadis kuliahan, ceria, cepat"),
    9: (PRIA, -16, -8, 15, "nakhoda, berat dan berwibawa"),
    10: (WANITA, 0, 12, 5, "jurnalis, tegas, cepat"),
    11: (PRIA, 30, 14, 0, "anak laki-laki, tinggi dan lincah"),
    12: (WANITA, 28, 6, 0, "anak perempuan, tinggi dan manis"),
    13: (PRIA, -8, 6, 12, "koki, bersemangat dan lantang"),
    14: (WANITA, -6, -10, 0, "penari, anggun dan lembut"),
    15: (PRIA, 4, 16, 5, "atlet muda, cepat dan energik"),
    16: (WANITA, 2, -2, -5, "barista, ramah dan pelan"),
    17: (PRIA, -14, -16, 0, "haji sepuh, bijak dan tenang"),
    18: (PRIA, -24, -12, 5, "detektif, rendah dan dingin"),
    19: (WANITA, -8, 4, 0, "arsitek, mantap dan hangat"),
    20: (WANITA, -20, -26, 0, "nenek, lembut dan sangat pelan"),
}

# suara narator (dipakai saat tidak ada karakter yang berbicara)
NARATOR = (PRIA, -2, -4, 0, "narator, netral dan jelas")


def voice_style(character_id) -> str:
    """Deskripsi singkat gaya suara karakter (untuk ditampilkan di bot)."""
    return VOICES.get(character_id, NARATOR)[4]


def _fmt(value: int, unit: str) -> str:
    return f"{value:+d}{unit}"


async def _synth(text: str, profile: tuple, path: Path) -> None:
    voice, pitch, rate, volume, _ = profile
    comm = edge_tts.Communicate(
        text,
        voice,
        rate=_fmt(rate, "%"),
        pitch=_fmt(pitch, "Hz"),
        volume=_fmt(volume, "%"),
    )
    await comm.save(str(path))


def synthesize(text: str, character_id, path) -> None:
    """Buat file suara MP3 untuk satu karakter (None = narator)."""
    profile = VOICES.get(character_id, NARATOR)
    asyncio.run(_synth(text, profile, Path(path)))


if __name__ == "__main__":
    assert len(VOICES) == 20
    for cid in sorted(VOICES):
        print(cid, voice_style(cid))
