"""20 karakter manusia orisinal untuk bot film animasi.

Tiap karakter punya:
  - nama, usia, peran, kepribadian (untuk naskah, bahasa Indonesia)
  - visual (deskripsi tampilan, bahasa Inggris, untuk prompt gambar agar
    wajah/pakaian tetap konsisten antar adegan)
"""

import random

CHARACTERS = [
    {
        "id": 1, "nama": "Raka Pratama", "usia": 17, "peran": "Pelajar SMA",
        "kepribadian": "Pemberani, penasaran, suka menolong teman.",
        "visual": "17-year-old Indonesian boy, messy short black hair, round glasses, white school shirt, grey pants, red backpack",
    },
    {
        "id": 2, "nama": "Sinta Maharani", "usia": 16, "peran": "Pelajar dan juara lomba sains",
        "kepribadian": "Cerdas, teliti, sedikit pemalu tapi gigih.",
        "visual": "16-year-old Indonesian girl, long straight black hair with a yellow hair clip, white school blouse, navy skirt, holding a notebook",
    },
    {
        "id": 3, "nama": "Bima Santoso", "usia": 28, "peran": "Montir bengkel motor",
        "kepribadian": "Humoris, pekerja keras, setia kawan.",
        "visual": "28-year-old Indonesian man, short curly hair, stubble beard, grease-stained orange coverall, wrench in hand",
    },
    {
        "id": 4, "nama": "Laras Wulandari", "usia": 34, "peran": "Dokter puskesmas desa",
        "kepribadian": "Tenang, penyayang, tegas saat darurat.",
        "visual": "34-year-old Indonesian woman, shoulder-length black hair tied back, white doctor coat, stethoscope around neck, warm smile",
    },
    {
        "id": 5, "nama": "Pak Darmo", "usia": 67, "peran": "Petani padi",
        "kepribadian": "Bijak, sabar, suka bercerita tentang masa lalu.",
        "visual": "67-year-old Indonesian elderly man, grey hair, deep smile wrinkles, brown farmer shirt, straw conical hat, rolled-up trousers",
    },
    {
        "id": 6, "nama": "Bu Ningsih", "usia": 60, "peran": "Penjual jamu keliling",
        "kepribadian": "Ramah, cerewet, tahu semua gosip kampung.",
        "visual": "60-year-old Indonesian woman, grey hair in a bun, floral kebaya, batik wrap skirt, carrying a bamboo basket of jamu bottles",
    },
    {
        "id": 7, "nama": "Dimas Aryaguna", "usia": 25, "peran": "Programmer startup",
        "kepribadian": "Introvert, jenaka, kecanduan kopi.",
        "visual": "25-year-old Indonesian man, tousled hair, black hoodie, headphones around neck, tired eyes, holding a coffee cup",
    },
    {
        "id": 8, "nama": "Putri Anjani", "usia": 22, "peran": "Mahasiswi desain grafis",
        "kepribadian": "Kreatif, ceria, sering lupa waktu.",
        "visual": "22-year-old Indonesian woman, short bob hair dyed dark brown, denim jacket with pins, tote bag, sketchbook under arm",
    },
    {
        "id": 9, "nama": "Kapten Surya", "usia": 45, "peran": "Nakhoda kapal nelayan",
        "kepribadian": "Berwibawa, pemberani, melindungi anak buahnya.",
        "visual": "45-year-old Indonesian man, tanned skin, broad shoulders, navy captain cap, weathered blue jacket, short grey-flecked beard",
    },
    {
        "id": 10, "nama": "Maya Kusuma", "usia": 30, "peran": "Jurnalis investigasi",
        "kepribadian": "Berani, gigih, tak mudah menyerah.",
        "visual": "30-year-old Indonesian woman, wavy shoulder-length hair, beige trench coat, press badge, camera hanging on neck",
    },
    {
        "id": 11, "nama": "Jaka Mulyadi", "usia": 9, "peran": "Anak penjual koran",
        "kepribadian": "Lincah, optimis, bermimpi jadi pilot.",
        "visual": "9-year-old Indonesian boy, buzz-cut hair, oversized yellow t-shirt, shorts, flip-flops, holding a stack of newspapers",
    },
    {
        "id": 12, "nama": "Dewi Kirana", "usia": 8, "peran": "Anak pecinta kucing",
        "kepribadian": "Polos, penyayang binatang, suka bernyanyi.",
        "visual": "8-year-old Indonesian girl, two braids with pink ribbons, light green dress, carrying a small orange kitten",
    },
    {
        "id": 13, "nama": "Chef Hendra", "usia": 40, "peran": "Koki restoran nusantara",
        "kepribadian": "Perfeksionis, hangat, bangga pada masakan daerah.",
        "visual": "40-year-old Indonesian man, round face, small moustache, white chef jacket, tall white chef hat, holding a wooden spoon",
    },
    {
        "id": 14, "nama": "Ayu Pertiwi", "usia": 27, "peran": "Guru tari tradisional",
        "kepribadian": "Anggun, disiplin, cinta budaya.",
        "visual": "27-year-old Indonesian woman, hair in an elegant bun with jasmine flowers, red and gold traditional dance costume, graceful pose",
    },
    {
        "id": 15, "nama": "Gilang Ramadhan", "usia": 21, "peran": "Atlet sepak bola muda",
        "kepribadian": "Kompetitif, rendah hati, pantang menyerah.",
        "visual": "21-year-old Indonesian man, athletic build, short spiky black hair, red football jersey number 10, shorts, football socks",
    },
    {
        "id": 16, "nama": "Nadia Salsabila", "usia": 24, "peran": "Barista kedai kopi",
        "kepribadian": "Ramah, peka, pendengar yang baik.",
        "visual": "24-year-old Indonesian woman wearing a hijab in dusty pink, brown apron over white shirt, holding a latte cup",
    },
    {
        "id": 17, "nama": "Pak Haji Rahmat", "usia": 58, "peran": "Pemilik toko kelontong",
        "kepribadian": "Dermawan, jujur, suka menasihati.",
        "visual": "58-year-old Indonesian man, white peci cap, grey beard, white koko shirt, sarong, kind eyes",
    },
    {
        "id": 18, "nama": "Inspektur Wibisono", "usia": 50, "peran": "Detektif polisi",
        "kepribadian": "Tajam, skeptis, dingin di luar namun peduli.",
        "visual": "50-year-old Indonesian man, slicked-back greying hair, dark suit, loosened tie, magnifying glass in hand, serious expression",
    },
    {
        "id": 19, "nama": "Tania Oktaviani", "usia": 35, "peran": "Arsitek dan ibu tunggal",
        "kepribadian": "Mandiri, perencana ulung, penuh kasih.",
        "visual": "35-year-old Indonesian woman, hair in a ponytail, round tortoiseshell glasses, olive blazer, rolled blueprints under arm",
    },
    {
        "id": 20, "nama": "Eyang Sumirah", "usia": 78, "peran": "Pendongeng dan nenek kampung",
        "kepribadian": "Lembut, penuh kearifan, humor tipis.",
        "visual": "78-year-old Indonesian elderly woman, white hair in a neat bun, purple kebaya, batik skirt, wooden walking stick, gentle smile",
    },
]


def list_characters() -> str:
    """Daftar singkat semua karakter (untuk balasan bot)."""
    return "\n".join(
        f"{c['id']}. {c['nama']} ({c['usia']} th) - {c['peran']}" for c in CHARACTERS
    )


def get_character(key) -> dict | None:
    """Cari karakter berdasarkan nomor (1-20) atau sebagian nama."""
    if isinstance(key, int) or str(key).isdigit():
        n = int(key)
        return next((c for c in CHARACTERS if c["id"] == n), None)
    key = str(key).lower()
    return next((c for c in CHARACTERS if key in c["nama"].lower()), None)


def random_characters(n: int = 2) -> list[dict]:
    return random.sample(CHARACTERS, k=min(n, len(CHARACTERS)))


def cast_for_prompt(chars: list[dict]) -> str:
    """Teks pemeran yang disisipkan ke prompt naskah agar tokoh konsisten."""
    lines = []
    for c in chars:
        lines.append(
            f"- {c['nama']} ({c['peran']}): {c['kepribadian']} "
            f"Tampilan: {c['visual']}."
        )
    return "\n".join(lines)


if __name__ == "__main__":
    assert len(CHARACTERS) == 20
    print(list_characters())
