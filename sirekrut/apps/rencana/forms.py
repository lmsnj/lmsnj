from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.core.forms import KELAS_INPUT, DateInput, SekolahFormMixin, TailwindFormMixin
from apps.core.utils import selisih_bulan

from .models import Kategori, TargetBulanan, TargetSumber, TemplatePetaJalan, Tugas

UKURAN_MAKS_BUKTI = 2 * 1024 * 1024
EKSTENSI_BUKTI = (".jpg", ".jpeg", ".png", ".pdf")


class MonthInput(forms.DateInput):
    input_type = "month"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m")


class BulanField(forms.DateField):
    widget = MonthInput

    def __init__(self, **kwargs):
        kwargs.setdefault("input_formats", ["%Y-%m", "%Y-%m-%d"])
        super().__init__(**kwargs)


def staf_sekolah(sekolah):
    User = get_user_model()
    return (
        User.objects.filter(is_active=True, profil__sekolah=sekolah)
        .select_related("profil")
        .order_by("first_name", "username")
    )


class PenanggungJawabChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.get_full_name() or obj.username} ({obj.profil.get_peran_display()})"


def validasi_bukti(berkas):
    if not berkas or not hasattr(berkas, "size"):
        return
    if berkas.size > UKURAN_MAKS_BUKTI:
        raise ValidationError("Ukuran berkas bukti maksimal 2 MB.")
    if not berkas.name.lower().endswith(EKSTENSI_BUKTI):
        raise ValidationError("Format bukti harus JPG, PNG, atau PDF.")


class TugasForm(SekolahFormMixin, forms.ModelForm):
    """Form lengkap untuk Ketua Humas / Admin Sekolah."""

    penanggung_jawab = PenanggungJawabChoiceField(queryset=None, required=False, label="Penanggung jawab")
    bulan = BulanField(label="Bulan pelaksanaan")

    class Meta:
        model = Tugas
        fields = ["judul", "kategori", "bulan", "tgl_tenggat", "penanggung_jawab", "status",
                  "deskripsi", "catatan", "bukti_link", "bukti_file"]
        widgets = {"tgl_tenggat": DateInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["penanggung_jawab"].queryset = staf_sekolah(self.sekolah)
        self.fields["penanggung_jawab"].widget.attrs["class"] = KELAS_INPUT
        self.fields["bulan"].widget.attrs["class"] = KELAS_INPUT

    def clean_bukti_file(self):
        berkas = self.cleaned_data.get("bukti_file")
        validasi_bukti(berkas)
        return berkas


class TugasPJForm(TailwindFormMixin, forms.ModelForm):
    """Form terbatas untuk penanggung jawab (anggota tim): status, catatan, bukti."""

    class Meta:
        model = Tugas
        fields = ["status", "catatan", "bukti_link", "bukti_file"]

    def clean_bukti_file(self):
        berkas = self.cleaned_data.get("bukti_file")
        validasi_bukti(berkas)
        return berkas


class FilterTugasForm(forms.Form):
    pj = forms.CharField(required=False)
    kategori = forms.ChoiceField(required=False, choices=[("", "Semua kategori"), *Kategori.choices])
    status = forms.ChoiceField(required=False, choices=[("", "Semua status"), *Tugas.Status.choices])


# ---------------------------------------------------------------- Wizard


class WizardLangkah1Form(forms.Form):
    """Langkah 1: target total & kuota per jurusan."""

    target_total = forms.IntegerField(label="Target murid baru", min_value=1)
    total_calon = forms.IntegerField(
        label="Target calon terdata", min_value=1, required=False,
        help_text="Kosongkan agar dihitung otomatis dari rasio (dibulatkan ke atas kelipatan 50).",
    )

    def __init__(self, *args, jurusan_list=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.jurusan_list = list(jurusan_list)
        for j in self.jurusan_list:
            self.fields[f"jurusan_{j.pk}"] = forms.IntegerField(label=str(j), min_value=0, initial=0)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", KELAS_INPUT)

    def baris_kuota(self):
        return [(j, self[f"jurusan_{j.pk}"]) for j in self.jurusan_list]

    def kuota(self):
        return {str(j.pk): self.cleaned_data[f"jurusan_{j.pk}"] for j in self.jurusan_list}


class WizardLangkah2Form(forms.Form):
    """Langkah 2: rentang bulan rekrutmen & template."""

    bulan_mulai = BulanField(label="Bulan mulai")
    bulan_selesai = BulanField(label="Bulan selesai")
    template = forms.ModelChoiceField(
        queryset=TemplatePetaJalan.objects.filter(is_aktif=True), label="Template peta jalan",
        empty_label=None,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", KELAS_INPUT)

    def clean(self):
        data = super().clean()
        mulai, selesai = data.get("bulan_mulai"), data.get("bulan_selesai")
        if mulai and selesai:
            jarak = selisih_bulan(mulai, selesai)
            if jarak < 0:
                raise ValidationError("Bulan selesai tidak boleh sebelum bulan mulai.")
            if jarak > 11:
                raise ValidationError("Rentang rekrutmen maksimal 12 bulan.")
        return data


class WizardLangkah3Form(forms.Form):
    ganti_tugas = forms.BooleanField(
        required=False,
        label='Buat ulang tugas dari template yang masih berstatus "Belum" sesuai jadwal baru',
    )


# ---------------------------------------------------------------- Target (edit manual)

TargetBulananFormSet = forms.modelformset_factory(
    TargetBulanan, fields=["target_calon_kumulatif", "target_pendaftar_kumulatif"], extra=0,
    widgets={
        "target_calon_kumulatif": forms.NumberInput(attrs={"class": "w-28 rounded-lg border border-gray-300 px-2 py-1.5 text-right text-sm", "min": 0}),
        "target_pendaftar_kumulatif": forms.NumberInput(attrs={"class": "w-28 rounded-lg border border-gray-300 px-2 py-1.5 text-right text-sm", "min": 0}),
    },
)
TargetSumberFormSet = forms.modelformset_factory(
    TargetSumber, fields=["target_calon"], extra=0,
    widgets={"target_calon": forms.NumberInput(attrs={"class": "w-28 rounded-lg border border-gray-300 px-2 py-1.5 text-right text-sm", "min": 0})},
)
