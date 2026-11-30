from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import ListView, TemplateView

from apps.core.forms import KELAS_INPUT, TailwindFormMixin
from apps.core.mixins import SekolahScopedMixin
from apps.core.utils import normalisasi_wa, validasi_no_wa
from apps.sekolah.models import Sekolah

from . import gateway, registry, wa
from .models import LogPesan, TemplatePesan
from .pesan_default import TEMPLATE_BAWAAN


def _objek(view, jenis, pk):
    j = registry.ambil(jenis)
    if j is None:
        raise Http404
    if not view.request.user.has_perms(j.izin):
        raise PermissionDenied
    obj = get_object_or_404(j.model.objects.filter(sekolah=view.sekolah), pk=pk)
    nomor, isi, kode = j.susun(obj, view.request)
    if not nomor or not isi:
        raise Http404("Nomor WA atau isi pesan kosong.")
    return j, obj, nomor, isi, kode


class BukaWAView(SekolahScopedMixin, View):
    """Mode link: catat ke LogPesan lalu arahkan ke wa.me (pesan sudah terisi)."""

    def get(self, request, jenis, pk):
        j, obj, nomor, isi, kode = _objek(self, jenis, pk)
        url = wa.catat_link(self.sekolah, nomor, isi, kode=kode, terkait=obj, oleh=request.user)
        if j.setelah:
            j.setelah(obj, request, None)
        return HttpResponseRedirect(url)


class KirimWAView(SekolahScopedMixin, View):
    """Mode gateway: masukkan pesan ke antrian (dikirim `manage.py kirim_wa`)."""

    def post(self, request, jenis, pk):
        if not self.sekolah.is_gateway_wa:
            raise PermissionDenied("Mode gateway belum aktif.")
        j, obj, nomor, isi, kode = _objek(self, jenis, pk)
        log = wa.antrikan(self.sekolah, nomor, isi, kode=kode, terkait=obj, oleh=request.user)
        if j.setelah:
            j.setelah(obj, request, log)
        if request.headers.get("HX-Request"):
            return HttpResponse('<span class="text-xs font-semibold text-emerald-700">✓ Masuk antrian WA</span>')
        messages.success(request, "Pesan WA masuk antrian dan akan dikirim otomatis.")
        return redirect(request.META.get("HTTP_REFERER") or "core:beranda")


# ---------------------------------------------------------------- Kirim massal


def _pendaftar_diterima(sekolah, pk):
    from apps.pendaftaran.models import Pendaftaran

    return Pendaftaran.objects.filter(sekolah=sekolah, periode=sekolah.periode_aktif,
                                      status="diterima").order_by("no_pendaftaran")


def _peserta_hadir(sekolah, pk):
    from apps.acara.models import PesertaAcara

    return PesertaAcara.objects.filter(sekolah=sekolah, acara_id=pk, hadir=True).select_related("calon", "acara")


# nama: (judul, jenis registry, kode template, fungsi queryset(sekolah, pk))
MASSAL = {
    "daftar_ulang": ("Pengingat daftar ulang", "pendaftaran_daftar_ulang", "pengingat_daftar_ulang",
                     _pendaftar_diterima),
    "terima_kasih_acara": ("WA terima kasih + ajakan daftar", "peserta_terima_kasih", "terima_kasih_acara",
                           _peserta_hadir),
}


class KirimMassalView(SekolahScopedMixin, TemplateView):
    template_name = "notifikasi/massal.html"

    def dispatch(self, request, *args, **kwargs):
        self.massal = MASSAL.get(kwargs["nama"])
        if self.massal is None:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def daftar(self):
        return list(self.massal[3](self.sekolah, self.kwargs.get("pk")))

    def get(self, request, *args, **kwargs):
        if not request.user.has_perms(registry.ambil(self.massal[1]).izin):
            raise PermissionDenied
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        sudah = set(LogPesan.objects.filter(sekolah=self.sekolah, kode=self._kode())
                    .exclude(status__in=["gagal", "batal"]).values_list("object_id", flat=True))
        ctx.update(judul=self.massal[0], jenis=self.massal[1], baris=[(o, o.pk in sudah) for o in self.daftar()],
                   gateway=self.sekolah.is_gateway_wa)
        return ctx

    def _kode(self):
        return self.massal[2]

    def post(self, request, *args, **kwargs):
        j = registry.ambil(self.massal[1])
        if not request.user.has_perms(j.izin) or not self.sekolah.is_gateway_wa:
            raise PermissionDenied
        jumlah = 0
        for obj in self.daftar():
            if wa.sudah_dikirim_hari_ini(obj, self._kode()):
                continue
            nomor, isi, kode = j.susun(obj, request)
            if nomor and isi and wa.antrikan(self.sekolah, nomor, isi, kode=kode, terkait=obj, oleh=request.user):
                if j.setelah:
                    j.setelah(obj, request, None)
                jumlah += 1
        messages.success(request, f"{jumlah} pesan masuk antrian (jeda {self.sekolah.wa_jeda_detik} detik antar pesan).")
        return redirect(request.path)


