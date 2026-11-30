import datetime
import re

from django import forms
from django.utils import timezone

from apps.calon.forms import TEKS_PERSETUJUAN
from apps.core.forms import KELAS_INPUT, DateInput, TailwindFormMixin
from apps.core.utils import normalisasi_wa, validasi_no_wa
from apps.sekolah.models import Jurusan

from .layanan import validasi_berkas
from .models import BerkasPendaftaran, Pendaftaran, StatusPendaftaran


def _validasi_wa_opsional(form, nama):
    no = form.cleaned_data.get(nama, "")
    if no:
        validasi_no_wa(no)
        return normalisasi_wa(no)
    return ""


class LangkahSiswaForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Pendaftaran
        fields = ["nama_lengkap", "jenis_kelamin", "nisn", "nik", "tempat_lahir", "tanggal_lahir", "agama", "anak_ke",
                  "asal_sekolah", "tahun_lulus", "alamat_lengkap", "desa", "kecamatan", "kabupaten"]
        widgets = {
            "tanggal_lahir": DateInput(),
            "nisn": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 10}),
            "nik": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 16}),
            "asal_sekolah": forms.TextInput(attrs={"list": "daftar-sekolah-asal", "autocomplete": "off"}),
            "alamat_lengkap": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["tahun_lulus"].initial = self.fields["tahun_lulus"].initial or timezone.localdate().year + (
            1 if timezone.localdate().month > 6 else 0)

    def clean_nisn(self):
        v = self.cleaned_data.get("nisn", "").strip()
        if v and not re.fullmatch(r"\d{10}", v):
            raise forms.ValidationError("NISN terdiri dari 10 angka.")
        return v

    def clean_nik(self):
        v = self.cleaned_data.get("nik", "").strip()
        if v and not re.fullmatch(r"\d{16}", v):
            raise forms.ValidationError("NIK terdiri dari 16 angka.")
        return v

    def clean_tanggal_lahir(self):
        t = self.cleaned_data["tanggal_lahir"]
        hari_ini = timezone.localdate()
        if not (hari_ini - datetime.timedelta(days=365 * 25) <= t <= hari_ini - datetime.timedelta(days=365 * 10)):
            raise forms.ValidationError("Tanggal lahir tidak wajar. Periksa kembali.")
        return t


class LangkahWaliForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Pendaftaran
        fields = ["nama_ayah", "pekerjaan_ayah", "penghasilan_ayah", "no_wa_ayah",
                  "nama_ibu", "pekerjaan_ibu", "penghasilan_ibu", "no_wa_ibu",
                  "nama_wali", "hubungan_wali", "pekerjaan_wali", "no_wa_wali",
                  "no_wa_utama", "persetujuan_data"]
        widgets = {k: forms.TextInput(attrs={"inputmode": "tel", "placeholder": "0812…"})
                   for k in ("no_wa_ayah", "no_wa_ibu", "no_wa_wali", "no_wa_utama")}

    def __init__(self, *args, sekolah=None, **kwargs):
        super().__init__(*args, **kwargs)
        f = self.fields["persetujuan_data"]
        f.required = True
        f.label = TEKS_PERSETUJUAN.format(sekolah=sekolah.nama) if sekolah else f.label
        f.error_messages["required"] = "Persetujuan orang tua/wali wajib dicentang."
        f.widget.attrs["class"] = "mt-1 h-4 w-4 rounded border-gray-300 text-utama"
        self.fields["no_wa_utama"].help_text = "Nomor yang aktif WhatsApp; semua info pendaftaran dikirim ke sini."

    def clean_no_wa_utama(self):
        no = self.cleaned_data.get("no_wa_utama", "")
        validasi_no_wa(no)
        return normalisasi_wa(no)

    def clean_no_wa_ayah(self):
        return _validasi_wa_opsional(self, "no_wa_ayah")

    def clean_no_wa_ibu(self):
        return _validasi_wa_opsional(self, "no_wa_ibu")

    def clean_no_wa_wali(self):
        return _validasi_wa_opsional(self, "no_wa_wali")

    def clean(self):
        d = super().clean()
        if not (d.get("nama_ayah") or d.get("nama_ibu") or d.get("nama_wali")):
            raise forms.ValidationError("Isi minimal satu nama: ayah, ibu, atau wali.")
        return d


