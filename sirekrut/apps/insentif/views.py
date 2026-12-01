"""Panel insentif perekrut: daftar klaim, verifikasi bukti, pengaturan skema, rekap & pencairan."""
import mimetypes

from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.core.forms import KELAS_INPUT
from apps.core.mixins import PeriodeAktifMixin, SekolahScopedMixin
from apps.core.utils import url_absolut
from apps.pendaftaran.layanan import validasi_berkas
from apps.referensi.models import Perekrut
from apps.sekolah.models import Gelombang, Jurusan

from . import layanan
from .models import (
    AturanInsentif, BonusCapaian, BuktiKlaim, JejakReferensi, KlaimInsentif, PencairanInsentif, SkemaInsentif,
    StatusKlaim, TahapPersetujuan,
)

MAKS_BUKTI = 5


def _gaya(form):
    for f in form.fields.values():
        if isinstance(f.widget, forms.CheckboxInput):
            f.widget.attrs.setdefault("class", "h-4 w-4 rounded border-gray-300 text-utama")
        elif isinstance(f.widget, forms.CheckboxSelectMultiple):
            pass
        else:
            f.widget.attrs.setdefault("class", KELAS_INPUT)
    return form


def layani_file(f, nama):
    try:
        isi = f.open("rb")
    except (FileNotFoundError, ValueError):
        raise Http404("Berkas tidak ditemukan di server.")
    resp = FileResponse(isi, content_type=mimetypes.guess_type(f.name)[0] or "application/octet-stream")
    resp["Content-Disposition"] = f'inline; filename="{nama}{f.name[f.name.rfind("."):]}"'
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Cache-Control"] = "private, no-store"
    return resp


class BuktiForm(forms.Form):
    file = forms.FileField(label="Berkas bukti (JPG/PNG/PDF, maks. 2 MB)")
    keterangan = forms.CharField(label="Keterangan", max_length=200, required=False,
                                 help_text="Mis. foto saat kunjungan rumah, tangkapan layar chat dengan wali.")

    def clean_file(self):
        f = self.cleaned_data["file"]
        try:
            validasi_berkas(f)
        except ValidationError as e:
            raise forms.ValidationError(e.messages)
        return f


# ------------------------------------------------------------------ daftar & detail klaim


class AksesKlaimMixin:
    """Boleh: yang punya izin lihat insentif, ATAU yang ditunjuk sebagai pemutus di alur persetujuan
    (mis. Bendahara/Kajur berperan Anggota) — mereka hanya melihat klaim yang sedang menunggu keputusannya."""

    permission_required = None

    def has_permission(self):
        u = self.request.user
        self.lihat_semua = u.has_perm("insentif.view_klaiminsentif")
        if self.lihat_semua:
            return True
        profil = getattr(u, "profil", None)
        if profil is None or profil.sekolah_id is None:
            return False
        return TahapPersetujuan.objects.filter(sekolah_id=profil.sekolah_id).filter(
            Q(pengguna=u) | Q(peran=profil.peran)).exclude(peran="", pengguna__isnull=True).exists()

    def klaim_terlihat(self, qs):
        if getattr(self, "lihat_semua", False):
            return qs
        ids = [k.pk for k in qs.filter(status=StatusKlaim.SIAP).select_related("perekrut")
               if layanan.boleh_memutuskan(self.request.user, k)]
        return qs.filter(pk__in=ids)


class KlaimListView(AksesKlaimMixin, SekolahScopedMixin, PeriodeAktifMixin, View):
    def get(self, request):
        semua = self.klaim_terlihat(KlaimInsentif.objects.for_sekolah(self.sekolah).filter(periode=self.periode))
        qs = semua.select_related("calon", "perekrut", "calon__jurusan_minat_1")
        status = request.GET.get("status", "")
        if status in StatusKlaim.values:
            qs = qs.filter(status=status)
        perekrut = request.GET.get("perekrut", "")
        if perekrut.isdigit():
            qs = qs.filter(perekrut_id=perekrut)
        from apps.core.utils import saring_cari

        qs = saring_cari(qs, request.GET.get("q"), ["calon__nama", "perekrut__nama", "calon__nama_wali"],
                         ["calon__no_wa_wali"])
        siap = list(semua.filter(status=StatusKlaim.SIAP).select_related("perekrut"))
        menunggu_saya = [k.pk for k in siap if layanan.boleh_memutuskan(request.user, k)]
        if request.GET.get("saya"):
            qs = qs.filter(pk__in=menunggu_saya)
        return render(request, "insentif/klaim_list.html", {
            "n_menunggu_saya": len(menunggu_saya), "saya": request.GET.get("saya", ""),
            "sekolah": self.sekolah, "periode": self.periode, "klaim_list": qs.order_by("status", "-tgl_pemicu", "-pk"),
            "ringkas": layanan.ringkasan(semua), "status_choices": StatusKlaim.choices, "status": status,
            "perekrut_list": Perekrut.objects.for_sekolah(self.sekolah).filter(periode=self.periode),
            "perekrut_id": perekrut, "skema": SkemaInsentif.objects.filter(periode=self.periode).first(),
        })


