from django import forms

from apps.core.forms import KELAS_INPUT, SekolahFormMixin, TailwindFormMixin, validasi_ukuran_gambar
from apps.core.utils import normalisasi_wa, validasi_no_wa, youtube_embed
from apps.sekolah.models import Sekolah

from .models import FAQ, IKON_FITUR, FotoGaleri, KontenPromosi, Testimoni

JUMLAH_BARIS_KEUNGGULAN = 6


class KontenPromosiForm(TailwindFormMixin, forms.ModelForm):
    """Konten halaman utama + 6 baris keunggulan (disimpan sebagai JSON)."""

    class Meta:
        model = KontenPromosi
        fields = ["hero_judul", "hero_subjudul", "hero_gambar", "tentang", "video_url",
                  "pesantren_asrama", "pesantren_keagamaan", "meta_judul", "meta_deskripsi", "og_gambar"]
        widgets = {"tentang": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        lama = list(self.instance.keunggulan or [])
        for i in range(JUMLAH_BARIS_KEUNGGULAN):
            awal = lama[i] if i < len(lama) and isinstance(lama[i], dict) else {}
            self.fields[f"k{i}_ikon"] = forms.ChoiceField(choices=IKON_FITUR, required=False, initial=awal.get("ikon"),
                                                          widget=forms.Select(attrs={"class": KELAS_INPUT}))
            self.fields[f"k{i}_judul"] = forms.CharField(max_length=60, required=False, initial=awal.get("judul"),
                                                         widget=forms.TextInput(attrs={"class": KELAS_INPUT,
                                                                                       "placeholder": "Judul singkat"}))
            self.fields[f"k{i}_deskripsi"] = forms.CharField(max_length=200, required=False,
                                                             initial=awal.get("deskripsi"),
                                                             widget=forms.TextInput(attrs={"class": KELAS_INPUT,
                                                                                           "placeholder": "Penjelasan 1 kalimat"}))

    def baris_keunggulan(self):
        return [(self[f"k{i}_ikon"], self[f"k{i}_judul"], self[f"k{i}_deskripsi"]) for i in range(JUMLAH_BARIS_KEUNGGULAN)]

    def clean_video_url(self):
        url = self.cleaned_data.get("video_url", "")
        if url and not youtube_embed(url):
            raise forms.ValidationError("Gunakan link video YouTube, mis. https://youtu.be/xxxx.")
        return url

    def clean_hero_gambar(self):
        g = self.cleaned_data.get("hero_gambar")
        validasi_ukuran_gambar(g)
        return g

    def clean_og_gambar(self):
        g = self.cleaned_data.get("og_gambar")
        validasi_ukuran_gambar(g)
        return g

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.keunggulan = [
            {"ikon": self.cleaned_data.get(f"k{i}_ikon") or "bintang",
             "judul": self.cleaned_data[f"k{i}_judul"].strip(),
             "deskripsi": self.cleaned_data.get(f"k{i}_deskripsi", "").strip()}
            for i in range(JUMLAH_BARIS_KEUNGGULAN)
            if self.cleaned_data.get(f"k{i}_judul", "").strip()
        ]
        if commit:
            obj.save()
        return obj


class ProfilSekolahForm(TailwindFormMixin, forms.ModelForm):
    """Profil & tampilan yang boleh diubah admin sekolah (bukan slug/langganan/token)."""

    class Meta:
        model = Sekolah
        fields = ["nama", "logo", "warna_utama", "deskripsi_singkat", "alamat", "kabupaten", "no_wa_humas", "email",
                  "brosur_pdf"]
        widgets = {
            "warna_utama": forms.TextInput(attrs={"type": "color", "class": "h-10 w-20 rounded border border-gray-300 p-1"}),
        }

    def clean_logo(self):
        g = self.cleaned_data.get("logo")
        validasi_ukuran_gambar(g)
        return g

    def clean_no_wa_humas(self):
        no = self.cleaned_data.get("no_wa_humas", "")
        if no:
            validasi_no_wa(no)
            return normalisasi_wa(no)
        return ""

    def clean_brosur_pdf(self):
        b = self.cleaned_data.get("brosur_pdf")
        if b and hasattr(b, "size"):
            if not b.name.lower().endswith(".pdf"):
                raise forms.ValidationError("Brosur harus berformat PDF.")
            if b.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Ukuran brosur maksimal 5 MB.")
        return b


class MultiFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultiImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultiFileInput(attrs={"accept": "image/*", "class": KELAS_INPUT}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        tunggal = super().clean
        if isinstance(data, (list, tuple)):
            return [tunggal(d, initial) for d in data]
        return [tunggal(data, initial)] if data else []


class UnggahGaleriForm(forms.Form):
    MAKS_FOTO = 10
    foto = MultiImageField(label="Pilih foto (boleh beberapa sekaligus, maks. 10, @2 MB)")
    keterangan = forms.CharField(label="Keterangan (opsional, untuk semua foto)", max_length=150, required=False,
                                 widget=forms.TextInput(attrs={"class": KELAS_INPUT}))

    def clean_foto(self):
        daftar = self.cleaned_data["foto"]
        if not daftar:
            raise forms.ValidationError("Pilih minimal satu foto.")
        if len(daftar) > self.MAKS_FOTO:
            raise forms.ValidationError(f"Maksimal {self.MAKS_FOTO} foto sekali unggah.")
        for f in daftar:
            validasi_ukuran_gambar(f)
        return daftar


class FotoGaleriForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = FotoGaleri
        fields = ["keterangan", "urutan"]


class TestimoniForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = Testimoni
        fields = ["nama", "keterangan", "isi", "foto", "urutan", "is_tampil"]

    def clean_foto(self):
        g = self.cleaned_data.get("foto")
        validasi_ukuran_gambar(g)
        return g


class FAQForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = FAQ
        fields = ["pertanyaan", "jawaban", "urutan"]
