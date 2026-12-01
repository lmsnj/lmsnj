from django.urls import path

from . import views_impor as v

app_name = "impor"

urlpatterns = [
    path("", v.PusatImporView.as_view(), name="pusat"),
    path("<slug:kode>/", v.ImporView.as_view(), name="jenis"),
    path("<slug:kode>/template.<str:fmt>", v.ImporTemplateView.as_view(), name="template"),
]