class KlaimDetailView(AksesKlaimMixin, SekolahScopedMixin, View):
    def ambil(self, pk):
        qs = KlaimInsentif.objects.for_sekolah(self.sekolah)
        if hasattr(self, "lihat_semua"):
            qs = self.klaim_terlihat(qs)
        return get_object_or_404(qs.select_related("calon", "perekrut", "calon__sumber", "pencairan"), pk=pk)

    def render_halaman(self, klaim, form_bukti=None):
        indikator = layanan.indikator_bukti(klaim)
        kekuatan, alasan = layanan.kekuatan_bukti(indikator)
        return render(self.request, "insentif/klaim_detail.html", {
            "sekolah": self.sekolah, "klaim": klaim, "indikator": indikator, "kekuatan": kekuatan,
            "alasan_kekuatan": alasan, "masalah": layanan.masalah_persetujuan(klaim, catatan="x"),
            "perlu_alasan": bool(layanan.masalah_persetujuan(klaim)) and not layanan.masalah_persetujuan(klaim, "x"),
            "jejak": JejakReferensi.objects.filter(calon=klaim.calon).select_related("perekrut", "petugas"),
            "bukti": klaim.bukti.select_related("petugas"), "form_bukti": form_bukti or _gaya(BuktiForm()),
            "link_konfirmasi": url_absolut(self.request, reverse("publik:konfirmasi_perekrut",
                                                                 args=[self.sekolah.slug, klaim.token_konfirmasi])),
            "skema": SkemaInsentif.objects.filter(periode_id=klaim.periode_id).first(),
            "boleh_setujui": self.request.user.has_perm("insentif.setujui_klaim"),
            "boleh_putus": layanan.boleh_memutuskan(self.request.user, klaim),
            "tahap_list": layanan.tahap_berlaku(klaim), "tahap_kini": layanan.tahap_berikutnya(klaim),
            "riwayat_putusan": klaim.persetujuan.select_related("petugas"),
        })

    def get(self, request, pk):
        return self.render_halaman(self.ambil(pk))


class KlaimAksiView(AksesKlaimMixin, SekolahScopedMixin, View):
    """Keputusan per tahap: siapa yang boleh ditentukan alur persetujuan di skema (bukan hanya izin peran)."""

    def post(self, request, pk):
        from django.core.exceptions import PermissionDenied

        klaim = get_object_or_404(KlaimInsentif.objects.for_sekolah(self.sekolah), pk=pk)
        aksi, catatan = request.POST.get("aksi"), request.POST.get("catatan", "")
        admin = request.user.has_perm("insentif.setujui_klaim")
        if klaim.perekrut.user_id == request.user.pk:
            raise PermissionDenied("Klaim milik Anda sendiri diputuskan oleh orang lain.")
        if aksi in ("buka", "konfirmasi_manual") and not admin:
            raise PermissionDenied("Hanya Ketua Humas/Admin.")
        if aksi == "setujui" and not layanan.boleh_memutuskan(request.user, klaim):
            raise PermissionDenied("Anda bukan pemutus tahap persetujuan ini.")
        if aksi == "tolak" and not (admin or layanan.boleh_memutuskan(request.user, klaim)):
            raise PermissionDenied("Anda bukan pemutus tahap persetujuan ini.")
        try:
            if aksi == "setujui":
                klaim = layanan.setujui_klaim(klaim, request.user, catatan)
                if klaim.status == StatusKlaim.DISETUJUI:
                    messages.success(request, f"Klaim disetujui penuh: {layanan.rp(klaim.nominal)} untuk {klaim.perekrut}.")
                else:
                    messages.success(request, "Tahap disetujui. Menunggu: " + layanan.tahap_berikutnya(klaim).nama + ".")
            elif aksi == "tolak":
                layanan.tolak_klaim(klaim, request.user, catatan)
                messages.success(request, "Klaim ditolak.")
            elif aksi == "buka":
                layanan.buka_kembali_klaim(klaim, request.user)
                messages.success(request, "Klaim dibuka kembali untuk diverifikasi ulang.")
            elif aksi == "konfirmasi_manual" and request.POST.get("jawaban") in ("ya", "tidak"):
                klaim.konfirmasi = request.POST["jawaban"]
                klaim.konfirmasi_pada = timezone.now()
                klaim.konfirmasi_catatan = (f"Dicatat {request.user.username} (telepon/tatap muka). " + catatan)[:200]
                klaim.save()
                messages.success(request, "Jawaban orang tua dicatat.")
        except ValidationError as e:
            for m in e.messages:
                messages.error(request, m)
        return redirect("insentif:detail", pk=klaim.pk)


