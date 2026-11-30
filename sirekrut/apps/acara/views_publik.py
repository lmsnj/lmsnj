"""Halaman publik acara: daftar acara, pendaftaran peserta, absensi QR."""
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.calon.forms import MinatForm
from apps.calon.layanan import cari_perekrut
from apps.core.utils import lewat_batas, normalisasi_wa, validasi_no_wa
from apps.sekolah.models import Sekolah

from .forms import CariWaliForm
from .layanan import daftarkan_peserta, tandai_hadir
from .models import Acara

BATAS_DAFTAR_PER_JAM = 10
BATAS_ABSENSI_PER_JAM = 30
PESAN_BATAS = "Terlalu banyak percobaan dari perangkat ini. Silakan minta bantuan panitia."


def ambil_acara(slug, pk, publik=True):
    sekolah = get_object_or_404(Sekolah, slug=slug)
    qs = Acara.objects.filter(sekolah=sekolah, pk=pk).select_related("sekolah", "periode", "sumber")
    if publik:
        qs = qs.filter(is_publik=True)
    acara = qs.first()
    if acara is None:
        raise Http404("Acara tidak ditemukan.")
    return sekolah, acara


class AcaraPublikListView(View):
    def get(self, request, slug):
        sekolah = get_object_or_404(Sekolah, slug=slug)
        periode = sekolah.periode_aktif
        acara = (Acara.objects.filter(sekolah=sekolah, periode=periode, is_publik=True,
                                      tanggal__gte=timezone.localdate()).order_by("tanggal", "jam_mulai")
                 if periode else [])
        return render(request, "acara/publik/daftar_acara.html", {"sekolah": sekolah, "acara_list": acara})


class AcaraDaftarView(View):
    template_name = "acara/publik/acara.html"

    def dibuka(self):
        return self.acara.pendaftaran_dibuka and self.sekolah.status_efektif != "nonaktif"

    def render_halaman(self, form, status=200):
        return render(self.request, self.template_name, {"sekolah": self.sekolah, "acara": self.acara, "form": form,
                                                         "dibuka": self.dibuka()}, status=status)

    def dispatch(self, request, slug, pk):
        self.sekolah, self.acara = ambil_acara(slug, pk)
        return super().dispatch(request)

    def get(self, request):
        return self.render_halaman(MinatForm(sekolah=self.sekolah, initial={"ref": request.GET.get("ref", ""),
                                                                            "kelas": "IX"}))

    def post(self, request):
        form = MinatForm(request.POST, sekolah=self.sekolah)
        if not self.dibuka():
            return self.render_halaman(form, status=400)
        if form.is_bot():
            return redirect("publik:acara_terdaftar", slug=self.sekolah.slug, pk=self.acara.pk)
        if lewat_batas(request, f"acara:{self.acara.pk}", BATAS_DAFTAR_PER_JAM, 3600):
            form.add_error(None, PESAN_BATAS)
            return self.render_halaman(form, status=429)
        if not form.is_valid():
            return self.render_halaman(form)
        peserta, _ = daftarkan_peserta(
            self.acara, form, perekrut=cari_perekrut(self.sekolah, self.acara.periode, form.cleaned_data.get("ref")))
        request.session["acara_terdaftar"] = {"acara": self.acara.pk, "nama": peserta.calon.nama_depan}
        return redirect("publik:acara_terdaftar", slug=self.sekolah.slug, pk=self.acara.pk)


class AcaraTerdaftarView(View):
    def get(self, request, slug, pk):
        sekolah, acara = ambil_acara(slug, pk)
        data = request.session.get("acara_terdaftar") or {}
        nama = data.get("nama", "") if data.get("acara") == acara.pk else ""
        return render(request, "acara/publik/terdaftar.html", {"sekolah": sekolah, "acara": acara, "nama": nama})


class AcaraHadirView(View):
    """
    Absensi QR di lokasi: peserta memasukkan no. WA wali → hadir.
    Bila belum terdaftar, bisa langsung daftar di tempat (walk-in).
    Hanya dibuka pada hari acara dan memerlukan token rahasia di URL QR.
    """

    template_name = "acara/publik/hadir.html"

    def dispatch(self, request, slug, pk, token):
        self.sekolah, self.acara = ambil_acara(slug, pk, publik=False)
        if token != self.acara.token_absensi:
            raise Http404("QR absensi tidak valid.")
        return super().dispatch(request)

    def render_halaman(self, langkah, status=200, **ctx):
        return render(self.request, self.template_name,
                      {"sekolah": self.sekolah, "acara": self.acara, "langkah": langkah, **ctx}, status=status)

    def sukses(self, peserta):
        tandai_hadir(peserta, hadir=True)
        return self.render_halaman("selesai", nama=peserta.calon.nama_depan)

    def get(self, request):
        if self.acara.tanggal != timezone.localdate():
            return self.render_halaman("tutup")
        return self.render_halaman("cari", form=CariWaliForm())

    def post(self, request):
        if self.acara.tanggal != timezone.localdate():
            return self.render_halaman("tutup")
        if lewat_batas(request, f"hadir:{self.acara.pk}", BATAS_ABSENSI_PER_JAM, 3600):
            return self.render_halaman("cari", status=429, form=CariWaliForm(), galat=PESAN_BATAS)
        langkah = request.POST.get("langkah")

        if langkah == "pilih":  # beberapa peserta dengan no. wali sama (saudara)
            peserta = self.acara.peserta.select_related("calon").filter(
                pk=request.POST.get("peserta"), calon__no_wa_wali=normalisasi_wa(request.POST.get("no_wa_wali"))).first()
            if peserta is None:
                return self.render_halaman("cari", form=CariWaliForm())
            return self.sukses(peserta)

        if langkah == "daftar":  # walk-in
            form = MinatForm(request.POST, sekolah=self.sekolah)
            if form.is_bot():
                return self.render_halaman("selesai", nama="")
            if not form.is_valid():
                return self.render_halaman("daftar", form=form)
            peserta, _ = daftarkan_peserta(self.acara, form)
            return self.sukses(peserta)

        form = CariWaliForm(request.POST)
        if not form.is_valid():
            return self.render_halaman("cari", form=form)
        no = form.cleaned_data["no_wa_wali"]
        try:
            validasi_no_wa(no)
        except Exception:
            form.add_error("no_wa_wali", "Nomor WhatsApp tidak valid. Contoh: 0812 3456 7890.")
            return self.render_halaman("cari", form=form)
        no = normalisasi_wa(no)
        cocok = list(self.acara.peserta.select_related("calon").filter(calon__no_wa_wali=no))
        if len(cocok) == 1:
            return self.sukses(cocok[0])
        if len(cocok) > 1:
            return self.render_halaman("pilih", pilihan=cocok, no_wa_wali=no)
        form_daftar = MinatForm(sekolah=self.sekolah, initial={"no_wa_wali": no, "kelas": "IX"})
        return self.render_halaman("daftar", form=form_daftar, belum_terdaftar=True)