class LangkahJurusanForm(TailwindFormMixin, forms.ModelForm):
    class Meta:
        model = Pendaftaran
        fields = ["jurusan_pilihan_1", "jurusan_pilihan_2", "ukuran_seragam"]

    def __init__(self, *args, sekolah=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Jurusan.objects.for_sekolah(sekolah).filter(is_aktif=True)
        self.fields["jurusan_pilihan_1"].queryset = qs
        self.fields["jurusan_pilihan_1"].required = True
        self.fields["jurusan_pilihan_2"].queryset = qs
        self.fields["jurusan_pilihan_2"].empty_label = "— Tidak memilih —"

    def clean(self):
        d = super().clean()
        if d.get("jurusan_pilihan_1") and d.get("jurusan_pilihan_1") == d.get("jurusan_pilihan_2"):
            self.add_error("jurusan_pilihan_2", "Pilihan 2 harus berbeda dengan pilihan 1.")
        return d


class LangkahBerkasForm(forms.Form):
    """Satu input berkas per jenis; unggah ulang = mengganti berkas lama."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for jenis, label in BerkasPendaftaran.Jenis.choices:
            self.fields[jenis] = forms.FileField(
                label=label, required=False,
                widget=forms.ClearableFileInput(attrs={"accept": ".jpg,.jpeg,.png,.pdf", "class": KELAS_INPUT}),
            )

    def clean(self):
        d = super().clean()
        for jenis, f in d.items():
            if f:
                try:
                    validasi_berkas(f)
                except forms.ValidationError as e:
                    self.add_error(jenis, e)
        return d


class CekStatusForm(forms.Form):
    no_pendaftaran = forms.CharField(label="Nomor pendaftaran", max_length=30,
                                     widget=forms.TextInput(attrs={"placeholder": "SPMB-2027-0001", "class": KELAS_INPUT,
                                                                   "autocomplete": "off"}))
    tanggal_lahir = forms.DateField(label="Tanggal lahir calon murid", widget=DateInput(attrs={"class": KELAS_INPUT}))

    def clean_no_pendaftaran(self):
        return self.cleaned_data["no_pendaftaran"].strip().upper()


# ---------------------------------------------------------------- Panel panitia


class UbahStatusForm(forms.Form):
    status = forms.ChoiceField(label="Ubah status menjadi")
    jurusan_diterima = forms.ModelChoiceField(queryset=Jurusan.objects.none(), required=False,
                                              label="Diterima di jurusan", empty_label="— Pilihan 1 —")
    tgl_daftar_ulang = forms.DateField(required=False, label="Tanggal daftar ulang", widget=DateInput())
    pesan_untuk_pendaftar = forms.CharField(required=False, label="Pesan untuk pendaftar (tampil di cek status)",
                                            widget=forms.Textarea(attrs={"rows": 2}))
    catatan = forms.CharField(required=False, label="Catatan internal", widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, *args, pendaftaran=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].choices = pendaftaran.status_tersedia
        self.fields["jurusan_diterima"].queryset = Jurusan.objects.for_sekolah(pendaftaran.sekolah_id).filter(is_aktif=True)
        self.fields["pesan_untuk_pendaftar"].initial = pendaftaran.pesan_untuk_pendaftar
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", KELAS_INPUT)


class VerifikasiBerkasForm(forms.Form):
    status_verifikasi = forms.ChoiceField(choices=BerkasPendaftaran.StatusVerifikasi.choices)
    catatan = forms.CharField(required=False, max_length=250)


STATUS_FILTER = [("", "Semua status (kecuali draft)")] + [
    c for c in StatusPendaftaran.choices if c[0] != StatusPendaftaran.DRAFT] + [("draft", "Draft")]
