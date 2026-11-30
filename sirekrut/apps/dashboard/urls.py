from django.urls import path

from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.LaporanView.as_view(), name="laporan"),
    path("cetak/", views.LaporanCetakView.as_view(), name="cetak"),
    path("excel/", views.LaporanExcelView.as_view(), name="excel"),
]
