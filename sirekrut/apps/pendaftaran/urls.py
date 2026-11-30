from django.urls import path

from . import views

app_name = "pendaftaran"

urlpatterns = [
    path("", views.PendaftaranListView.as_view(), name="list"),
    path("cari/", views.CariNomorView.as_view(), name="cari"),
    path("export.xlsx", views.ExportPendaftarView.as_view(), name="export"),
    path("<int:pk>/", views.PendaftaranDetailView.as_view(), name="detail"),
    path("<int:pk>/status/", views.UbahStatusView.as_view(), name="ubah_status"),
    path("<int:pk>/kartu/", views.KartuPanelView.as_view(), name="kartu"),
    path("<int:pk>/hapus/", views.PendaftaranDeleteView.as_view(), name="hapus"),
    path("berkas/<int:pk>/", views.BerkasPanelView.as_view(), name="berkas"),
    path("berkas/<int:pk>/verifikasi/", views.VerifikasiBerkasView.as_view(), name="verifikasi_berkas"),
]
