"""Kelola tim sekolah oleh Ketua Humas / Admin Sekolah (SPEC 7.10)."""
from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import ListView

from apps.core.forms import KELAS_INPUT
from apps.core.mixins import SekolahScopedMixin
from apps.core.utils import normalisasi_wa, validasi_no_wa

from .models import Peran

User = get_user_model()
PERAN_SEKOLAH = [(p.value, p.label) for p in Peran if p != Peran.SUPER_ADMIN]


class _AnggotaForm(forms.Form):
    nama = forms.CharField(label="Nama lengkap", max_length=150)
    email = forms.EmailField(label="Email", required=False)
    no_wa = forms.CharField(label="No. WhatsApp", max_length=20, required=False,
                            help_text="Dipakai untuk pengingat tugas & follow-up.")
    jabatan = forms.CharField(label="Jabatan", max_length=100, required=False,
                              help_text="Mis. Waka Kurikulum, Kajur RPL.")
    peran = forms.ChoiceField(label="Peran", choices=PERAN_SEKOLAH)
    wajib_rekrut = forms.BooleanField(label="Wajib membawa siswa (guru sertifikasi)", required=False,
                                      help_text="Mendapat link/QR perekrut & dihitung di laporan Kewajiban Rekrut.")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", KELAS_INPUT)
        self.fields["wajib_rekrut"].widget.attrs["class"] = "h-4 w-4 rounded border-gray-300 text-utama"

    def clean_no_wa(self):
        no = self.cleaned_data.get("no_wa", "")
        if no:
            validasi_no_wa(no)
            return normalisasi_wa(no)
        return ""

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip().lower()
        if email:
            qs = User.objects.filter(email__iexact=email)
            if getattr(self, "user_pk", None):
                qs = qs.exclude(pk=self.user_pk)
            if qs.exists():
                raise forms.ValidationError("Email ini sudah dipakai akun lain.")
        return email


