from django.urls import path

from . import views

urlpatterns = [
    path("access/", views.AccessMatrixView.as_view(), name="access-matrix"),
    path("access/me/", views.MyAccessView.as_view(), name="access-me"),
]
