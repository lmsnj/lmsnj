from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError

KELAS_INPUT = (
    "block w-full rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm "
    "focus:border-utama focus:outline-none focus:ring-2 focus:ring-utama/30"
)
KELAS_CHECKBOX = "h-4 w-4 rounded border-gray-300 text-utama focus:ring-utama"


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, attrs=None, format="%Y-%m-%d"):
        super().__init__(attrs=attrs, format=format)


class TailwindFormMixin:
    """Beri kelas Tailwind pada semua widget form."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, (forms.CheckboxInput,)):
                w.attrs.setdefault("class", KELAS_CHECKBOX)
            elif isinstance(w, forms.CheckboxSelectMultiple):
                continue
            else:
                w.attrs.setdefault("class", KELAS_INPUT)
            if isinstance(w, forms.Textarea):
                w.attrs.setdefault("rows", 3)


class SekolahFormMixin(TailwindFormMixin):
    """
    Form untuk data milik sekolah. Menerima argumen `sekolah` dari
    `SekolahScopedMixin` dan menetapkannya ke instance sebelum validasi.
    """

    def __init__(self, *args, sekolah=None, **kwargs):
        self.sekolah = sekolah
        super().__init__(*args, **kwargs)
        if sekolah is not None and hasattr(self.instance, "sekolah_id") and not self.instance.sekolah_id:
            self.instance.sekolah = sekolah


def validasi_ukuran_gambar(berkas):
    if berkas and getattr(berkas, "size", 0) > settings.UKURAN_MAKS_GAMBAR:
        batas = settings.UKURAN_MAKS_GAMBAR // (1024 * 1024)
        raise ValidationError(f"Ukuran berkas maksimal {batas} MB.")