class BuktiUnggahView(SekolahScopedMixin, View):
    permission_required = "insentif.add_buktiklaim"

    def post(self, request, pk):
        v = KlaimDetailView()
        v.request, v.sekolah = request, self.sekolah
        klaim = v.ambil(pk)
        form = _gaya(BuktiForm(request.POST, request.FILES))
        if klaim.bukti.count() >= MAKS_BUKTI:
            form.add_error(None, f"Maksimal {MAKS_BUKTI} berkas bukti per klaim.")
        if not form.is_valid():
            return v.render_halaman(klaim, form)
        BuktiKlaim.objects.create(klaim=klaim, file=form.cleaned_data["file"], petugas=request.user,
                                  keterangan=form.cleaned_data["keterangan"])
        messages.success(request, "Bukti diunggah.")
        return redirect("insentif:detail", pk=klaim.pk)


class BuktiFileView(SekolahScopedMixin, View):
    permission_required = "insentif.view_klaiminsentif"

    def get(self, request, pk):
        b = get_object_or_404(BuktiKlaim.objects.for_sekolah(self.sekolah), pk=pk)
        return layani_file(b.file, f"bukti-{b.klaim_id}-{b.pk}")


class PencairanFileView(SekolahScopedMixin, View):
    permission_required = "insentif.view_pencairaninsentif"

    def get(self, request, pk):
        pc = get_object_or_404(PencairanInsentif.objects.for_sekolah(self.sekolah), pk=pk)
        if not pc.bukti:
            raise Http404
        return layani_file(pc.bukti, f"pencairan-{pc.pk}")


# ------------------------------------------------------------------ pengaturan skema


