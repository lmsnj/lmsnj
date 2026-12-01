from django import forms

from apps.core.forms import DateInput, SekolahFormMixin, TailwindFormMixin, validasi_ukuran_gambar

from .models import Gelombang, Jurusan, PeriodeRekrutmen, Sekolah


class SekolahForm(TailwindFormMixin, forms.ModelForm):
    """Form Sekolah untuk Super Admin. Token WA tidak pernah ditampilkan kembali."""

    wa_token = forms.CharField(
        label="Token gateway WA",
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        help_text="Kosongkan bila tidak ingin mengubah token yang sudah tersimpan.",
    )
    hapus_wa_token = forms.BooleanField(label="Hapus token tersimpan", required=False)

    class Meta:
        model = Sekolah
        fields = [
            "nama", "slug", "jenjang", "alamat", "kabupaten", "no_wa_humas", "email",
            "logo", "warna_utama", "deskripsi_singkat", "brosur_pdf", "is_pesantren", "buka_daftar_perekrut",
            "status_langganan", "tgl_berakhir_langganan", "wa_mode",
        ]
        widgets = {
            "warna_utama": forms.TextInput(attrs={"type": "color", "class": "h-10 w-20 rounded border border-gray-300 p-1"}),
            "tgl_berakhir_langganan": DateInput(),
        }

    def clean_logo(self):
        logo = self.cleaned_data.get("logo")
        validasi_ukuran_gambar(logo)
        return logo

    def clean_brosur_pdf(self):
        berkas = self.cleaned_data.get("brosur_pdf")
        if berkas and hasattr(berkas, "size"):
            if not berkas.name.lower().endswith(".pdf"):
                raise forms.ValidationError("Brosur harus berformat PDF.")
            if berkas.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Ukuran brosur maksimal 5 MB.")
        return berkas

    def clean_slug(self):
        return self.cleaned_data["slug"].lower()

    def save(self, commit=True):
        obj = super().save(commit=False)
        token_baru = self.cleaned_data.get("wa_token")
        if self.cleaned_data.get("hapus_wa_token"):
            obj.wa_token = ""
        elif token_baru:
            obj.wa_token = token_baru
        if commit:
            obj.save()
        return obj


class PeriodeForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = PeriodeRekrutmen
        fields = ["nama", "tgl_mulai", "tgl_selesai", "target_total", "rasio_daftar", "rasio_daftar_ulang", "is_aktif"]
        widgets = {
            "tgl_mulai": DateInput(),
            "tgl_selesai": DateInput(),
            "rasio_daftar": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "max": "1"}),
            "rasio_daftar_ulang": forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "max": "1"}),
        }

    def clean_nama(self):
        nama = self.cleaned_data["nama"].strip()
        qs = PeriodeRekrutmen.objects.for_sekolah(self.sekolah).filter(nama__iexact=nama)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Periode dengan nama ini sudah ada.")
        return nama


class JurusanForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = Jurusan
        fields = ["kode", "nama", "deskripsi", "keunggulan", "prospek_kerja", "foto", "urutan", "is_aktif"]

    def clean_kode(self):
        kode = self.cleaned_data["kode"].strip().upper()
        qs = Jurusan.objects.for_sekolah(self.sekolah).filter(kode__iexact=kode)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Kode jurusan ini sudah dipakai.")
        return kode

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        validasi_ukuran_gambar(foto)
        return foto


class GelombangForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = Gelombang
        fields = ["nama", "tgl_buka", "tgl_tutup", "biaya_pendaftaran", "keterangan"]
        widgets = {"tgl_buka": DateInput(), "tgl_tutup": DateInput()}


class KuotaForm(forms.Form):
    """Satu isian kuota per jurusan aktif untuk sebuah periode."""

    def __init__(self, *args, jurusan_list=(), kuota_awal=None, **kwargs):
        super().__init__(*args, **kwargs)
        kuota_awal = kuota_awal or {}
        self.jurusan_list = list(jurusan_list)
        for j in self.jurusan_list:
            self.fields[f"jurusan_{j.pk}"] = forms.IntegerField(
                label=str(j),
                min_value=0,
                initial=kuota_awal.get(j.pk, 0),
                widget=forms.NumberInput(
                    attrs={"min": 0, "class": "w-28 rounded-lg border border-gray-300 px-3 py-2 text-right text-sm"}
                ),
            )

    def baris(self):
        """Pasangan (jurusan, bound field) untuk dirender."""
        return [(j, self[f"jurusan_{j.pk}"]) for j in self.jurusan_list]

    def nilai_kuota(self):
        return {j.pk: self.cleaned_data[f"jurusan_{j.pk}"] for j in self.jurusan_list}
