"""
Kerangka import data massal (Excel / Word / CSV) dengan mode "cek dulu".

Setiap jenis import adalah subclass `Impor` (lihat apps/*/impor.py) yang mendefinisikan
kolom, data acuan untuk petunjuk, dan cara memproses satu baris. Semua baris diproses dalam
satu transaksi; pada mode uji, transaksi dibatalkan sehingga tidak ada yang tersimpan.
"""
from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from .tabel import baca_tabel, buat_docx, buat_xlsx, normalisasi_judul


class BarisGalat(Exception):
    """Baris tidak bisa diimpor; pesan ditampilkan apa adanya."""


class BarisDilewati(Exception):
    """Baris sah tetapi tidak perlu disimpan (mis. data dobel)."""


@dataclass
class Kolom:
    kunci: str
    judul: str
    wajib: bool = False
    teks: bool = False  # simpan sebagai teks di Excel (no. WA, NISN, NIK)
    contoh: str = ""
    alias: tuple = ()

    @property
    def judul_template(self):
        return self.judul + ("*" if self.wajib else "")


@dataclass
class Konteks:
    sekolah: object
    periode: object
    user: object
    opsi: dict = field(default_factory=dict)


@dataclass
class HasilImpor:
    uji: bool = False
    dibuat: int = 0
    diperbarui: int = 0
    duplikat: list = field(default_factory=list)  # [(baris, keterangan)]
    galat: list = field(default_factory=list)  # [(baris, pesan)]
    catatan: list = field(default_factory=list)  # [(baris, pesan)] mis. sandi awal akun

    @property
    def total_baris(self):
        return self.dibuat + self.diperbarui + len(self.duplikat) + len(self.galat)


class Impor:
    kode = ""
    judul = ""
    keterangan = ""
    nama_sheet = "Data"
    izin = ()
    butuh_periode = True
    kolom: list = []
    petunjuk: list = []
    bisa_perbarui = False  # baris yang sudah ada diperbarui, bukan dilewati

    # ---- dapat diganti subclass
    def acuan(self, ktx):
        """[(judul bagian, [[nilai, keterangan], ...])] untuk sheet Petunjuk."""
        return []

    def form_opsi(self, ktx):
        """Field tambahan (django.forms.Field) yang berlaku untuk semua baris, mis. sumber kolektif."""
        return {}

    def siapkan(self, ktx):
        return {}

    def proses(self, nilai, ktx, st, no_baris, hasil):
        """Simpan satu baris. Kembalikan "dibuat"/"diperbarui"; lempar BarisGalat/BarisDilewati."""
        raise NotImplementedError

    # ---- template
    def semua_petunjuk(self):
        wajib = ", ".join(k.judul for k in self.kolom if k.wajib)
        return [
            f"Isi data mulai baris ke-2. Kolom wajib (bertanda *): {wajib}.",
            "Judul kolom jangan diubah. Kolom boleh ditukar urutannya; kolom yang tidak dipakai boleh dihapus.",
            "Bisa diisi di Excel, Word (tabel), atau CSV. Data acuan (kode) ada di bawah / sheet Petunjuk.",
            *self.petunjuk,
        ]

    def template_xlsx(self, ktx):
        contoh = [[k.contoh for k in self.kolom]] if any(k.contoh for k in self.kolom) else []
        return buat_xlsx(self.nama_sheet, [k.judul_template for k in self.kolom], self.semua_petunjuk(),
                         self.acuan(ktx), [i for i, k in enumerate(self.kolom) if k.teks], contoh)

    def template_docx(self, ktx):
        petunjuk = self.semua_petunjuk() + ["Contoh baris pertama boleh dihapus."]
        for judul, baris in self.acuan(ktx):
            petunjuk.append(f"{judul}: " + "; ".join(" = ".join(str(x) for x in b if x) for b in baris))
        contoh = [[k.contoh for k in self.kolom]] if any(k.contoh for k in self.kolom) else []
        return buat_docx(f"Template import {self.judul}", [k.judul_template for k in self.kolom], petunjuk,
                         contoh=contoh)

    # ---- eksekusi
    def petakan_kolom(self, header):
        peta = {}
        for k in self.kolom:
            nama = {normalisasi_judul(k.judul), normalisasi_judul(k.kunci).replace("_", " "),
                    *(normalisasi_judul(a) for a in k.alias)}
            for i, h in enumerate(header):
                if normalisasi_judul(h) in nama:
                    peta[k.kunci] = i
                    break
        kurang = [k.judul for k in self.kolom if k.wajib and k.kunci not in peta]
        if kurang:
            raise ValidationError("Kolom wajib tidak ditemukan: " + ", ".join(kurang)
                                  + ". Gunakan template dari halaman ini (judul kolom harus sama).")
        return peta

    def jalankan(self, berkas, ktx, uji=False):
        baris_semua = baca_tabel(berkas, self.nama_sheet)
        # judul kolom = baris pertama yang memuat salah satu judul wajib (Word bisa diawali judul dokumen)
        wajib = {normalisasi_judul(k.judul) for k in self.kolom if k.wajib}
        awal = next((i for i, b in enumerate(baris_semua[:10]) if wajib & {normalisasi_judul(x) for x in b}), 0)
        peta = self.petakan_kolom(baris_semua[awal])
        hasil = HasilImpor(uji=uji)
        with transaction.atomic():
            st = self.siapkan(ktx)
            for no_baris, baris in enumerate(baris_semua[awal + 1:], start=awal + 2):
                nilai = {k: (baris[i] if i < len(baris) else "") for k, i in peta.items()}
                if not any(nilai.values()):
                    continue
                kosong = [k.judul.lower() for k in self.kolom if k.wajib and not nilai.get(k.kunci)]
                if kosong:
                    hasil.galat.append((no_baris, "wajib diisi: " + ", ".join(kosong)))
                    continue
                try:
                    with transaction.atomic():
                        aksi = self.proses(nilai, ktx, st, no_baris, hasil)
                except BarisGalat as e:
                    hasil.galat.append((no_baris, str(e)))
                    continue
                except BarisDilewati as e:
                    hasil.duplikat.append((no_baris, str(e)))
                    continue
                except (ValidationError, IntegrityError) as e:
                    pesan = "; ".join(e.messages) if isinstance(e, ValidationError) else "data bentrok dengan yang sudah ada"
                    hasil.galat.append((no_baris, pesan))
                    continue
                if aksi == "diperbarui":
                    hasil.diperbarui += 1
                else:
                    hasil.dibuat += 1
            if uji:
                transaction.set_rollback(True)
        return hasil


