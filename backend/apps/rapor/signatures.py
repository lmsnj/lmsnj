"""Tanda tangan & stempel digital di dokumen cetak (RPT-K01..K03).

- Gambar diunggah admin di Pengaturan > Tanda Tangan & Stempel, diolah di server: dicek isinya, latar putih hasil
  pindai bisa dibuat transparan, tepi kosong dipotong, diperkecil, disimpan PNG.
- Saat cetak versi resmi, setiap penanda tangan di data cetak (bentuk {name, id_text}) yang namanya cocok dengan
  gambar tanda tangan aktif diberi `signature` (data URI), dan data cetak diberi `stamp` bila stempel aktif.
  Gambar ikut sebagai data URI agar halaman cetak (termasuk Rapor Saya siswa) tidak perlu memanggil API lain.
- Ditempel SETELAH kode verifikasi dibuat, jadi sidik dokumen & kode QR lama tidak berubah karena tanda tangan.
- Versi murni (dokumen internal) tidak pernah diberi tanda tangan & stempel.
"""

import base64
import io

from django.core.files.base import ContentFile
from rest_framework.exceptions import ValidationError

from apps.common.images import image_error

from .models import SignatureImage, SignatureKind

MAX_SIZE = {SignatureKind.SIGNATURE: (900, 400), SignatureKind.STAMP: (600, 600)}
WHITE_LEVEL = 225  # piksel lebih terang dari ini (semua kanal) dianggap latar kertas


def name_key(name):
    return " ".join((name or "").split()).casefold()


def process(upload, remove_background=True, kind=SignatureKind.SIGNATURE):
    """File upload -> ContentFile PNG yang sudah dirapikan. ValidationError berbahasa Indonesia bila tidak valid."""
    from PIL import Image, UnidentifiedImageError

    data = upload.read()
    error = image_error(upload.name, data)
    if error:
        raise ValidationError({"image": error})
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError):
        raise ValidationError({"image": "Gambar tidak dapat dibaca."})
    image = image.convert("RGBA")
    image.thumbnail((1800, 1800))  # perkecil dulu agar penghapusan latar per piksel tetap cepat
    if remove_background:
        pixels = [
            (r, g, b, 0) if r > WHITE_LEVEL and g > WHITE_LEVEL and b > WHITE_LEVEL else (r, g, b, a)
            for r, g, b, a in image.getdata()
        ]
        image.putdata(pixels)
    box = image.getchannel("A").getbbox()
    if box is None:
        raise ValidationError(
            {"image": "Gambar kosong setelah latar putih dihapus. Coba tanpa menghapus latar."}
        )
    image = image.crop(box)
    image.thumbnail(MAX_SIZE[kind])
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return ContentFile(out.getvalue(), name="tanda-tangan.png")


def data_uri(item):
    with item.image.open("rb") as file:
        return "data:image/png;base64," + base64.b64encode(file.read()).decode("ascii")


def _people(node):
    """Semua dict penanda tangan ({name, id_text}) di data cetak."""
    if isinstance(node, dict):
        if "name" in node and "id_text" in node:
            yield node
        for value in node.values():
            yield from _people(value)
    elif isinstance(node, list):
        for value in node:
            yield from _people(value)


def attach(payload, school):
    """Tempel gambar tanda tangan & stempel aktif ke data cetak versi resmi. Mengubah dan mengembalikan `payload`."""
    if payload.get("version") == "murni":
        return payload
    items = list(SignatureImage.objects.filter(school=school, is_active=True))
    if not items:
        return payload
    cache = {}

    def uri(item):
        if item.id not in cache:
            try:
                cache[item.id] = data_uri(item)
            except OSError:  # file hilang dari disk: dokumen tetap tercetak tanpa gambar
                cache[item.id] = None
        return cache[item.id]

    signatures = {name_key(i.name): i for i in items if i.kind == SignatureKind.SIGNATURE}
    for person in _people(payload):
        found = signatures.get(name_key(person.get("name")))
        if found and uri(found):
            person["signature"] = uri(found)
    stamp = next((i for i in items if i.kind == SignatureKind.STAMP), None)
    if stamp and uri(stamp):
        payload["stamp"] = uri(stamp)
    return payload
