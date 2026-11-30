"""Pendaftaran online publik: /s/<slug>/daftar/… , /status/ , /kartu/<no>/"""
import mimetypes

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.calon.pesan import link_wa_ke_humas
from apps.core.qr import qr_data_uri
from apps.core.utils import lewat_batas, link_wa, url_absolut
from apps.promosi.models import SekolahAsal
from apps.sekolah.models import Sekolah

from . import layanan
from .forms import CekStatusForm, LangkahBerkasForm, LangkahJurusanForm, LangkahSiswaForm, LangkahWaliForm
from .models import BERKAS_WAJIB, BerkasPendaftaran, Pendaftaran, StatusPendaftaran

LANGKAH = [(1, "Data siswa"), (2, "Orang tua/wali"), (3, "Pilihan jurusan"), (4, "Unggah berkas"), (5, "Kirim")]
FORM_LANGKAH = {1: LangkahSiswaForm, 2: LangkahWaliForm, 3: LangkahJurusanForm}
BATAS_DRAFT_BARU_PER_JAM = 10
BATAS_CEK_STATUS_PER_JAM = 20


def kunci_draft(sekolah):
    return f"daftar_draft_{sekolah.pk}"


def beri_akses(request, p):
    """Izinkan sesi ini melihat kartu/berkas pendaftaran `p` (setelah kirim atau cek status)."""
    akses = set(request.session.get("pendaftaran_akses", []))
    akses.add(p.pk)
    request.session["pendaftaran_akses"] = sorted(akses)


def punya_akses(request, p):
    return p.pk in request.session.get("pendaftaran_akses", [])


class DasarPublik(View):
    def dispatch(self, request, slug, *args, **kwargs):
        self.sekolah = get_object_or_404(Sekolah, slug=slug)
        self.periode = self.sekolah.periode_aktif
        self.gelombang = (None if self.sekolah.status_efektif == "nonaktif"
                          else layanan.gelombang_dibuka(self.periode))
        return super().dispatch(request, *args, **kwargs)

    def draft(self):
        token = self.request.session.get(kunci_draft(self.sekolah))
        if not token:
            return None
        return Pendaftaran.objects.filter(sekolah=self.sekolah, token_draft=token,
                                          status=StatusPendaftaran.DRAFT).first()

    def link_lanjut(self, p):
        return url_absolut(self.request, reverse("publik:daftar_lanjut", args=[self.sekolah.slug, p.token_draft]))

    def ctx(self, **kw):
        return {"sekolah": self.sekolah, "periode": self.periode, "gelombang": self.gelombang, "langkah_list": LANGKAH,
                **kw}


class DaftarMulaiView(DasarPublik):
    def get(self, request):
        if request.GET.get("src") or request.GET.get("ref"):
            request.session["daftar_src_ref"] = {"src": request.GET.get("src", ""), "ref": request.GET.get("ref", "")}
        if not self.periode or not self.gelombang:
            berikut = (self.periode.gelombang_set.filter(tgl_buka__gt=timezone.localdate()).order_by("tgl_buka").first()
                       if self.periode else None)
            return render(request, "pendaftaran/publik/tutup.html", self.ctx(berikut=berikut))
        return render(request, "pendaftaran/publik/mulai.html", self.ctx(
            draft=self.draft(), kuota=layanan.kuota_jurusan(self.periode),
            berkas_wajib=[BerkasPendaftaran.Jenis(j).label for j in BERKAS_WAJIB]))


class LanjutDraftView(DasarPublik):
    def get(self, request, token):
        p = Pendaftaran.objects.filter(sekolah=self.sekolah, token_draft=token).first()
        if p is None:
            raise Http404("Link draft tidak valid.")
        if not p.is_draft:
            messages.info(request, f"Pendaftaran ini sudah dikirim dengan nomor {p.no_pendaftaran}. "
                                   "Cek statusnya dengan nomor & tanggal lahir.")
            return redirect("publik:cek_status", slug=self.sekolah.slug)
        request.session[kunci_draft(self.sekolah)] = p.token_draft
        return redirect("publik:daftar_langkah", slug=self.sekolah.slug, n=min(p.langkah_terakhir, 5))


