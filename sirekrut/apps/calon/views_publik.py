"""Halaman publik: form "Saya Tertarik" /s/<slug>/minat/?src=<kode>."""
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View

from apps.core.utils import lewat_batas
from apps.sekolah.models import Sekolah

from .forms import MinatForm
from .layanan import cari_perekrut, cari_sumber, simpan_calon_publik
from .pesan import link_wa_ke_humas

BATAS_KIRIM_PER_JAM = 10
SESSION_TERIMA_KASIH = "minat_terima_kasih"


class MinatView(View):
    template_name = "calon/publik/minat.html"

    def dispatch(self, request, slug, *args, **kwargs):
        self.sekolah = get_object_or_404(Sekolah, slug=slug)
        self.periode = None if self.sekolah.status_efektif == "nonaktif" else self.sekolah.periode_aktif
        return super().dispatch(request, *args, **kwargs)

    def render_form(self, form, status=200):
        return render(request=self.request, template_name=self.template_name, status=status, context={
            "sekolah": self.sekolah, "periode": self.periode, "form": form,
            "sumber": cari_sumber(self.sekolah, self.periode, form["src"].value()) if self.periode else None,
        })

    def get(self, request):
        if not self.periode:
            return render(request, "calon/publik/minat_tutup.html", {"sekolah": self.sekolah})
        return self.render_form(MinatForm(sekolah=self.sekolah, initial={
            "src": request.GET.get("src", ""), "ref": request.GET.get("ref", ""), "kelas": "IX"}))

    def post(self, request):
        if not self.periode:
            return render(request, "calon/publik/minat_tutup.html", {"sekolah": self.sekolah})
        form = MinatForm(request.POST, sekolah=self.sekolah)
        if form.is_bot():
            # Pura-pura berhasil agar bot tidak belajar; tidak ada data disimpan.
            return redirect("publik:minat_terima_kasih", slug=self.sekolah.slug)
        if lewat_batas(request, f"minat:{self.sekolah.pk}", BATAS_KIRIM_PER_JAM, 3600):
            form.add_error(None, "Terlalu banyak pengiriman dari perangkat ini. Silakan coba lagi nanti "
                                 "atau hubungi Humas lewat WhatsApp.")
            return self.render_form(form, status=429)
        if not form.is_valid():
            return self.render_form(form)

        d = form.cleaned_data
        calon, baru = simpan_calon_publik(
            form, self.sekolah, self.periode,
            sumber=cari_sumber(self.sekolah, self.periode, d.get("src")),
            perekrut=cari_perekrut(self.sekolah, self.periode, d.get("ref")),
        )
        if baru and self.sekolah.is_gateway_wa:
            from apps.notifikasi.registry import pesan_sambutan_minat
            from apps.notifikasi.wa import antrikan

            antrikan(self.sekolah, calon.no_wa_wali, pesan_sambutan_minat(calon, request), kode="sambutan_minat",
                     terkait=calon)
        request.session[SESSION_TERIMA_KASIH] = {"nama": calon.nama_depan, "waktu": timezone.now().isoformat()}
        return redirect("publik:minat_terima_kasih", slug=self.sekolah.slug)


class TerimaKasihView(View):
    def get(self, request, slug):
        sekolah = get_object_or_404(Sekolah, slug=slug)
        data = request.session.get(SESSION_TERIMA_KASIH) or {}
        nama = data.get("nama", "")
        return render(request, "calon/publik/terima_kasih.html", {
            "sekolah": sekolah, "nama": nama,
            "link_wa_humas": link_wa_ke_humas(sekolah, nama or "calon murid") if sekolah.no_wa_humas else "",
        })
