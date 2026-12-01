"""Pusat Import: satu halaman untuk semua import massal (Excel / Word / CSV)."""
from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.views import View

from .forms import KELAS_INPUT
from .impor import Konteks, cari_impor, daftar_impor
from .mixins import SekolahScopedMixin
from .tabel import EKSTENSI, validasi_berkas_tabel

MIME = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def buat_form_impor(impor, ktx, data=None, files=None):
    class FormImpor(forms.Form):
        berkas = forms.FileField(
            label="Berkas Excel (.xlsx), Word (.docx), atau CSV",
            widget=forms.ClearableFileInput(attrs={"accept": ",".join(EKSTENSI), "class": KELAS_INPUT}))
        uji = forms.BooleanField(label="Cek dulu tanpa menyimpan (disarankan untuk percobaan pertama)",
                                 required=False, initial=True)

        def clean_berkas(self):
            b = self.cleaned_data["berkas"]
            try:
                validasi_berkas_tabel(b)
            except ValidationError as e:
                raise forms.ValidationError(e.messages)
            return b

    form = FormImpor(data, files)
    for nama, field in impor.form_opsi(ktx).items():
        field.widget.attrs.setdefault("class", KELAS_INPUT)
        form.fields[nama] = field
    form.fields["uji"].widget.attrs["class"] = "h-4 w-4 rounded border-gray-300 text-utama"
    return form


class _ImporMixin(SekolahScopedMixin):
    kode = None

    def setup(self, request, *args, **kwargs):
        super().setup(request, *args, **kwargs)
        self.impor = cari_impor(self.kode or kwargs.get("kode"))
        if self.impor is None:
            raise Http404("Jenis import tidak dikenal.")

    def get_permission_required(self):
        return self.impor.izin

    def konteks(self, opsi=None):
        return Konteks(self.sekolah, self.sekolah.periode_aktif, self.request.user, opsi or {})

    def periode_belum_ada(self):
        if self.impor.butuh_periode and self.sekolah.periode_aktif is None:
            messages.warning(self.request, "Aktifkan atau buat periode rekrutmen terlebih dahulu.")
            return redirect("sekolah:periode_list")
        return None


class PusatImporView(SekolahScopedMixin, View):
    def get(self, request):
        daftar = [i for i in daftar_impor() if request.user.has_perms(i.izin)]
        if not daftar:
            raise Http404
        return render(request, "core/impor_pusat.html", {"daftar": daftar, "sekolah": self.sekolah})


class ImporView(_ImporMixin, View):
    template_name = "core/impor.html"

    def render_halaman(self, form, hasil=None, token=""):
        return render(self.request, self.template_name, {
            "impor": self.impor, "form": form, "hasil": hasil, "sekolah": self.sekolah,
            "periode": self.sekolah.periode_aktif, "kolom": self.impor.kolom, "token_simpan": token,
        })

    # ---- berkas yang sudah dicek disimpan sementara (privat) agar bisa langsung disimpan tanpa unggah ulang
    KUNCI_SESI = "impor_tertunda"

    def _tunda(self, berkas, opsi):
        import secrets

        from django.core.files.base import ContentFile

        from apps.pendaftaran.models import PenyimpananPrivat

        berkas.seek(0)
        token = secrets.token_urlsafe(16)
        ext = berkas.name[berkas.name.rfind("."):].lower()
        path = PenyimpananPrivat().save(f"impor_sementara/{token}{ext}", ContentFile(berkas.read()))
        tunda = self.request.session.get(self.KUNCI_SESI, {})
        for lama in list(tunda.values()):  # satu berkas tertunda per pengguna cukup
            PenyimpananPrivat().delete(lama["path"])
        self.request.session[self.KUNCI_SESI] = {token: {
            "kode": self.impor.kode, "path": path, "nama": berkas.name, "sekolah": self.sekolah.pk,
            "opsi": {k: (getattr(v, "pk", v) if v not in (None, "") else None) for k, v in opsi.items()}}}
        return token

    def _simpan_tertunda(self, token, ktx):
        from django.core.files import File

        from apps.pendaftaran.models import PenyimpananPrivat

        data = self.request.session.get(self.KUNCI_SESI, {}).get(token)
        if not data or data["kode"] != self.impor.kode or data["sekolah"] != self.sekolah.pk:
            raise ValidationError("Berkas hasil cek sudah tidak tersedia. Silakan unggah ulang.")
        form = buat_form_impor(self.impor, ktx)
        opsi = {}
        for k, v in data["opsi"].items():
            if k in form.fields:
                opsi[k] = form.fields[k].clean(v) if v not in (None, "") else None
        ktx.opsi = opsi
        storage = PenyimpananPrivat()
        try:
            with storage.open(data["path"], "rb") as f:
                berkas = File(f, name=data["nama"])
                berkas.size = storage.size(data["path"])
                hasil = self.impor.jalankan(berkas, ktx, uji=False)
        finally:
            storage.delete(data["path"])
            self.request.session.pop(self.KUNCI_SESI, None)
        return hasil

    def get(self, request, **kwargs):
        return self.periode_belum_ada() or self.render_halaman(buat_form_impor(self.impor, self.konteks()))

    def post(self, request, **kwargs):
        if (r := self.periode_belum_ada()):
            return r
        ktx = self.konteks()
        if request.POST.get("simpan_token"):
            try:
                hasil = self._simpan_tertunda(request.POST["simpan_token"], ktx)
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
                return redirect(request.path)
            messages.success(request, f"{hasil.dibuat} data baru dan {hasil.diperbarui} data diperbarui.")
            return self.render_halaman(buat_form_impor(self.impor, ktx), hasil)
        form = buat_form_impor(self.impor, ktx, request.POST, request.FILES)
        if not form.is_valid():
            return self.render_halaman(form)
        d = form.cleaned_data
        ktx.opsi = {k: v for k, v in d.items() if k not in ("berkas", "uji")}
        try:
            hasil = self.impor.jalankan(d["berkas"], ktx, uji=d["uji"])
        except ValidationError as e:
            form.add_error("berkas", e)
            return self.render_halaman(form)
        token = ""
        if hasil.uji:
            if hasil.dibuat or hasil.diperbarui:
                token = self._tunda(d["berkas"], ktx.opsi)
            messages.info(request, "Mode cek: belum ada data yang disimpan. Bila hasilnya sudah sesuai, klik "
                                   "“Simpan sekarang” di hasil cek.")
        elif hasil.dibuat or hasil.diperbarui:
            messages.success(request, f"{hasil.dibuat} data baru dan {hasil.diperbarui} data diperbarui.")
        return self.render_halaman(buat_form_impor(self.impor, ktx), hasil, token)


class ImporTemplateView(_ImporMixin, View):
    fmt = None

    def get(self, request, **kwargs):
        if (r := self.periode_belum_ada()):
            return r
        fmt = self.fmt or kwargs.get("fmt")
        if fmt not in MIME:
            raise Http404
        ktx = self.konteks()
        data = self.impor.template_xlsx(ktx) if fmt == "xlsx" else self.impor.template_docx(ktx)
        resp = HttpResponse(data, content_type=MIME[fmt])
        resp["Content-Disposition"] = f'attachment; filename="template-import-{self.impor.kode}.{fmt}"'
        return resp
