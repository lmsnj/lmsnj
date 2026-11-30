from django.urls import path

from . import views

app_name = "notifikasi"

urlpatterns = [
    path("", views.PengaturanWAView.as_view(), name="pengaturan"),
    path("template/", views.TemplateListView.as_view(), name="template_list"),
    path("template/<str:kode>/", views.TemplateUbahView.as_view(), name="template_ubah"),
    path("log/", views.LogPesanView.as_view(), name="log"),
    path("log/<int:pk>/<str:aksi>/", views.AksiLogView.as_view(), name="log_aksi"),
    path("buka/<str:jenis>/<int:pk>/", views.BukaWAView.as_view(), name="buka"),
    path("kirim/<str:jenis>/<int:pk>/", views.KirimWAView.as_view(), name="kirim"),
    path("massal/<str:nama>/", views.KirimMassalView.as_view(), name="massal"),
    path("massal/<str:nama>/<int:pk>/", views.KirimMassalView.as_view(), name="massal_pk"),
]
