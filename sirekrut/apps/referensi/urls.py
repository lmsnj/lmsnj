from django.urls import path

from . import views, views_relawan

app_name = "referensi"

urlpatterns = [
    path("", views.PerekrutListView.as_view(), name="list"),
    path("tambah/", views.PerekrutCreateView.as_view(), name="tambah"),
    path("pengajuan/", views_relawan.PengajuanListView.as_view(), name="pengajuan"),
    path("pengajuan/aksi/", views_relawan.PengajuanAksiView.as_view(), name="pengajuan_aksi"),
    path("<int:pk>/", views.PerekrutDetailView.as_view(), name="detail"),
    path("<int:pk>/ubah/", views.PerekrutUpdateView.as_view(), name="ubah"),
    path("<int:pk>/hapus/", views.PerekrutDeleteView.as_view(), name="hapus"),
    path("<int:pk>/qr.png", views.PerekrutQRView.as_view(), name="qr"),
    path("<int:pk>/ganti-token/", views.PerekrutGantiTokenView.as_view(), name="ganti_token"),
    path("<int:pk>/buat-akun/", views.PerekrutBuatAkunView.as_view(), name="buat_akun"),
]
