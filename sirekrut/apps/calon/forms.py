from django import forms
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from apps.core.forms import KELAS_CHECKBOX, KELAS_INPUT, DateInput, SekolahFormMixin, TailwindFormMixin
from apps.core.utils import normalisasi_wa, validasi_no_wa
from apps.promosi.models import SekolahAsal, Sumber
from apps.sekolah.models import Jurusan

from .models import Calon, RiwayatFollowUp, StatusCalon, hanya_angka

TEKS_PERSETUJUAN = (
    "Saya orang tua/wali calon murid menyetujui data di atas disimpan dan digunakan oleh {sekolah} "
    "hanya untuk keperluan informasi penerimaan murid baru, dan tidak dibagikan ke pihak lain "
    "(mengacu prinsip UU No. 27 Tahun 2022 tentang Pelindungan Data Pribadi)."
)


def cocokkan_sekolah_asal(sekolah, teks):
    """Teks bebas → (SekolahAsal | None, teks_lainnya)."""
    teks = (teks or "").strip()
    if not teks:
        return None, ""
    sa = SekolahAsal.objects.for_sekolah(sekolah).filter(nama__iexact=teks).first()
    return (sa, "") if sa else (None, teks)


class _CalonFieldsMixin:
    """Validasi bersama form staf & publik."""

    def _siapkan(self, sekolah):
        jurusan = Jurusan.objects.for_sekolah(sekolah).filter(is_aktif=True)
        for nama in ("jurusan_minat_1", "jurusan_minat_2"):
            if nama in self.fields:
                self.fields[nama].queryset = jurusan
                self.fields[nama].empty_label = "— Pilih jurusan —" if nama.endswith("1") else "— Tidak ada —"
        self.daftar_sekolah_asal = list(SekolahAsal.objects.for_sekolah(sekolah).values_list("nama", flat=True))
        self.fields["persetujuan_data"].required = True
        self.fields["persetujuan_data"].label = TEKS_PERSETUJUAN.format(sekolah=sekolah.nama)
        self.fields["persetujuan_data"].error_messages["required"] = "Persetujuan orang tua/wali wajib dicentang."

    def clean_nisn(self):
        n = hanya_angka(self.cleaned_data.get("nisn"))
        if n and len(n) != 10:
            raise forms.ValidationError("NISN terdiri dari 10 angka.")
        return n

    def clean_nik(self):
        n = hanya_angka(self.cleaned_data.get("nik"))
        if n and len(n) != 16:
            raise forms.ValidationError("NIK terdiri dari 16 angka.")
        return n

    def clean_no_wa_wali(self):
        no = self.cleaned_data.get("no_wa_wali", "")
        validasi_no_wa(no)
        return normalisasi_wa(no)

    def clean_no_wa_siswa(self):
        no = self.cleaned_data.get("no_wa_siswa", "")
        if no:
            validasi_no_wa(no)
            return normalisasi_wa(no)
        return ""

    def terapkan_sekolah_asal(self, sekolah, instance):
        instance.sekolah_asal, instance.sekolah_asal_lain = cocokkan_sekolah_asal(
            sekolah, self.cleaned_data.get("asal_sekolah")
        )


