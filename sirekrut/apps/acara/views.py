from django.contrib import messages
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.calon.models import RiwayatFollowUp
from apps.core.mixins import PeriodeAktifMixin, PesanSuksesMixin, SekolahScopedMixin
from apps.core.qr import qr_data_uri, qr_png
from apps.core.utils import url_absolut

from .forms import AcaraForm
from .layanan import tandai_hadir
from .models import Acara, PesertaAcara


def url_qr(request, acara, jenis):
    path = acara.path_absensi if jenis == "hadir" else acara.path_daftar
    return url_absolut(request, path)


class AcaraListView(SekolahScopedMixin, PeriodeAktifMixin, ListView):
    model = Acara
    permission_required = "acara.view_acara"
    template_name = "acara/acara_list.html"

    def get_queryset(self):
        qs = (
            super().get_queryset().filter(periode=self.periode)
            .annotate(jml_peserta=Count("peserta", distinct=True),
                      jml_hadir=Count("peserta", filter=Q(peserta__hadir=True), distinct=True))
            .order_by("-tanggal", "-jam_mulai")
        )
        from apps.core.utils import saring_cari

        return saring_cari(qs, self.request.GET.get("q"), ["nama", "lokasi"])


class AcaraDetailView(SekolahScopedMixin, DetailView):
    model = Acara
    permission_required = "acara.view_acara"
    template_name = "acara/acara_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        peserta = self.object.peserta.select_related("calon__sekolah_asal")
        q = self.request.GET.get("q", "").strip()
        semua = list(peserta)
        if q:
            peserta = peserta.filter(Q(calon__nama__icontains=q) | Q(calon__nama_wali__icontains=q))
        ctx.update(
            peserta_list=peserta,
            jml_peserta=len(semua),
            jml_hadir=sum(1 for p in semua if p.hadir),
            url_daftar=url_qr(self.request, self.object, "daftar"),
            url_absensi=url_qr(self.request, self.object, "hadir"),
        )
        return ctx


class PesertaHadirView(SekolahScopedMixin, View):
    """Petugas mencentang kehadiran (HTMX)."""

    permission_required = "acara.change_pesertaacara"

    def post(self, request, pk):
        peserta = get_object_or_404(PesertaAcara.objects.for_sekolah(self.sekolah).select_related("calon", "acara"),
                                    pk=pk)
        tandai_hadir(peserta, hadir=request.POST.get("hadir") == "1", petugas=request.user)
        if request.headers.get("HX-Request"):
            return render(request, "acara/_baris_peserta.html", {"p": peserta})
        return redirect("acara:detail", pk=peserta.acara_id)


class AcaraQRView(SekolahScopedMixin, DetailView):
    model = Acara
    permission_required = "acara.view_acara"

    def render_to_response(self, context, **kwargs):
        jenis = "hadir" if self.kwargs.get("jenis") == "hadir" else "daftar"
        resp = HttpResponse(qr_png(url_qr(self.request, self.object, jenis), box_size=20), content_type="image/png")
        resp["Content-Disposition"] = f'attachment; filename="qr-{jenis}-acara-{self.object.pk}.png"'
        return resp


class AcaraCetakView(SekolahScopedMixin, DetailView):
    model = Acara
    permission_required = "acara.view_acara"
    template_name = "acara/acara_cetak.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        jenis = "hadir" if self.kwargs.get("jenis") == "hadir" else "daftar"
        url = url_qr(self.request, self.object, jenis)
        ctx.update(jenis=jenis, url=url, qr_uri=qr_data_uri(url, box_size=16))
        return ctx


class WATerimaKasihView(SekolahScopedMixin, View):
    """Dipindah ke halaman kirim massal notifikasi (mendukung mode link & gateway)."""

    permission_required = ("acara.change_pesertaacara", "calon.add_riwayatfollowup")

    def get(self, request, pk):
        acara = get_object_or_404(Acara.objects.for_sekolah(self.sekolah), pk=pk)
        return redirect("notifikasi:massal_pk", nama="terima_kasih_acara", pk=acara.pk)


class TandaiWATerkirimView(SekolahScopedMixin, View):
    permission_required = ("acara.change_pesertaacara", "calon.add_riwayatfollowup")

    def post(self, request, pk):
        p = get_object_or_404(PesertaAcara.objects.for_sekolah(self.sekolah).select_related("calon", "acara"), pk=pk)
        if not p.wa_terima_kasih_pada:
            p.wa_terima_kasih_pada = timezone.now()
            p.save(update_fields=["wa_terima_kasih_pada", "updated_at"])
            RiwayatFollowUp.objects.create(calon=p.calon, petugas=request.user, metode=RiwayatFollowUp.Metode.WA,
                                           hasil=f"WA terima kasih & ajakan daftar setelah {p.acara.nama}")
        if request.headers.get("HX-Request"):
            return HttpResponse('<span class="text-xs font-semibold text-emerald-700">✓ Terkirim</span>')
        return redirect("acara:wa_terima_kasih", pk=p.acara_id)


class AcaraCreateView(SekolahScopedMixin, PeriodeAktifMixin, PesanSuksesMixin, CreateView):
    model = Acara
    form_class = AcaraForm
    permission_required = "acara.add_acara"
    template_name = "core/form.html"
    pesan_sukses = "Acara dibuat. Sumber promosi jenis “acara” juga otomatis dibuat."
    extra_context = {"judul": "Tambah Acara", "kembali_url": reverse_lazy("acara:list")}

    def form_valid(self, form):
        form.instance.periode = self.periode
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("acara:detail", args=[self.object.pk])


class AcaraUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = Acara
    form_class = AcaraForm
    permission_required = "acara.change_acara"
    template_name = "core/form.html"
    pesan_sukses = "Acara diperbarui."
    extra_context = {"judul": "Ubah Acara", "kembali_url": reverse_lazy("acara:list")}

    def get_success_url(self):
        return reverse("acara:detail", args=[self.object.pk])


class AcaraDeleteView(SekolahScopedMixin, DeleteView):
    model = Acara
    permission_required = "acara.delete_acara"
    template_name = "core/konfirmasi_hapus.html"
    success_url = reverse_lazy("acara:list")
    extra_context = {"peringatan": "Daftar peserta & kehadiran ikut terhapus. Data calon tetap ada.",
                     "kembali_url": reverse_lazy("acara:list")}

    def form_valid(self, form):
        messages.success(self.request, "Acara dihapus.")
        return super().form_valid(form)
