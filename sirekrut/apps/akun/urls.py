from django.urls import path

from . import views

app_name = "akun"

urlpatterns = [
    path("masuk/", views.MasukView.as_view(), name="masuk"),
    path("keluar/", views.KeluarView.as_view(), name="keluar"),
    path("ganti-sandi/", views.GantiSandiView.as_view(), name="ganti_sandi"),
]
