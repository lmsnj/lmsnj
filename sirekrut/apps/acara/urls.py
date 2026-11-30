from django.urls import path

from . import views

app_name = "acara"

urlpatterns = [
    path("", views.AcaraListView.as_view(), name="list"),
    path("tambah/", views.AcaraCreateView.as_view(), name="tambah"),
    path("<int:pk>/", views.AcaraDetailView.as_view(), name="detail"),
    path("<int:pk>/ubah/", views.AcaraUpdateView.as_view(), name="ubah"),
    path("<int:pk>/hapus/", views.AcaraDeleteView.as_view(), name="hapus"),
    path("<int:pk>/qr-<str:jenis>.png", views.AcaraQRView.as_view(), name="qr"),
    path("<int:pk>/cetak-<str:jenis>/", views.AcaraCetakView.as_view(), name="cetak"),
    path("<int:pk>/wa-terima-kasih/", views.WATerimaKasihView.as_view(), name="wa_terima_kasih"),
    path("peserta/<int:pk>/hadir/", views.PesertaHadirView.as_view(), name="peserta_hadir"),
    path("peserta/<int:pk>/wa-terkirim/", views.TandaiWATerkirimView.as_view(), name="peserta_wa_terkirim"),
]
