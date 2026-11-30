from django import forms

from apps.core.forms import DateInput, SekolahFormMixin
from apps.core.utils import normalisasi_wa, validasi_no_wa

from .models import SekolahAsal, Sumber


class SekolahAsalForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = SekolahAsal
        fields = ["nama", "jenjang", "prioritas", "kecamatan", "kabupaten", "nama_kontak", "no_wa_kontak",
                  "alamat", "catatan"]

    def clean_nama(self):
        nama = self.cleaned_data["nama"].strip()
        qs = SekolahAsal.objects.for_sekolah(self.sekolah).filter(nama__iexact=nama)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Sekolah asal dengan nama ini sudah ada.")
        return nama

    def clean_no_wa_kontak(self):
        no = self.cleaned_data.get("no_wa_kontak", "")
        if no:
            validasi_no_wa(no)
            return normalisasi_wa(no)
        return no


class SumberForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = Sumber
        fields = ["jenis", "nama", "sekolah_asal", "tanggal", "biaya", "is_aktif"]
        widgets = {"tanggal": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sekolah_asal"].queryset = SekolahAsal.objects.for_sekolah(self.sekolah)
        self.fields["sekolah_asal"].empty_label = "— Tidak terkait sekolah tertentu —"