# ---------------------------------------------------------------- Template pesan


class TemplateListView(SekolahScopedMixin, TemplateView):
    permission_required = "notifikasi.atur_wa"
    template_name = "notifikasi/template_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        milik = dict(TemplatePesan.objects.for_sekolah(self.sekolah).values_list("kode", "isi"))
        ctx["daftar"] = [{"kode": k, "label": v[0], "placeholder": v[1], "isi": milik.get(k, v[2]),
                          "diubah": k in milik} for k, v in TEMPLATE_BAWAAN.items()]
        return ctx


class TemplateForm(forms.Form):
    isi = forms.CharField(label="Isi pesan", widget=forms.Textarea(attrs={"rows": 7, "class": KELAS_INPUT}),
                          max_length=2000)


CONTOH = {"nama": "Ahmad Fauzi", "wali": "Bapak Fauzi", "jurusan": " di jurusan Rekayasa Perangkat Lunak",
          "no_pendaftaran": "SPMB-2027-0001", "link": "https://contoh.id/s/sekolah/", "acara": "Pelatihan Desain",
          "tanggal": "12 Februari 2027", "tugas": "Sebar brosur ber-QR", "tenggat": "31 Maret 2027",
          "keadaan": "tenggat 2 hari lagi", "status": "Proses", "jumlah": "3",
          "daftar_calon": "• Ahmad (MTs A)\n• Siti (SMP B)", "link_dashboard": "https://contoh.id/s/sekolah/perekrut/xxx/",
          "daftar_berkas": "Pas foto (buram)"}


class TemplateUbahView(SekolahScopedMixin, View):
    permission_required = "notifikasi.atur_wa"

    def dispatch(self, request, *args, **kwargs):
        if kwargs["kode"] not in TEMPLATE_BAWAAN:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def render_form(self, form):
        kode = self.kwargs["kode"]
        label, placeholder, bawaan = TEMPLATE_BAWAAN[kode]
        teks = form["isi"].value() or bawaan
        try:
            pratinjau = teks.format_map(wa._Kosong(str, {**CONTOH, "sekolah": self.sekolah.nama}))
        except (ValueError, IndexError):
            pratinjau = "(format pesan tidak valid)"
        return render(self.request, "notifikasi/template_form.html", {
            "form": form, "kode": kode, "label": label, "placeholder": placeholder, "bawaan": bawaan,
            "pratinjau": pratinjau, "sekolah": self.sekolah})

    def get(self, request, kode):
        tpl = TemplatePesan.objects.for_sekolah(self.sekolah).filter(kode=kode).first()
        return self.render_form(TemplateForm(initial={"isi": tpl.isi if tpl else TEMPLATE_BAWAAN[kode][2]}))

    def post(self, request, kode):
        if "kembalikan" in request.POST:
            TemplatePesan.objects.for_sekolah(self.sekolah).filter(kode=kode).delete()
            messages.success(request, "Template dikembalikan ke teks bawaan.")
            return redirect("notifikasi:template_list")
        form = TemplateForm(request.POST)
        if form.is_valid():
            isi = form.cleaned_data["isi"]
            try:
                isi.format_map(wa._Kosong(str))
            except (ValueError, IndexError):
                form.add_error("isi", "Kurung kurawal { } tidak seimbang. Gunakan placeholder seperti {nama}.")
            else:
                TemplatePesan.objects.update_or_create(sekolah=self.sekolah, kode=kode, defaults={"isi": isi})
                messages.success(request, "Template pesan disimpan.")
                return redirect("notifikasi:template_list")
        return self.render_form(form)


# ---------------------------------------------------------------- Pengaturan WA & log


