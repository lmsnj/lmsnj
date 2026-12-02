from django import forms
from django.core.exceptions import ValidationError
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
        fields = ["nama", "kategori", "no_wa", "sekolah_asal", "is_aktif"]

    buat_akun = forms.BooleanField(
        label="Buatkan akun login sekaligus", required=False, initial=True,
        help_text="Perekrut bisa masuk dan memasukkan siswa bawaannya sendiri. Username & sandi awal ditampilkan "
                  "setelah disimpan.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk or self.instance.user_id:
            del self.fields["buat_akun"]
        from apps.promosi.models import SekolahAsal

        self.fields["sekolah_asal"].queryset = SekolahAsal.objects.for_sekolah(self.sekolah)
        self.fields["sekolah_asal"].empty_label = "— Bukan PJ sekolah —"

    def clean_sekolah_asal(self):
        sa = self.cleaned_data.get("sekolah_asal")
        periode = self.instance.periode if self.instance.periode_id else getattr(self.sekolah, "periode_aktif", None)
        if sa and periode and Perekrut.objects.filter(periode=periode, sekolah_asal=sa).exclude(
                pk=self.instance.pk).exists():
            raise forms.ValidationError(f"{sa.nama} sudah punya PJ di periode ini.")
        return sa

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
        from apps.core.utils import saring_cari

        qs = saring_cari(qs, self.request.GET.get("q"), ["nama", "kode_ref", "sekolah_asal__nama"], ["no_wa"])
        return qs.order_by("-jml_daftar_ulang", "-jml_pendaftar", "-jml_calon", "nama")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["kategori_choices"] = Perekrut.Kategori.choices
        daftar = list(ctx["object_list"])
        ctx["total_calon"] = sum(p.jml_calon for p in daftar)
        ctx["total_pendaftar"] = sum(p.jml_pendaftar for p in daftar)
        from .models import PendaftaranPerekrut

        ctx["n_pengajuan"] = PendaftaranPerekrut.objects.filter(
            periode=self.periode, status=PendaftaranPerekrut.Status.MENUNGGU).count()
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


class PerekrutBuatAkunView(SekolahScopedMixin, View):
    """Buat akun login (peran Perekrut) untuk perekrut ini; sandi awal ditampilkan sekali."""

    permission_required = ("referensi.change_perekrut", "akun.add_profil")

    def post(self, request, pk):
        from .relawan import buat_akun_perekrut, pesan_akun_dibuat

        p = get_object_or_404(Perekrut.objects.for_sekolah(self.sekolah), pk=pk)
        try:
            user, sandi = buat_akun_perekrut(p)
        except ValidationError as e:
            messages.info(request, " ".join(e.messages))
            return redirect("referensi:detail", pk=p.pk)
        messages.success(request, pesan_akun_dibuat(p, user, sandi))
        return redirect("referensi:detail", pk=p.pk)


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
        resp = super().form_valid(form)
        if form.cleaned_data.get("buat_akun") and self.request.user.has_perm("akun.add_profil"):
            from .relawan import buat_akun_perekrut, pesan_akun_dibuat

            user, sandi = buat_akun_perekrut(self.object)
            messages.success(self.request, pesan_akun_dibuat(self.object, user, sandi))
        return resp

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
        from apps.insentif.models import StatusKlaim

        if self.object.klaim.filter(status__in=[StatusKlaim.DISETUJUI, StatusKlaim.DIBAYAR]).exists():
            messages.error(self.request, "Perekrut ini punya insentif yang sudah disetujui/dibayar, jadi tidak bisa "
                                         "dihapus (catatan keuangan). Nonaktifkan saja.")
            return redirect("referensi:detail", pk=self.object.pk)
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
        if p.sekolah_asal_id:  # PJ sekolah: semua siswa dari sekolahnya
            from apps.calon.models import Calon

            dari_sekolah = Calon.objects.filter(periode=p.periode, sekolah_asal_id=p.sekolah_asal_id).exclude(
                perekrut=p).only("nama", "status", "created_at").order_by("-created_at")
            calon += [{"nama": c.nama_depan, "tanggal": c.created_at, "status": LABEL_STATUS_PEREKRUT.get(c.status, "Terdata"),
                       "berhasil": c.status in STATUS_PENDAFTAR, "pj": True} for c in dari_sekolah]
        from apps.insentif.layanan import ringkasan, rp
        from apps.insentif.models import KlaimInsentif, SkemaInsentif

        skema = SkemaInsentif.objects.filter(periode=p.periode, is_aktif=True).first()
        klaim = list(KlaimInsentif.objects.filter(perekrut=p).select_related("calon").prefetch_related("bukti")
                     .order_by("status", "-tgl_pemicu")) if skema else []
        ring = ringkasan(KlaimInsentif.objects.filter(perekrut=p)) if skema else {}
        resp = render(request, "referensi/publik/dashboard.html", {
            "skema": skema, "klaim_list": klaim, "ring": ring,
            "aturan_list": list(skema.aturan.select_related("jurusan", "gelombang")) if skema else [],
            "bonus_list": list(skema.bonus.all()) if skema else [],
            "total_cair": rp(ring.get("dibayar", {}).get("total", 0)) if skema else "",
            "total_menunggu": rp(sum(ring.get(s, {}).get("total", 0) for s in ("siap", "disetujui"))) if skema else "",
            "sekolah": sekolah, "perekrut": p, "link_ref": link_ref, "calon_list": calon,
            "qr_uri": qr_data_uri(link_ref, box_size=7), "link_bagikan": link_wa_bagikan(sekolah, link_ref),
        })
        resp["X-Robots-Tag"] = "noindex, nofollow"
        resp["Referrer-Policy"] = "same-origin"  # bukan no-referrer: itu membuat Origin: null pada POST -> CSRF 403
        return resp
