"""URL publik per sekolah: /s/<slug>/..."""
from django.urls import path

from apps.acara import views_publik as acara_publik
from apps.calon import views_publik as calon_publik
from apps.pendaftaran import views_publik as daftar
from apps.insentif import views_publik as insentif_publik
from apps.referensi import views_relawan
from apps.referensi.views import DashboardPerekrutView

from . import views

app_name = "publik"

urlpatterns = [
    path("", views.HalamanSekolahView.as_view(), name="halaman_sekolah"),
    path("minat/", calon_publik.MinatView.as_view(), name="minat"),
    path("minat/terima-kasih/", calon_publik.TerimaKasihView.as_view(), name="minat_terima_kasih"),
    path("daftar/", daftar.DaftarMulaiView.as_view(), name="daftar"),
    path("daftar/langkah-<int:n>/", daftar.LangkahView.as_view(), name="daftar_langkah"),
    path("daftar/lanjut/<str:token>/", daftar.LanjutDraftView.as_view(), name="daftar_lanjut"),
    path("daftar/selesai/<str:no>/", daftar.SelesaiView.as_view(), name="daftar_selesai"),
    path("daftar/berkas/<int:pk>/", daftar.BerkasPublikView.as_view(), name="daftar_berkas"),
    path("status/", daftar.CekStatusView.as_view(), name="cek_status"),
    path("kartu/<str:no>/", daftar.KartuView.as_view(), name="kartu"),
    path("perekrut/<str:token>/", DashboardPerekrutView.as_view(), name="perekrut_dashboard"),
    path("perekrut/<str:token>/bukti/<int:pk>/", insentif_publik.BuktiPerekrutView.as_view(), name="perekrut_bukti"),
    path("jadi-perekrut/", views_relawan.DaftarRelawanView.as_view(), name="jadi_perekrut"),
    path("jadi-perekrut/terima-kasih/", views_relawan.TerimaKasihRelawanView.as_view(), name="relawan_terima_kasih"),
    path("konfirmasi/<str:token>/", insentif_publik.KonfirmasiOrangTuaView.as_view(), name="konfirmasi_perekrut"),
    path("acara/", acara_publik.AcaraPublikListView.as_view(), name="acara_list"),
    path("acara/<int:pk>/", acara_publik.AcaraDaftarView.as_view(), name="acara_daftar"),
    path("acara/<int:pk>/terdaftar/", acara_publik.AcaraTerdaftarView.as_view(), name="acara_terdaftar"),
    path("acara/<int:pk>/hadir/<str:token>/", acara_publik.AcaraHadirView.as_view(), name="acara_hadir"),
]