class LangkahView(DasarPublik):
    template_name = "pendaftaran/publik/langkah.html"

    def dispatch(self, request, slug, n):
        self.n = n
        return super().dispatch(request, slug)

    def cek_akses(self):
        """None bila boleh lanjut, atau response redirect."""
        if not self.periode or not self.gelombang:
            return redirect("publik:daftar", slug=self.sekolah.slug)
        if self.n not in dict(LANGKAH):
            raise Http404
        self.p = self.draft()
        if self.n > 1 and (self.p is None or self.p.langkah_terakhir < self.n):
            return redirect("publik:daftar_langkah", slug=self.sekolah.slug,
                            n=self.p.langkah_terakhir if self.p else 1)
        return None

    def buat_form(self, data=None, files=None):
        if self.n == 4:
            return LangkahBerkasForm(data, files)
        if self.n == 5:
            return None
        kw = {"instance": self.p} if self.p else {}
        if self.n in (2, 3):
            kw["sekolah"] = self.sekolah
        return FORM_LANGKAH[self.n](data, **kw)

    def render_langkah(self, form, status=200, **extra):
        p = self.p
        ctx = self.ctx(n=self.n, form=form, p=p, judul_langkah=dict(LANGKAH)[self.n], **extra)
        if self.n == 1:
            ctx["daftar_sekolah_asal"] = SekolahAsal.objects.for_sekolah(self.sekolah).values_list("nama", flat=True)
        if self.n == 3:
            ctx["kuota"] = layanan.kuota_jurusan(self.periode, kecuali=p)
        if self.n == 4 and p:
            ada = {b.jenis: b for b in p.berkas.all()}
            ctx["baris_berkas"] = [(form[j], ada.get(j), j in BERKAS_WAJIB) for j, _ in BerkasPendaftaran.Jenis.choices]
        if self.n == 5 and p:
            ctx["masalah"] = layanan.cek_siap_kirim(p)
            ctx["berkas"] = p.berkas.all()
        if p:
            ctx["link_lanjut"] = self.link_lanjut(p)
            if p.no_wa_utama:
                ctx["link_wa_simpan"] = link_wa(p.no_wa_utama, f"Link melanjutkan pendaftaran {p.nama_lengkap} di "
                                                               f"{self.sekolah.nama}: {ctx['link_lanjut']}")
        return render(self.request, self.template_name, ctx, status=status)

    def get(self, request):
        redir = self.cek_akses()
        if redir:
            return redir
        return self.render_langkah(self.buat_form())

    def post(self, request):
        redir = self.cek_akses()
        if redir:
            return redir
        if self.n == 5:
            return self.kirim()
        if request.POST.get("website"):  # honeypot: bot mengisi field tersembunyi
            return redirect("publik:daftar", slug=self.sekolah.slug)
        if self.n == 1 and self.p is None and lewat_batas(request, f"daftar:{self.sekolah.pk}",
                                                          BATAS_DRAFT_BARU_PER_JAM, 3600):
            form = self.buat_form(request.POST)
            form.add_error(None, "Terlalu banyak pendaftaran baru dari perangkat ini. Coba lagi nanti.")
            return self.render_langkah(form, status=429)
        form = self.buat_form(request.POST, request.FILES)
        if not form.is_valid():
            return self.render_langkah(form)

        if self.n == 4:
            for jenis, f in form.cleaned_data.items():
                if f:
                    lama = self.p.berkas.filter(jenis=jenis).first()
                    if lama:
                        lama.file.delete(save=False)
                        lama.delete()
                    BerkasPendaftaran.objects.create(pendaftaran=self.p, jenis=jenis, file=f, nama_asli=f.name[:200])
        else:
            p = form.save(commit=False)
            if self.n == 1 and not p.pk:
                p.sekolah, p.periode = self.sekolah, self.periode
                asal = request.session.get("daftar_src_ref") or {}
                p.kode_src, p.kode_ref = asal.get("src", "")[:20], asal.get("ref", "")[:20]
            p.save()
            self.p = p
            if self.n == 1:
                request.session[kunci_draft(self.sekolah)] = p.token_draft

        if self.p.langkah_terakhir < self.n + 1:
            self.p.langkah_terakhir = self.n + 1
            self.p.save(update_fields=["langkah_terakhir", "updated_at"])
        if "simpan_nanti" in request.POST:
            return render(request, "pendaftaran/publik/draft_tersimpan.html", self.ctx(
                p=self.p, link_lanjut=self.link_lanjut(self.p),
                link_wa_simpan=link_wa(self.p.no_wa_utama, f"Link melanjutkan pendaftaran {self.p.nama_lengkap}: "
                                                            f"{self.link_lanjut(self.p)}") if self.p.no_wa_utama else ""))
        if self.n == 4 and "unggah" in request.POST:
            messages.success(request, "Berkas tersimpan.")
            return redirect("publik:daftar_langkah", slug=self.sekolah.slug, n=4)
        return redirect("publik:daftar_langkah", slug=self.sekolah.slug, n=self.n + 1)

    def kirim(self):
        try:
            p = layanan.kirim_pendaftaran(self.p)
        except ValidationError as e:
            return self.render_langkah(None, status=400, galat_kirim=e.messages)
        self.request.session.pop(kunci_draft(self.sekolah), None)
        self.request.session.pop("daftar_src_ref", None)
        beri_akses(self.request, p)
        return redirect("publik:daftar_selesai", slug=self.sekolah.slug, no=p.no_pendaftaran)


