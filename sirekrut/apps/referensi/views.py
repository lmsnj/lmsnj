from django import forms
from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.calon.models import STATUS_PENDAFTAR, StatusCalon
from apps.calon.pesan import link_wa_bagikan, link_wa_undangan_perekrut
from apps.core.forms import SekolahFormMixin
from apps.core.mixins import PeriodeAktifMixin, PesanSuksesMixin, SekolahScopedMixin
from apps.core.qr import qr_data_uri, qr_png
from apps.core.utils import normalisasi_wa, url_absolut, validasi_no_wa
from apps.sekolah.models import Sekolah

from .models import Perekrut


class PerekrutForm(SekolahFormMixin, forms.ModelForm):
    class Meta:
        model = Perekrut
        fields = ["nama", "kategori", "no_wa", "keterangan_hadiah", "is_aktif"]

    def clean_no_wa(self):
        no = self.cleaned_data.get("no_wa", "")
        if no:
            validasi_no_wa(no)
            return normalisasi_wa(no)
        return ""


def anotasi_hasil(qs):
    return qs.annotate(
        jml_calon=Count("calon_set", distinct=True),
        jml_pendaftar=Count("calon_set", filter=Q(calon_set__status__in=STATUS_PENDAFTAR), distinct=True),
        jml_daftar_ulang=Count("calon_set", filter=Q(calon_set__status=StatusCalon.DAFTAR_ULANG), distinct=True),
    )


class PerekrutListView(SekolahScopedMixin, PeriodeAktifMixin, ListView):
    """Daftar sekaligus papan peringkat perekrut."""

    model = Perekrut
    permission_required = "referensi.view_perekrut"
    template_name = "referensi/perekrut_list.html"

    def get_queryset(self):
        qs = anotasi_hasil(super().get_queryset().filter(periode=self.periode))
        kategori = self.request.GET.get("kategori")
        if kategori in Perekrut.Kategori.values:
            qs = qs.filter(kategori=kategori)
        return qs.order_by("-jml_daftar_ulang", "-jml_pendaftar", "-jml_calon", "nama")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["kategori_choices"] = Perekrut.Kategori.choices
        daftar = list(ctx["object_list"])
        ctx["total_calon"] = sum(p.jml_calon for p in daftar)
        ctx["total_pendaftar"] = sum(p.jml_pendaftar for p in daftar)
        return ctx


class PerekrutDetailView(SekolahScopedMixin, DetailView):
    model = Perekrut
    permission_required = "referensi.view_perekrut"
    template_name = "referensi/perekrut_detail.html"

    def get_queryset(self):
        return anotasi_hasil(super().get_queryset())

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        p = self.object
        link_ref = url_absolut(self.request, p.path_minat)
        link_dashboard = url_absolut(self.request, p.path_dashboard)
        ctx.update(
            link_ref=link_ref,
            link_daftar=url_absolut(self.request, p.path_daftar),
            link_dashboard=link_dashboard,
            qr_uri=qr_data_uri(link_ref, box_size=7),
            link_wa_undangan=link_wa_undangan_perekrut(p, link_ref, link_dashboard) if p.no_wa else "",
            calon_list=p.calon_set.select_related("sekolah_asal").order_by("-created_at")[:50],
        )
        return ctx


class PerekrutQRView(SekolahScopedMixin, DetailView):
    model = Perekrut
    permission_required = "referensi.view_perekrut"

    def render_to_response(self, context, **kwargs):
        resp = HttpResponse(qr_png(url_absolut(self.request, self.object.path_minat), box_size=20),
                            content_type="image/png")
        resp["Content-Disposition"] = f'attachment; filename="qr-perekrut-{self.object.kode_ref}.png"'
        return resp


class PerekrutGantiTokenView(SekolahScopedMixin, View):
    """Bila link dashboard tersebar ke orang lain, buat link baru (yang lama mati)."""

    permission_required = "referensi.change_perekrut"

    def post(self, request, pk):
        p = get_object_or_404(Perekrut.objects.for_sekolah(self.sekolah), pk=pk)
        p.ganti_token()
        messages.success(request, "Link dashboard baru dibuat. Link lama tidak berlaku lagi.")
        return redirect("referensi:detail", pk=p.pk)


class PerekrutCreateView(SekolahScopedMixin, PeriodeAktifMixin, PesanSuksesMixin, CreateView):
    model = Perekrut
    form_class = PerekrutForm
    permission_required = "referensi.add_perekrut"
    template_name = "core/form.html"
    pesan_sukses = "Perekrut ditambahkan. Kirim link pribadinya lewat WA."
    extra_context = {"judul": "Tambah Perekrut", "kembali_url": reverse_lazy("referensi:list")}

    def form_valid(self, form):
        form.instance.periode = self.periode
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("referensi:detail", args=[self.object.pk])


class PerekrutUpdateView(SekolahScopedMixin, PesanSuksesMixin, UpdateView):
    model = Perekrut
    form_class = PerekrutForm
    permission_required = "referensi.change_perekrut"
    template_name = "core/form.html"
    pesan_sukses = "Data perekrut diperbarui."
    extra_context = {"judul": "Ubah Perekrut", "kembali_url": reverse_lazy("referensi:list")}

    def get_success_url(self):
        return reverse("referensi:detail", args=[self.object.pk])


class PerekrutDeleteView(SekolahScopedMixin, DeleteView):
    model = Perekrut
    permission_required = "referensi.delete_perekrut"
    template_name = "core/konfirmasi_hapus.html"
    success_url = reverse_lazy("referensi:list")
    extra_context = {"peringatan": "Calon yang diajak tetap ada, tetapi tidak lagi terhubung ke perekrut ini. "
                                   "Pertimbangkan menonaktifkan saja.",
                     "kembali_url": reverse_lazy("referensi:list")}

    def form_valid(self, form):
        messages.success(self.request, "Perekrut dihapus.")
        return super().form_valid(form)


# ---------------------------------------------------------------- Publik (tanpa login)

LABEL_STATUS_PEREKRUT = {
    StatusCalon.MENDAFTAR: "Mendaftar",
    StatusCalon.DAFTAR_ULANG: "Daftar ulang ✓",
    StatusCalon.TIDAK_TERTARIK: "Belum berminat",
}


class DashboardPerekrutView(View):
    """
    /s/<slug>/perekrut/<token>/ — akses lewat token rahasia, tanpa login.
    Hanya nama depan & status calon; tidak ada no. WA / alamat (SPEC 9).
    """

    def get(self, request, slug, token):
        sekolah = get_object_or_404(Sekolah, slug=slug)
        p = anotasi_hasil(Perekrut.objects.filter(sekolah=sekolah, is_aktif=True)).filter(
            token_dashboard=token).first()
        if p is None:
            raise Http404("Link tidak valid.")
        link_ref = url_absolut(request, p.path_minat)
        calon = [
            {"nama": c.nama_depan, "tanggal": c.created_at,
             "status": LABEL_STATUS_PEREKRUT.get(c.status, "Terdata"),
             "berhasil": c.status in STATUS_PENDAFTAR}
            for c in p.calon_set.only("nama", "status", "created_at").order_by("-created_at")
        ]
        resp = render(request, "referensi/publik/dashboard.html", {
            "sekolah": sekolah, "perekrut": p, "link_ref": link_ref, "calon_list": calon,
            "qr_uri": qr_data_uri(link_ref, box_size=7), "link_bagikan": link_wa_bagikan(sekolah, link_ref),
        })
        resp["X-Robots-Tag"] = "noindex, nofollow"
        resp["Referrer-Policy"] = "no-referrer"
        return resp
