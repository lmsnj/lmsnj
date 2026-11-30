"""Panel panitia pendaftaran."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import DeleteView, DetailView, ListView

from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin
from apps.core.utils import url_absolut
from apps.sekolah.models import Jurusan

from . import layanan
from .forms import STATUS_FILTER, UbahStatusForm, VerifikasiBerkasForm
from .models import BERKAS_WAJIB, BerkasPendaftaran, Pendaftaran, StatusPendaftaran
from .pesan import link_wa_berkas_ditolak, link_wa_status
from .views_publik import kartu_ctx, layani_berkas


class PendaftaranListView(SekolahScopedMixin, PeriodeAktifMixin, ListView):
    model = Pendaftaran
    permission_required = "pendaftaran.view_pendaftaran"
    template_name = "pendaftaran/pendaftaran_list.html"
    paginate_by = 30

    def get_queryset(self):
        qs = super().get_queryset().filter(periode=self.periode).select_related(
            "gelombang", "jurusan_pilihan_1", "jurusan_diterima")
        g = self.request.GET
        status = g.get("status", "")
        qs = qs.filter(status=status) if status in StatusPendaftaran.values else qs.exclude(status=StatusPendaftaran.DRAFT)
        if g.get("gelombang", "").isdigit():
            qs = qs.filter(gelombang_id=g["gelombang"])
        if g.get("jurusan", "").isdigit():
            j = g["jurusan"]
            qs = qs.filter(Q(jurusan_diterima_id=j) | Q(jurusan_diterima__isnull=True, jurusan_pilihan_1_id=j))
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(Q(nama_lengkap__icontains=q) | Q(no_pendaftaran__icontains=q) | Q(nisn=q) |
                           Q(asal_sekolah__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ringkas = layanan.ringkasan_status(self.periode)
        ctx.update(
            status_filter=STATUS_FILTER,
            ringkasan=[(s, label, ringkas.get(s, 0)) for s, label in StatusPendaftaran.choices],
            kuota=layanan.kuota_jurusan(self.periode),
            opsi_gelombang=self.periode.gelombang_set.all(),
            opsi_jurusan=Jurusan.objects.for_sekolah(self.sekolah).filter(is_aktif=True),
            url_daftar_publik=url_absolut(self.request, reverse("publik:daftar", args=[self.sekolah.slug])),
        )
        return ctx


class ExportPendaftarView(PendaftaranListView):
    """Export daftar pendaftar (ikut filter tabel). Data pribadi → hanya admin & kepala sekolah."""

    permission_required = ("pendaftaran.view_pendaftaran", "calon.lihat_laporan")
    paginate_by = None

    def get(self, request, *args, **kwargs):
        from django.http import HttpResponse
        from django.utils import timezone

        from .excel import ekspor_pendaftar

        resp = HttpResponse(ekspor_pendaftar(self.get_queryset()),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="pendaftar-{self.sekolah.slug}-{timezone.localdate():%Y%m%d}.xlsx"'
        return resp


class PendaftaranDetailView(SekolahScopedMixin, DetailView):
    model = Pendaftaran
    permission_required = "pendaftaran.view_pendaftaran"
    template_name = "pendaftaran/pendaftaran_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related(
            "gelombang", "calon", "jurusan_pilihan_1", "jurusan_pilihan_2", "jurusan_diterima", "sekolah", "periode")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.object
        link_cek = url_absolut(self.request, reverse("publik:cek_status", args=[p.sekolah.slug]))
        kuota = {k["jurusan"].pk: k for k in layanan.kuota_jurusan(p.periode)}
        ctx.update(
            berkas=p.berkas.all(),
            berkas_kurang=layanan.berkas_kurang(p),
            form_status=kwargs.get("form_status") or (UbahStatusForm(pendaftaran=p) if p.status_tersedia else None),
            riwayat=p.riwayat_status.select_related("petugas"),
            link_wa_status=link_wa_status(p, link_cek) if not p.is_draft else "",
            link_wa_berkas=link_wa_berkas_ditolak(p),
            kuota_pilihan_1=kuota.get(p.jurusan_pilihan_1_id),
            status_verifikasi=BerkasPendaftaran.StatusVerifikasi.choices,
            wajib=set(BERKAS_WAJIB),
        )
        return ctx


class UbahStatusView(SekolahScopedMixin, View):
    permission_required = "pendaftaran.change_pendaftaran"

    def post(self, request, pk):
        p = get_object_or_404(Pendaftaran.objects.for_sekolah(self.sekolah), pk=pk)
        form = UbahStatusForm(request.POST, pendaftaran=p)
        if form.is_valid():
            d = form.cleaned_data
            try:
                p.pesan_untuk_pendaftar = d.get("pesan_untuk_pendaftar", "")
                layanan.ubah_status_pendaftaran(p, d["status"], petugas=request.user, catatan=d.get("catatan", ""),
                                                jurusan_diterima=d.get("jurusan_diterima"),
                                                tgl_daftar_ulang=d.get("tgl_daftar_ulang"))
                messages.success(request, f"Status menjadi “{p.get_status_display()}”. Jangan lupa kirim WA hasil.")
            except ValidationError as e:
                messages.error(request, " ".join(e.messages))
        else:
            messages.error(request, "Pilihan status tidak valid.")
        return redirect("pendaftaran:detail", pk=p.pk)


class VerifikasiBerkasView(SekolahScopedMixin, View):
    permission_required = "pendaftaran.change_berkaspendaftaran"

    def post(self, request, pk):
        b = get_object_or_404(BerkasPendaftaran.objects.for_sekolah(self.sekolah), pk=pk)
        form = VerifikasiBerkasForm(request.POST)
        if form.is_valid():
            b.status_verifikasi = form.cleaned_data["status_verifikasi"]
            b.catatan = form.cleaned_data.get("catatan", "")
            b.save(update_fields=["status_verifikasi", "catatan", "updated_at"])
        if request.headers.get("HX-Request"):
            return render(request, "pendaftaran/_baris_berkas.html", {
                "b": b, "status_verifikasi": BerkasPendaftaran.StatusVerifikasi.choices, "wajib": set(BERKAS_WAJIB)})
        return redirect("pendaftaran:detail", pk=b.pendaftaran_id)


class BerkasPanelView(SekolahScopedMixin, View):
    """Berkas privat hanya bisa dibuka staf sekolah yang bersangkutan."""

    permission_required = "pendaftaran.view_berkaspendaftaran"

    def get(self, request, pk):
        return layani_berkas(get_object_or_404(BerkasPendaftaran.objects.for_sekolah(self.sekolah), pk=pk))


class KartuPanelView(SekolahScopedMixin, View):
    permission_required = "pendaftaran.view_pendaftaran"

    def get(self, request, pk):
        p = get_object_or_404(Pendaftaran.objects.for_sekolah(self.sekolah).exclude(status=StatusPendaftaran.DRAFT),
                              pk=pk)
        return render(request, "pendaftaran/kartu.html", kartu_ctx(request, p))


class CariNomorView(SekolahScopedMixin, View):
    """Target QR di kartu pendaftaran: panitia scan → langsung ke detail."""

    permission_required = "pendaftaran.view_pendaftaran"

    def get(self, request):
        no = request.GET.get("no", "").strip().upper()
        p = Pendaftaran.objects.for_sekolah(self.sekolah).filter(no_pendaftaran=no).first()
        if p is None:
            messages.warning(request, f"Nomor {no or '(kosong)'} tidak ditemukan di sekolah ini.")
            return redirect("pendaftaran:list")
        return redirect("pendaftaran:detail", pk=p.pk)


class PendaftaranDeleteView(SekolahScopedMixin, DeleteView):
    model = Pendaftaran
    permission_required = "pendaftaran.delete_pendaftaran"
    template_name = "core/konfirmasi_hapus.html"
    success_url = reverse_lazy("pendaftaran:list")
    extra_context = {"peringatan": "Berkas & riwayat status ikut terhapus. Data calon tetap ada.",
                     "kembali_url": reverse_lazy("pendaftaran:list")}

    def form_valid(self, form):
        for b in self.object.berkas.all():
            b.file.delete(save=False)
        messages.success(self.request, "Pendaftaran dihapus.")
        return super().form_valid(form)