class SkemaForm(forms.ModelForm):
    kategori_dikecualikan = forms.MultipleChoiceField(
        label="Kategori perekrut yang TIDAK mendapat insentif", choices=Perekrut.Kategori.choices, required=False,
        widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = SkemaInsentif
        fields = ["is_aktif", "pemicu", "nominal_dasar", "masa_tunggu_hari", "wajib_konfirmasi_wali",
                  "kebijakan_pj", "kategori_dikecualikan", "keterangan_publik", "kewajiban_aktif", "kewajiban_target",
                  "kewajiban_denda_per_siswa", "kewajiban_denda_nol", "kewajiban_butuh_konfirmasi"]
        widgets = {"keterangan_publik": forms.Textarea(attrs={"rows": 3})}


class AturanForm(forms.ModelForm):
    kategori = forms.ChoiceField(label="Kategori perekrut", required=False,
                                 choices=[("", "Semua kategori")] + list(Perekrut.Kategori.choices))

    class Meta:
        model = AturanInsentif
        fields = ["jurusan", "gelombang", "kategori", "dasar", "nominal"]

    def __init__(self, *args, sekolah=None, periode=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["jurusan"].queryset = Jurusan.objects.for_sekolah(sekolah).filter(is_aktif=True)
        self.fields["jurusan"].empty_label = "Semua jurusan"
        self.fields["gelombang"].queryset = Gelombang.objects.filter(periode=periode).order_by("tgl_buka")
        self.fields["gelombang"].empty_label = "Semua gelombang"
        from .models import Dasar

        self.fields["dasar"].choices = [("", "Semua (langsung & PJ sekolah)")] + list(Dasar.choices)


class TahapForm(forms.ModelForm):
    peran = forms.ChoiceField(label="Peran yang boleh memutuskan", required=False)

    class Meta:
        model = TahapPersetujuan
        fields = ["urutan", "nama", "peran", "pengguna", "nominal_minimal"]
        widgets = {"pengguna": forms.CheckboxSelectMultiple}

    def __init__(self, *args, sekolah=None, **kwargs):
        from apps.akun.models import Peran
        from apps.rencana.forms import staf_sekolah

        super().__init__(*args, **kwargs)
        self.fields["peran"].choices = [("", "— Tidak berdasarkan peran —")] + [
            (p.value, p.label) for p in Peran if p != Peran.SUPER_ADMIN]
        self.fields["pengguna"].queryset = staf_sekolah(sekolah).select_related("profil")
        self.fields["nominal_minimal"].required = False
        self.fields["pengguna"].label_from_instance = lambda u: (
            f"{u.get_full_name() or u.username}" + (f" · {u.profil.jabatan}" if u.profil.jabatan else ""))

    def clean_nominal_minimal(self):
        return self.cleaned_data.get("nominal_minimal") or 0

    def clean(self):
        d = super().clean()
        if not d.get("peran") and not d.get("pengguna"):
            raise forms.ValidationError("Pilih peran atau minimal satu orang yang boleh memutuskan tahap ini.")
        return d


class BonusForm(forms.ModelForm):
    class Meta:
        model = BonusCapaian
        fields = ["jumlah_minimal", "jenis", "nominal"]


class PengaturanView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = "insentif.change_skemainsentif"

    def skema(self):
        s, _ = SkemaInsentif.objects.get_or_create(periode=self.periode, defaults={"is_aktif": False})
        return s

    def render_halaman(self, skema, form=None, form_aturan=None, form_bonus=None, form_tahap=None):
        return render(self.request, "insentif/pengaturan.html", {
            "sekolah": self.sekolah, "periode": self.periode, "skema": skema,
            "form": form or _gaya(SkemaForm(instance=skema)),
            "form_aturan": form_aturan or _gaya(AturanForm(sekolah=self.sekolah, periode=self.periode)),
            "form_bonus": form_bonus or _gaya(BonusForm()),
            "form_tahap": form_tahap or _gaya(TahapForm(sekolah=self.sekolah,
                                                        initial={"urutan": skema.tahap.count() + 1})),
            "aturan": skema.aturan.select_related("jurusan", "gelombang"), "bonus": skema.bonus.all(),
            "tahap": skema.tahap.prefetch_related("pengguna"),
        })

    def get(self, request):
        return self.render_halaman(self.skema())

    def post(self, request):
        skema = self.skema()
        bagian = request.POST.get("bagian")
        if bagian == "aturan":
            f = _gaya(AturanForm(request.POST, sekolah=self.sekolah, periode=self.periode))
            if not f.is_valid():
                return self.render_halaman(skema, form_aturan=f)
            f.instance.skema = skema
            f.save()
            messages.success(request, "Aturan nominal ditambahkan.")
        elif bagian == "bonus":
            f = _gaya(BonusForm(request.POST))
            if not f.is_valid():
                return self.render_halaman(skema, form_bonus=f)
            f.instance.skema = skema
            f.save()
            messages.success(request, "Bonus capaian ditambahkan.")
        elif bagian == "tahap":
            f = _gaya(TahapForm(request.POST, sekolah=self.sekolah))
            if not f.is_valid():
                return self.render_halaman(skema, form_tahap=f)
            f.instance.skema = skema
            f.save()
            messages.success(request, "Tahap persetujuan ditambahkan.")
        elif bagian == "hapus_tahap":
            TahapPersetujuan.objects.filter(skema=skema, pk=request.POST.get("pk")).delete()
            messages.success(request, "Tahap persetujuan dihapus.")
        elif bagian == "hapus_aturan":
            AturanInsentif.objects.filter(skema=skema, pk=request.POST.get("pk")).delete()
            messages.success(request, "Aturan dihapus.")
        elif bagian == "hapus_bonus":
            BonusCapaian.objects.filter(skema=skema, pk=request.POST.get("pk")).delete()
            messages.success(request, "Bonus dihapus.")
        else:
            f = _gaya(SkemaForm(request.POST, instance=skema))
            if not f.is_valid():
                return self.render_halaman(skema, form=f)
            f.save()
            messages.success(request, "Skema insentif disimpan. Nominal klaim yang belum disetujui dihitung ulang.")
        return redirect("insentif:pengaturan")


# ------------------------------------------------------------------ rekap & pencairan


class PencairanForm(forms.Form):
    metode = forms.ChoiceField(label="Metode", choices=PencairanInsentif.Metode.choices)
    tanggal = forms.DateField(label="Tanggal", initial=timezone.localdate,
                              widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    keterangan = forms.CharField(label="Keterangan", max_length=200, required=False,
                                 help_text="Mis. no. rekening tujuan / nama penerima tunai.")
    bukti = forms.FileField(label="Bukti transfer / tanda terima (JPG/PNG/PDF)", required=False)

    def clean_bukti(self):
        f = self.cleaned_data.get("bukti")
        if f:
            try:
                validasi_berkas(f)
            except ValidationError as e:
                raise forms.ValidationError(e.messages)
        return f


def rekap_perekrut(sekolah, periode):
    """Perekrut yang punya klaim aktif, beserta ringkasan jumlah & nominal per status."""
    qs = (Perekrut.objects.for_sekolah(sekolah).filter(periode=periode)
          .annotate(n_klaim=Count("klaim", filter=~Q(klaim__status__in=[StatusKlaim.BATAL, StatusKlaim.DITOLAK])),
                    n_bayar=Count("klaim", filter=Q(klaim__status=StatusKlaim.DIBAYAR)),
                    n_setuju=Count("klaim", filter=Q(klaim__status=StatusKlaim.DISETUJUI)))
          .filter(n_klaim__gt=0).order_by("-n_bayar", "-n_setuju", "nama"))
    return [{"perekrut": p, "ring": layanan.ringkasan(KlaimInsentif.objects.filter(perekrut=p))} for p in qs]


class RekapView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = "insentif.view_klaiminsentif"

    def get(self, request):
        return render(request, "insentif/rekap.html", {
            "sekolah": self.sekolah, "periode": self.periode, "rekap": rekap_perekrut(self.sekolah, self.periode),
            "pencairan": PencairanInsentif.objects.for_sekolah(self.sekolah).filter(periode=self.periode)
            .select_related("perekrut", "petugas")[:50],
        })


class PencairanView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = "insentif.setujui_klaim"

    def perekrut(self, pk):
        return get_object_or_404(Perekrut.objects.for_sekolah(self.sekolah).filter(periode=self.periode), pk=pk)

    def render_halaman(self, p, form):
        klaim = KlaimInsentif.objects.filter(perekrut=p, status=StatusKlaim.DISETUJUI).select_related("calon")
        return render(self.request, "insentif/pencairan.html", {
            "sekolah": self.sekolah, "perekrut": p, "klaim_list": klaim, "form": form,
            "total": sum(k.nominal for k in klaim)})

    def get(self, request, pk):
        return self.render_halaman(self.perekrut(pk), _gaya(PencairanForm()))

    def post(self, request, pk):
        p = self.perekrut(pk)
        form = _gaya(PencairanForm(request.POST, request.FILES))
        if not form.is_valid():
            return self.render_halaman(p, form)
        dipilih = KlaimInsentif.objects.filter(perekrut=p, pk__in=request.POST.getlist("klaim"))
        d = form.cleaned_data
        try:
            pc = layanan.catat_pencairan(p, list(dipilih), request.user, d["metode"], d["tanggal"], d["keterangan"],
                                         d.get("bukti"))
        except ValidationError as e:
            form.add_error(None, e)
            return self.render_halaman(p, form)
        messages.success(request, f"Pencairan {layanan.rp(pc.total)} untuk {p.nama} tercatat.")
        return redirect("insentif:rekap")


class EksporView(SekolahScopedMixin, PeriodeAktifMixin, View):
    permission_required = "insentif.view_klaiminsentif"

    def get(self, request):
        from apps.core.tabel import buat_xlsx

        baris = [[k.perekrut.nama, k.perekrut.get_kategori_display(), k.calon.nama,
                  k.calon.jurusan_minat_1.kode if k.calon.jurusan_minat_1_id else "", k.get_status_display(),
                  k.tgl_pemicu.strftime("%d/%m/%Y") if k.tgl_pemicu else "", k.nominal_dasar, k.nominal_bonus, k.nominal,
                  k.get_konfirmasi_display(), k.rincian,
                  k.pencairan.tanggal.strftime("%d/%m/%Y") if k.pencairan_id else ""]
                 for k in KlaimInsentif.objects.for_sekolah(self.sekolah).filter(periode=self.periode)
                 .select_related("perekrut", "calon", "calon__jurusan_minat_1", "pencairan").order_by("perekrut__nama")]
        data = buat_xlsx("Insentif", ["Perekrut", "Kategori", "Siswa", "Jurusan", "Status", "Syarat tercapai",
                                      "Nominal dasar", "Bonus", "Total", "Konfirmasi orang tua", "Rincian",
                                      "Tanggal dibayar"],
                         [f"Rekap insentif perekrut {self.periode.nama} · diunduh {timezone.localdate():%d/%m/%Y}"],
                         contoh=baris)
        resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = f'attachment; filename="insentif-{self.sekolah.slug}.xlsx"'
        return resp


# ------------------------------------------------------------------ kewajiban rekrut guru


class KewajibanView(SekolahScopedMixin, PeriodeAktifMixin, View):
    """Rekap kewajiban guru sertifikasi: siswa tervalidasi, kekurangan, dan penggantian."""

    permission_required = "insentif.view_klaiminsentif"

    def get(self, request):
        from .kewajiban import rekap_kewajiban, siapkan_perekrut_guru

        skema = SkemaInsentif.objects.filter(periode=self.periode).first()
        siapkan_perekrut_guru(self.periode)
        rekap = rekap_kewajiban(self.periode, skema) if skema else []
        if request.GET.get("format") == "xlsx":
            from apps.core.tabel import buat_xlsx

            baris = [[b.user.get_full_name() or b.user.username, b.user.profil.jabatan, b.target, b.n_sah,
                      len(b.proses), b.kurang, b.penggantian, ", ".join(k.calon.nama for k in b.sah)] for b in rekap]
            data = buat_xlsx("Kewajiban", ["Guru", "Jabatan", "Target", "Siswa sah", "Masih diproses", "Kurang",
                                           "Penggantian (Rp)", "Nama siswa sah"],
                             [f"Kewajiban rekrut {self.periode.nama} per {timezone.localdate():%d/%m/%Y} "
                              "(angka sementara sampai periode berakhir)"], contoh=baris)
            resp = HttpResponse(data, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            resp["Content-Disposition"] = f'attachment; filename="kewajiban-rekrut-{self.sekolah.slug}.xlsx"'
            return resp
        return render(request, "insentif/kewajiban.html", {
            "sekolah": self.sekolah, "periode": self.periode, "skema": skema, "rekap": rekap,
            "total_penggantian": sum(b.penggantian for b in rekap),
            "n_terpenuhi": sum(1 for b in rekap if b.terpenuhi),
        })


class KewajibanSayaView(SekolahScopedMixin, PeriodeAktifMixin, View):
    """Halaman guru sendiri: progres kewajiban, link/QR pribadi, dan status tiap siswa."""

    def get(self, request):
        from apps.core.qr import qr_data_uri

        from .kewajiban import alasan_belum_sah, rekap_kewajiban, siapkan_perekrut_guru

        profil = getattr(request.user, "profil", None)
        if not profil or not profil.wajib_rekrut:
            raise Http404("Akun Anda tidak ditandai wajib membawa siswa.")
        skema = SkemaInsentif.objects.filter(periode=self.periode).first()
        siapkan_perekrut_guru(self.periode)
        baris = rekap_kewajiban(self.periode, skema, user=request.user)[0] if skema else None
        prk = baris.perekrut if baris else None
        link = url_absolut(request, prk.path_minat) if prk else ""
        return render(request, "insentif/kewajiban_saya.html", {
            "sekolah": self.sekolah, "periode": self.periode, "skema": skema, "b": baris, "perekrut": prk,
            "link_ref": link, "qr_uri": qr_data_uri(link, box_size=6) if link else "",
            "link_dashboard": url_absolut(request, prk.path_dashboard) if prk else "",
            "belum": [(k, alasan_belum_sah(skema, k)) for k in (baris.proses + baris.tidak_sah)] if baris else [],
        })