class TambahAnggotaForm(_AnggotaForm):
    username = forms.SlugField(label="Username untuk login", max_length=150,
                               help_text="Huruf kecil/angka/garis bawah, mis. budi_humas.")
    password = forms.CharField(label="Kata sandi awal", widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    field_order = ["nama", "jabatan", "username", "email", "no_wa", "peran", "wajib_rekrut", "password"]

    def clean_username(self):
        u = self.cleaned_data["username"].lower()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("Username sudah dipakai.")
        return u

    def clean_password(self):
        validate_password(self.cleaned_data["password"])
        return self.cleaned_data["password"]


class UbahAnggotaForm(_AnggotaForm):
    is_active = forms.BooleanField(label="Akun aktif (bisa login)", required=False)

    def __init__(self, *args, user_pk=None, **kwargs):
        self.user_pk = user_pk
        super().__init__(*args, **kwargs)
        self.fields["is_active"].widget.attrs["class"] = "h-4 w-4 rounded border-gray-300 text-utama"


class SandiBaruForm(forms.Form):
    password = forms.CharField(label="Kata sandi baru",
                               widget=forms.PasswordInput(attrs={"class": KELAS_INPUT, "autocomplete": "new-password"}))

    def clean_password(self):
        validate_password(self.cleaned_data["password"])
        return self.cleaned_data["password"]


def _siapkan_perekrut(sekolah):
    """Guru wajib rekrut otomatis mendapat link/QR perekrut di periode aktif."""
    if sekolah.periode_aktif:
        from apps.insentif.kewajiban import siapkan_perekrut_guru

        siapkan_perekrut_guru(sekolah.periode_aktif)


def _pisah_nama(nama):
    bagian = nama.strip().split(" ", 1)
    return bagian[0][:150], (bagian[1] if len(bagian) > 1 else "")[:150]


class TimMixin(SekolahScopedMixin):
    def anggota(self):
        return User.objects.filter(profil__sekolah=self.sekolah).select_related("profil").order_by("-is_active",
                                                                                                  "first_name")

    def ambil(self, pk):
        return get_object_or_404(self.anggota(), pk=pk)


class TimListView(TimMixin, ListView):
    permission_required = "akun.view_profil"
    template_name = "akun/tim_list.html"

    def get_queryset(self):
        from apps.core.utils import saring_cari

        return saring_cari(self.anggota(), self.request.GET.get("q"),
                           ["username", "first_name", "last_name", "email", "profil__jabatan"], ["profil__no_wa"])


class TambahAnggotaView(TimMixin, View):
    permission_required = "akun.add_profil"
    judul = "Tambah anggota tim"

    def render_form(self, form):
        return render(self.request, "core/form.html", {"form": form, "judul": self.judul,
                                                       "kembali_url": "/panel/tim/"})

    def get(self, request):
        return self.render_form(TambahAnggotaForm(initial={"peran": Peran.ANGGOTA}))

    def post(self, request):
        form = TambahAnggotaForm(request.POST)
        if not form.is_valid():
            return self.render_form(form)
        d = form.cleaned_data
        depan, belakang = _pisah_nama(d["nama"])
        with transaction.atomic():
            u = User.objects.create_user(username=d["username"], email=d["email"], password=d["password"],
                                         first_name=depan, last_name=belakang)
            profil = u.profil
            profil.peran, profil.sekolah, profil.no_wa, profil.jabatan = d["peran"], self.sekolah, d["no_wa"], d["jabatan"]
            profil.wajib_rekrut = d["wajib_rekrut"]
            profil.save()
        _siapkan_perekrut(self.sekolah)
        messages.success(request, f"Akun {u.username} dibuat. Berikan username & kata sandi awal kepada yang bersangkutan.")
        return redirect("tim:list")


class UbahAnggotaView(TimMixin, View):
    permission_required = "akun.change_profil"

    def render_form(self, form, u):
        return render(self.request, "core/form.html", {"form": form, "judul": f"Ubah anggota: {u.username}",
                                                       "kembali_url": "/panel/tim/"})

    def get(self, request, pk):
        u = self.ambil(pk)
        form = UbahAnggotaForm(user_pk=u.pk, initial={"nama": u.get_full_name(), "email": u.email,
                                                      "no_wa": u.profil.no_wa, "jabatan": u.profil.jabatan,
                                                      "wajib_rekrut": u.profil.wajib_rekrut, "peran": u.profil.peran,
                                                      "is_active": u.is_active})
        return self.render_form(form, u)

    def post(self, request, pk):
        u = self.ambil(pk)
        form = UbahAnggotaForm(request.POST, user_pk=u.pk)
        if not form.is_valid():
            return self.render_form(form, u)
        d = form.cleaned_data
        if u.pk == request.user.pk and (d["peran"] != u.profil.peran or not d["is_active"]):
            form.add_error(None, "Anda tidak bisa mengubah peran atau menonaktifkan akun sendiri.")
            return self.render_form(form, u)
        u.first_name, u.last_name = _pisah_nama(d["nama"])
        u.email, u.is_active = d["email"], d["is_active"]
        u.save()
        u.profil.peran, u.profil.no_wa, u.profil.jabatan = d["peran"], d["no_wa"], d["jabatan"]
        u.profil.wajib_rekrut = d["wajib_rekrut"]
        u.profil.save()
        _siapkan_perekrut(self.sekolah)
        messages.success(request, "Data anggota diperbarui.")
        return redirect("tim:list")


class SandiAnggotaView(TimMixin, View):
    permission_required = "akun.change_profil"

    def get(self, request, pk):
        u = self.ambil(pk)
        return render(request, "core/form.html", {"form": SandiBaruForm(), "judul": f"Atur ulang sandi: {u.username}",
                                                  "kembali_url": "/panel/tim/"})

    def post(self, request, pk):
        u = self.ambil(pk)
        if u.is_superuser:
            raise PermissionDenied
        form = SandiBaruForm(request.POST)
        if not form.is_valid():
            return render(request, "core/form.html", {"form": form, "judul": f"Atur ulang sandi: {u.username}",
                                                      "kembali_url": "/panel/tim/"})
        u.set_password(form.cleaned_data["password"])
        u.save(update_fields=["password"])
        messages.success(request, f"Kata sandi {u.username} diganti.")
        return redirect("tim:list")


# ------------------------------------------------------------------ aksi massal: kirim akun via WA, (non)aktifkan, hapus


def _sandi_acak():
    import secrets

    from .impor import HURUF_SANDI

    return "".join(secrets.choice(HURUF_SANDI) for _ in range(10))


def pesan_akun(request, sekolah, u, sandi):
    from apps.core.utils import url_absolut
    from django.urls import reverse

    return (f"Assalamu'alaikum {u.get_full_name() or u.username}. Berikut akun SIREKRUT {sekolah.nama} Anda:\n"
            f"Alamat: {url_absolut(request, reverse('akun:masuk'))}\nUsername: {u.username}\nSandi: {sandi}\n\n"
            "Setelah masuk, segera ganti sandi lewat menu Ganti sandi (kiri bawah). Jangan bagikan akun ini.")


def alasan_tidak_bisa_hapus(u):
    from apps.insentif.models import PersetujuanKlaim, StatusKlaim

    if PersetujuanKlaim.objects.filter(petugas=u).exists():
        return "pernah memutuskan klaim insentif (jejak keuangan)"
    if u.perekrut_akun.filter(klaim__status__in=[StatusKlaim.DISETUJUI, StatusKlaim.DIBAYAR]).exists():
        return "punya insentif yang sudah disetujui/dibayar"
    return ""


class TimAksiView(TimMixin, View):
    permission_required = "akun.change_profil"

    def post(self, request):
        from apps.core.utils import link_wa

        aksi = request.POST.get("aksi")
        ids = [i for i in request.POST.getlist("pilih") if i.isdigit()]
        target = list(self.anggota().filter(pk__in=ids).exclude(pk=request.user.pk).exclude(is_superuser=True))
        if not target:
            messages.error(request, "Centang minimal satu akun (akun Anda sendiri tidak ikut diproses).")
            return redirect("tim:list")
        if aksi == "wa":
            baris = []
            for u in target:
                sandi = _sandi_acak()
                u.set_password(sandi)
                u.save(update_fields=["password"])
                isi = pesan_akun(request, self.sekolah, u, sandi)
                baris.append({"user": u, "sandi": sandi, "isi": isi, "wa": link_wa(u.profil.no_wa, isi)})
            return render(request, "akun/tim_wa.html", {"baris": baris, "sekolah": self.sekolah})
        if aksi in ("nonaktifkan", "aktifkan"):
            User.objects.filter(pk__in=[u.pk for u in target]).update(is_active=(aksi == "aktifkan"))
            messages.success(request, f"{len(target)} akun di{'aktifkan' if aksi == 'aktifkan' else 'nonaktifkan'}.")
            return redirect("tim:list")
        if aksi in ("hapus", "hapus_konfirmasi"):
            if not request.user.has_perm("akun.delete_profil"):
                raise PermissionDenied("Anda tidak berhak menghapus akun.")
            boleh = [u for u in target if not alasan_tidak_bisa_hapus(u)]
            tolak = [(u, alasan_tidak_bisa_hapus(u)) for u in target if alasan_tidak_bisa_hapus(u)]
            if aksi == "hapus":
                return render(request, "akun/tim_hapus.html", {"boleh": boleh, "tolak": tolak, "sekolah": self.sekolah})
            nama = ", ".join(u.username for u in boleh)
            User.objects.filter(pk__in=[u.pk for u in boleh]).delete()
            if boleh:
                messages.success(request, f"{len(boleh)} akun dihapus: {nama}.")
            for u, alasan in tolak:
                messages.warning(request, f"{u.username} tidak dihapus ({alasan}); dinonaktifkan saja.")
                User.objects.filter(pk=u.pk).update(is_active=False)
            return redirect("tim:list")
        return redirect("tim:list")