def daftar_impor():
    """Semua jenis import, urut sesuai tampilan di Pusat Import."""
    from apps.akun.impor import ImporTim
    from apps.calon.impor import ImporCalon
    from apps.pendaftaran.impor import ImporPendaftaranKolektif
    from apps.promosi.impor import ImporSekolahAsal
    from apps.referensi.impor import ImporPerekrut
    from apps.sekolah.impor import ImporJurusan

    return [ImporPendaftaranKolektif(), ImporCalon(), ImporSekolahAsal(), ImporPerekrut(), ImporJurusan(), ImporTim()]


def cari_impor(kode):
    return next((i for i in daftar_impor() if i.kode == kode), None)


# ---- bantuan untuk subclass

def ya(nilai):
    return (nilai or "").strip().lower() in ("ya", "y", "yes", "setuju", "1", "true", "v", "✓")


def jenis_kelamin(nilai):
    v = (nilai or "").strip().upper()
    if v in ("L", "LAKI-LAKI", "LAKI LAKI", "PUTRA", "LK"):
        return "L"
    if v in ("P", "PEREMPUAN", "PUTRI", "PR", "WANITA"):
        return "P"
    raise BarisGalat("jenis kelamin harus L atau P")


def tanggal(nilai, judul="tanggal"):
    import datetime

    v = (nilai or "").strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return datetime.datetime.strptime(v, fmt).date()
        except ValueError:
            continue
    bulan = {"januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6, "juli": 7, "agustus": 8,
             "september": 9, "oktober": 10, "november": 11, "desember": 12}
    bagian = v.lower().split()
    if len(bagian) == 3 and bagian[1] in bulan and bagian[0].isdigit() and bagian[2].isdigit():
        try:
            return datetime.date(int(bagian[2]), bulan[bagian[1]], int(bagian[0]))
        except ValueError:
            pass
    raise BarisGalat(f"{judul} tidak dikenali ({v}); tulis seperti 25/07/2012")


def angka(nilai, judul="angka", default=None):
    v = (nilai or "").replace("Rp", "").replace(".", "").replace(",", "").replace(" ", "")
    if not v:
        if default is not None:
            return default
        raise BarisGalat(f"{judul} wajib diisi")
    if not v.isdigit():
        raise BarisGalat(f"{judul} harus berupa angka ({nilai})")
    return int(v)