class PengaturanWAForm(TailwindFormMixin, forms.ModelForm):
    wa_token = forms.CharField(label="Token gateway", required=False,
                               widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
                               help_text="Kosongkan bila tidak ingin mengubah token tersimpan.")
    hapus_token = forms.BooleanField(label="Hapus token tersimpan", required=False)

    class Meta:
        model = Sekolah
        fields = ["wa_mode", "wa_gateway", "wa_gateway_url", "wa_jeda_detik", "wa_batas_harian"]

    def clean_wa_jeda_detik(self):
        v = self.cleaned_data["wa_jeda_detik"]
        if v < 5:
            raise forms.ValidationError("Jeda minimal 5 detik agar nomor tidak diblokir.")
        return v

    def clean(self):
        d = super().clean()
        token_ada = d.get("wa_token") or (self.instance.wa_token and not d.get("hapus_token"))
        if d.get("wa_mode") == Sekolah.WaMode.GATEWAY and not token_ada:
            self.add_error("wa_token", "Mode gateway membutuhkan token dari penyedia (Fonnte/Wablas).")
        if d.get("wa_mode") == Sekolah.WaMode.GATEWAY and d.get("wa_gateway") == "wablas" and not d.get("wa_gateway_url"):
            self.add_error("wa_gateway_url", "Wablas membutuhkan URL server.")
        return d

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.cleaned_data.get("hapus_token"):
            obj.wa_token = ""
        elif self.cleaned_data.get("wa_token"):
            obj.wa_token = self.cleaned_data["wa_token"]
        if commit:
            obj.save()
        return obj


class PengaturanWAView(SekolahScopedMixin, View):
    permission_required = "notifikasi.atur_wa"
    template_name = "notifikasi/pengaturan.html"

    def ctx(self, form, **kw):
        return {"form": form, "sekolah": self.sekolah, "terkirim_hari_ini": wa.terkirim_hari_ini(self.sekolah),
                "antri": LogPesan.objects.for_sekolah(self.sekolah).filter(status="antri").count(), **kw}

    def get(self, request):
        return render(request, self.template_name, self.ctx(PengaturanWAForm(instance=self.sekolah)))

    def post(self, request):
        if "uji" in request.POST:
            no = request.POST.get("no_uji", "")
            try:
                validasi_no_wa(no)
                gateway.kirim(self.sekolah, normalisasi_wa(no),
                              f"Pesan uji dari SIREKRUT – {self.sekolah.nama}. Gateway WA berfungsi.")
                messages.success(request, "Pesan uji terkirim. Cek WhatsApp nomor tujuan.")
            except Exception as e:  # tampilkan alasan apa pun ke admin
                messages.error(request, f"Pesan uji gagal: {e}")
            return redirect("notifikasi:pengaturan")
        form = PengaturanWAForm(request.POST, instance=self.sekolah)
        if form.is_valid():
            form.save()
            messages.success(request, "Pengaturan WhatsApp disimpan.")
            return redirect("notifikasi:pengaturan")
        return render(request, self.template_name, self.ctx(form))


class LogPesanView(SekolahScopedMixin, ListView):
    model = LogPesan
    permission_required = "notifikasi.view_logpesan"
    template_name = "notifikasi/log.html"
    paginate_by = 50

    def get_queryset(self):
        qs = super().get_queryset().select_related("dibuat_oleh")
        st = self.request.GET.get("status")
        if st in LogPesan.Status.values:
            qs = qs.filter(status=st)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_choices"] = LogPesan.Status.choices
        return ctx


class AksiLogView(SekolahScopedMixin, View):
    permission_required = "notifikasi.atur_wa"

    def post(self, request, pk, aksi):
        log = get_object_or_404(LogPesan.objects.for_sekolah(self.sekolah), pk=pk)
        if aksi == "batal" and log.status == LogPesan.Status.ANTRI:
            log.status = LogPesan.Status.BATAL
        elif aksi == "ulang" and log.status in (LogPesan.Status.GAGAL, LogPesan.Status.BATAL) \
                and log.mode == LogPesan.Mode.GATEWAY:
            log.status, log.percobaan, log.dijadwalkan, log.galat = LogPesan.Status.ANTRI, 0, timezone.now(), ""
        else:
            raise Http404
        log.save()
        return redirect(request.META.get("HTTP_REFERER") or reverse("notifikasi:log"))

