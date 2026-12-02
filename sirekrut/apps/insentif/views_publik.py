"""Halaman publik insentif: konfirmasi orang tua & unggah bukti oleh perekrut (via token, tanpa login)."""
from django import forms
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.core.utils import lewat_batas
from apps.sekolah.models import Sekolah

from .models import BuktiKlaim, KlaimInsentif, StatusKlaim
from .views import MAKS_BUKTI, BuktiForm, _gaya


def _tanpa_jejak(resp):
    resp["X-Robots-Tag"] = "noindex, nofollow"
    resp["Referrer-Policy"] = "same-origin"  # bukan no-referrer: itu membuat Origin: null pada POST -> CSRF 403
    return resp


class KonfirmasiForm(forms.Form):
    jawaban = forms.ChoiceField(choices=[("ya", "Ya"), ("tidak", "Bukan")])
    catatan = forms.CharField(required=False, max_length=200)


class KonfirmasiOrangTuaView(View):
    """/s/<slug>/konfirmasi/<token>/: orang tua membenarkan/membantah ajakan perekrut (sekali jawab)."""

    def ambil(self, slug, token):
        sekolah = get_object_or_404(Sekolah, slug=slug)
        klaim = KlaimInsentif.objects.filter(sekolah=sekolah, token_konfirmasi=token).select_related(
            "calon", "perekrut").first()
        if klaim is None or klaim.status == StatusKlaim.BATAL:
            raise Http404("Link tidak valid.")
        return sekolah, klaim

    def tampil(self, request, sekolah, klaim, selesai=False):
        return _tanpa_jejak(render(request, "insentif/publik/konfirmasi.html", {
            "sekolah": sekolah, "klaim": klaim, "selesai": selesai or bool(klaim.konfirmasi),
            "nama_depan": klaim.calon.nama_depan, "perekrut": klaim.perekrut.nama}))

    def get(self, request, slug, token):
        return self.tampil(request, *self.ambil(slug, token))

    def post(self, request, slug, token):
        sekolah, klaim = self.ambil(slug, token)
        if klaim.konfirmasi:  # sudah dijawab: tidak bisa diubah lewat link (ubah lewat panitia)
            return self.tampil(request, sekolah, klaim, selesai=True)
        if lewat_batas(request, f"konfirmasi:{sekolah.pk}", 30, 3600):
            return self.tampil(request, sekolah, klaim)
        form = KonfirmasiForm(request.POST)
        if form.is_valid():
            klaim.konfirmasi = form.cleaned_data["jawaban"]
            klaim.konfirmasi_catatan = form.cleaned_data["catatan"]
            klaim.konfirmasi_pada = timezone.now()
            klaim.save(update_fields=["konfirmasi", "konfirmasi_catatan", "konfirmasi_pada", "updated_at"])
        return self.tampil(request, sekolah, klaim, selesai=True)


class BuktiPerekrutView(View):
    """Perekrut mengunggah bukti untuk siswa yang diajaknya, dari dashboard pribadinya."""

    def post(self, request, slug, token, pk):
        from apps.referensi.models import Perekrut

        sekolah = get_object_or_404(Sekolah, slug=slug)
        perekrut = get_object_or_404(Perekrut, sekolah=sekolah, token_dashboard=token, is_aktif=True)
        klaim = get_object_or_404(KlaimInsentif, perekrut=perekrut, pk=pk)
        tujuan = perekrut.path_dashboard + "#insentif"
        if klaim.is_terkunci or klaim.status in (StatusKlaim.BATAL, StatusKlaim.DITOLAK):
            messages.error(request, "Klaim ini sudah diputuskan; bukti tidak bisa ditambah.")
            return redirect(tujuan)
        if lewat_batas(request, f"bukti_perekrut:{perekrut.pk}", 20, 3600):
            messages.error(request, "Terlalu banyak unggahan. Coba lagi nanti.")
            return redirect(tujuan)
        form = _gaya(BuktiForm(request.POST, request.FILES))
        if klaim.bukti.count() >= MAKS_BUKTI:
            messages.error(request, f"Maksimal {MAKS_BUKTI} bukti per siswa.")
        elif form.is_valid():
            BuktiKlaim.objects.create(klaim=klaim, file=form.cleaned_data["file"], dari_perekrut=True,
                                      keterangan=form.cleaned_data["keterangan"])
            messages.success(request, f"Bukti untuk {klaim.calon.nama_depan} terkirim. Terima kasih!")
        else:
            for err in form.errors.values():
                messages.error(request, " ".join(err))
        return redirect(tujuan)