class CalonForm(_CalonFieldsMixin, SekolahFormMixin, forms.ModelForm):
    """Input & ubah calon oleh staf (form cepat, ramah HP)."""

    asal_sekolah = forms.CharField(label="Asal sekolah", required=False, max_length=150,
                                   widget=forms.TextInput(attrs={"list": "daftar-sekolah-asal", "autocomplete": "off"}))
    abaikan_duplikat = forms.BooleanField(required=False, label="Ini orang yang berbeda, tetap simpan")

    class Meta:
        model = Calon
        fields = ["nama", "nisn", "nik", "jenis_kelamin", "asal_sekolah", "kelas", "jurusan_minat_1", "jurusan_minat_2",
                  "nama_wali", "no_wa_wali", "no_wa_siswa", "alamat_desa", "kecamatan", "kabupaten",
                  "sumber", "perekrut", "petugas_followup", "tgl_followup_berikutnya", "status", "catatan",
                  "persetujuan_data"]
        widgets = {
            "tgl_followup_berikutnya": DateInput(),
            "no_wa_wali": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "0812…"}),
            "no_wa_siswa": forms.TextInput(attrs={"inputmode": "tel"}),
            "nisn": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 14}),
            "nik": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 20}),
        }

    def __init__(self, *args, periode=None, staf=None, boleh_ubah_perekrut=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.periode = periode or getattr(self.instance, "periode", None)
        self._siapkan(self.sekolah)
        self.duplikat = []
        sumber = Sumber.objects.for_sekolah(self.sekolah)
        if self.periode:
            sumber = sumber.filter(periode=self.periode)
        self.fields["sumber"].queryset = sumber
        self.fields["sumber"].empty_label = "— Tanpa sumber / tidak tahu —"
        from apps.referensi.models import Perekrut

        perekrut = Perekrut.objects.for_sekolah(self.sekolah)
        self.fields["perekrut"].queryset = perekrut.filter(periode=self.periode) if self.periode else perekrut
        self.fields["perekrut"].empty_label = "— Bukan dari perekrut —"
        if self.instance.pk and self.instance.perekrut_id and not boleh_ubah_perekrut:
            # Siswa yang sudah diklaim terkunci; hanya Ketua Humas/Admin yang boleh memindahkan.
            self.fields["perekrut"].disabled = True
            self.fields["perekrut"].help_text = "Sudah diklaim. Hanya Ketua Humas/Admin yang bisa memindahkan klaim."
        if staf is not None:
            self.fields["petugas_followup"].queryset = staf
        if self.instance.pk:
            self.fields["asal_sekolah"].initial = self.instance.nama_sekolah_asal
            self.fields["persetujuan_data"].initial = self.instance.persetujuan_data
        else:
            del self.fields["status"]
        for f in self.fields.values():
            if not isinstance(f.widget, forms.CheckboxInput):
                f.widget.attrs.setdefault("class", KELAS_INPUT)

    def clean(self):
        data = super().clean()
        nisn, nik = data.get("nisn", ""), data.get("nik", "")
        if self.periode and (nisn or nik):
            # NISN/NIK sama = pasti siswa yang sama (tidak bisa diabaikan)
            sama = Calon.objects.cari_identitas(self.sekolah, self.periode, nisn, nik, kecuali_pk=self.instance.pk)
            if sama:
                dasar = "NISN" if nisn and sama.nisn == nisn else "NIK"
                oleh = f" Siswa ini sudah direkrut oleh {sama.perekrut}." if sama.perekrut_id else ""
                raise forms.ValidationError(format_html(
                    '{} ini sudah dipakai data <a href="{}" class="underline">{}</a>.{} Satu siswa hanya boleh '
                    "tercatat sekali; buka data tersebut atau periksa kembali {}.",
                    dasar, reverse("calon:detail", args=[sama.pk]), sama.nama, oleh, dasar))
        if self.periode and data.get("no_wa_wali") and data.get("nama") and not data.get("abaikan_duplikat"):
            self.duplikat = Calon.objects.cari_duplikat(
                self.sekolah, self.periode, data["no_wa_wali"], data["nama"], kecuali_pk=self.instance.pk,
                nisn=nisn, nik=nik,
            )
            if self.duplikat:
                daftar = format_html_join(", ", '<a href="{}" class="underline">{}</a>',
                                          ((reverse("calon:detail", args=[c.pk]), c.nama) for c in self.duplikat))
                raise forms.ValidationError(format_html(
                    "Kemungkinan data dobel: sudah ada calon dengan no. WA wali sama dan nama mirip ({}). "
                    "Buka data tersebut, atau centang “Ini orang yang berbeda” bila memang berbeda.", daftar))
        return data


class MinatForm(_CalonFieldsMixin, TailwindFormMixin, forms.ModelForm):
    """Form publik "Saya Tertarik" – singkat, untuk wali dari HP."""

    asal_sekolah = forms.CharField(label="Asal sekolah (MTs/SMP)", max_length=150,
                                   widget=forms.TextInput(attrs={"list": "daftar-sekolah-asal", "autocomplete": "off",
                                                                 "placeholder": "Ketik nama sekolah…"}))
    src = forms.CharField(required=False, widget=forms.HiddenInput)
    ref = forms.CharField(required=False, widget=forms.HiddenInput)
    # Honeypot: manusia tidak melihat field ini; bot biasanya mengisinya.
    website = forms.CharField(required=False, label="Jangan diisi",
                              widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))

    class Meta:
        model = Calon
        fields = ["nama", "nisn", "nik", "jenis_kelamin", "asal_sekolah", "kelas", "jurusan_minat_1", "nama_wali",
                  "no_wa_wali", "alamat_desa", "kecamatan", "persetujuan_data"]
        labels = {"nama": "Nama lengkap calon murid", "nisn": "NISN (10 digit)", "nik": "NIK siswa (16 digit)", "no_wa_wali": "No. WhatsApp orang tua/wali",
                  "jurusan_minat_1": "Jurusan yang diminati", "alamat_desa": "Desa/kelurahan"}
        widgets = {
            "no_wa_wali": forms.TextInput(attrs={"inputmode": "tel", "placeholder": "0812…", "autocomplete": "tel"}),
            "jenis_kelamin": forms.RadioSelect,
            "nisn": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 14, "placeholder": "Lihat rapor/kartu pelajar"}),
            "nik": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": 20, "placeholder": "Lihat Kartu Keluarga"}),
        }

    def __init__(self, *args, sekolah=None, **kwargs):
        self.sekolah = sekolah
        super().__init__(*args, **kwargs)
        self._siapkan(sekolah)
        self.fields["jenis_kelamin"].choices = Calon.JenisKelamin.choices
        self.fields["jenis_kelamin"].widget.attrs["class"] = "h-4 w-4 text-utama focus:ring-utama"
        self.fields["jurusan_minat_1"].required = bool(self.fields["jurusan_minat_1"].queryset.exists())
        self.fields["nama_wali"].required = True
        self.fields["kelas"].required = False
        self.fields["persetujuan_data"].widget.attrs["class"] = KELAS_CHECKBOX + " mt-1"

    def is_bot(self):
        return bool(self.data.get("website"))


