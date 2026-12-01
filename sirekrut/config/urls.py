from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from apps.core import favicon
from apps.core.views import root

admin.site.site_header = "SIREKRUT – Administrasi Sistem"
admin.site.site_title = "SIREKRUT"
admin.site.index_title = "Administrasi"

urlpatterns = [
    path("", root, name="root"),
    path("favicon.ico", favicon.favicon_ico),
    path("favicon.svg", favicon.favicon_bawaan, name="favicon"),
    path("favicon/<slug:slug>.svg", favicon.favicon_sekolah, name="favicon_sekolah"),
    path("akun/", include("apps.akun.urls")),
    path("panel/impor/", include("apps.core.urls_impor")),
    path("panel/", include("apps.core.urls")),
    path("panel/", include("apps.sekolah.urls")),
    path("panel/rencana/", include("apps.rencana.urls")),
    path("panel/promosi/", include("apps.promosi.urls")),
    path("panel/calon/", include("apps.calon.urls")),
    path("panel/perekrut/", include("apps.referensi.urls")),
    path("panel/insentif/", include("apps.insentif.urls")),
    path("panel/acara/", include("apps.acara.urls")),
    path("panel/pendaftaran/", include("apps.pendaftaran.urls")),
    path("panel/laporan/", include("apps.dashboard.urls")),
    path("panel/whatsapp/", include("apps.notifikasi.urls")),
    path("panel/tim/", include("apps.akun.urls_tim")),
    path("panel/langganan/", include("apps.langganan.urls")),
    path("s/<slug:slug>/", include("apps.sekolah.urls_publik")),
    path(settings.ADMIN_URL, admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