class SelesaiView(DasarPublik):
    def get(self, request, no):
        p = get_object_or_404(Pendaftaran, sekolah=self.sekolah, no_pendaftaran=no)
        if not punya_akses(request, p):
            raise Http404
        return render(request, "pendaftaran/publik/selesai.html", self.ctx(
            p=p, link_wa_humas=link_wa_ke_humas(self.sekolah, p.nama_lengkap) if self.sekolah.no_wa_humas else ""))


class KartuView(DasarPublik):
    def get(self, request, no):
        p = get_object_or_404(Pendaftaran.objects.select_related("gelombang", "jurusan_pilihan_1", "jurusan_pilihan_2",
                                                                 "jurusan_diterima", "periode"),
                              sekolah=self.sekolah, no_pendaftaran=no)
        if not punya_akses(request, p):
            messages.info(request, "Masukkan nomor pendaftaran & tanggal lahir untuk membuka kartu.")
            return redirect("publik:cek_status", slug=self.sekolah.slug)
        return render(request, "pendaftaran/kartu.html", kartu_ctx(request, p))


def kartu_ctx(request, p):
    url_verifikasi = url_absolut(request, reverse("pendaftaran:cari") + f"?no={p.no_pendaftaran}")
    return {"p": p, "sekolah": p.sekolah, "qr_uri": qr_data_uri(url_verifikasi, box_size=5), "foto_uri": foto_uri(p)}


def foto_uri(p):
    """Pas foto (berkas privat) disisipkan sebagai data URI agar tidak perlu URL publik."""
    import base64

    foto = p.berkas.filter(jenis=BerkasPendaftaran.Jenis.FOTO).first()
    if not foto or not foto.is_gambar:
        return ""
    try:
        with foto.file.open("rb") as f:
            data = f.read()
    except FileNotFoundError:
        return ""
    jenis = "image/png" if foto.file.name.lower().endswith(".png") else "image/jpeg"
    return f"data:{jenis};base64," + base64.b64encode(data).decode()


class CekStatusView(DasarPublik):
    template_name = "pendaftaran/publik/cek_status.html"

    def get(self, request):
        return render(request, self.template_name, self.ctx(form=CekStatusForm()))

    def post(self, request):
        form = CekStatusForm(request.POST)
        if lewat_batas(request, f"cekstatus:{self.sekolah.pk}", BATAS_CEK_STATUS_PER_JAM, 3600):
            form.add_error(None, "Terlalu banyak percobaan. Silakan coba lagi 1 jam lagi atau hubungi Humas.")
            return render(request, self.template_name, self.ctx(form=form), status=429)
        if not form.is_valid():
            return render(request, self.template_name, self.ctx(form=form))
        p = (Pendaftaran.objects.filter(sekolah=self.sekolah, no_pendaftaran=form.cleaned_data["no_pendaftaran"],
                                        tanggal_lahir=form.cleaned_data["tanggal_lahir"])
             .exclude(status=StatusPendaftaran.DRAFT).select_related("gelombang", "jurusan_diterima",
                                                                     "jurusan_pilihan_1").first())
        if p is None:
            form.add_error(None, "Data tidak ditemukan. Periksa nomor pendaftaran & tanggal lahir.")
            return render(request, self.template_name, self.ctx(form=form))
        beri_akses(request, p)
        return render(request, self.template_name, self.ctx(form=CekStatusForm(), hasil=p, berkas=p.berkas.all()))


class BerkasPublikView(DasarPublik):
    """Pendaftar melihat berkasnya sendiri (draft di sesi ini atau sudah diberi akses)."""

    def get(self, request, pk):
        b = get_object_or_404(BerkasPendaftaran.objects.select_related("pendaftaran"), pk=pk, sekolah=self.sekolah)
        draft = self.draft()
        if not ((draft and b.pendaftaran_id == draft.pk) or punya_akses(request, b.pendaftaran)):
            raise Http404
        return layani_berkas(b)


def layani_berkas(b):
    try:
        f = b.file.open("rb")
    except FileNotFoundError:
        raise Http404("Berkas tidak ditemukan di server.")
    jenis = mimetypes.guess_type(b.file.name)[0] or "application/octet-stream"
    resp = FileResponse(f, content_type=jenis)
    resp["Content-Disposition"] = f'inline; filename="{b.jenis}-{b.pendaftaran_id}{b.file.name[b.file.name.rfind("."):]}"'
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, no-store"
    return resp