class FollowUpForm(TailwindFormMixin, forms.ModelForm):
    status_baru = forms.ChoiceField(label="Ubah status menjadi", required=False,
                                    choices=[("", "— Tidak berubah —"), *StatusCalon.choices])
    tgl_followup_berikutnya = forms.DateField(label="Follow-up berikutnya", required=False, widget=DateInput())

    class Meta:
        model = RiwayatFollowUp
        fields = ["metode", "hasil", "catatan"]
        widgets = {"hasil": forms.TextInput(attrs={"placeholder": "Mis. wali minta brosur, akan datang Sabtu"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["metode"].choices = [
            c for c in RiwayatFollowUp.Metode.choices
            if c[0] not in (RiwayatFollowUp.Metode.UBAH_STATUS, RiwayatFollowUp.Metode.SISTEM)
        ]
        for nama in ("status_baru", "tgl_followup_berikutnya"):
            self.fields[nama].widget.attrs.setdefault("class", KELAS_INPUT)


class ImportForm(forms.Form):
    berkas = forms.FileField(label="Berkas Excel (.xlsx)",
                             widget=forms.ClearableFileInput(attrs={"accept": ".xlsx", "class": KELAS_INPUT}))

    def clean_berkas(self):
        b = self.cleaned_data["berkas"]
        if not b.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Gunakan berkas .xlsx (unduh template di halaman ini).")
        if b.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Ukuran berkas maksimal 5 MB.")
        return b
