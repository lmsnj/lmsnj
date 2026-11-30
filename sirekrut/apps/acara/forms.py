from django import forms

from apps.core.forms import DateInput, SekolahFormMixin, validasi_ukuran_gambar

from .models import Acara


class TimeInput(forms.TimeInput):
    input_type = "time"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%H:%M")


class AcaraForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = Acara
        fields = ["nama", "jenis", "tanggal", "jam_mulai", "lokasi", "kuota_peserta", "deskripsi", "poster", "is_publik"]
        widgets = {"tanggal": DateInput(), "jam_mulai": TimeInput()}

    def clean_poster(self):
        poster = self.cleaned_data.get("poster")
        validasi_ukuran_gambar(poster)
        return poster


class CariWaliForm(forms.Form):
    no_wa_wali = forms.CharField(
        label="No. WhatsApp orang tua/wali yang dipakai saat mendaftar", max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "tel", "placeholder": "0812…", "autofocus": True,
                                      "class": "block w-full rounded-xl border border-gray-300 px-4 py-3 text-lg"}),
    )
