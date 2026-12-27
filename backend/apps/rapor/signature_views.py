"""API tanda tangan & stempel digital (RPT-K01..K03): /api/rapor/signature-images/."""

from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.schools.context import require_school

from . import printing, services, signatures
from .access import OperatorWrite, RaporAccess
from .models import ClassGroup, Signatory, SignatureImage, SignatureKind

MAX_ITEMS = 50


def serialize(item):
    return {
        "id": item.id,
        "kind": item.kind,
        "kind_label": item.get_kind_display(),
        "name": item.name,
        "is_active": item.is_active,
        "uploaded_by": item.uploaded_by.full_name if item.uploaded_by else "",
        "updated_at": item.updated_at,
    }


def suggested_names(school):
    """Nama yang biasa tercetak sebagai penanda tangan: Kepala Sekolah (LMS & Penanda Tangan) dan wali kelas rombel."""
    names = []
    position = printing.template_for(school)["options"]["headmaster_position"]
    leader = services.lms_signatory(school, position)
    if leader:
        names.append({"name": leader.name, "role": position})
    for item in Signatory.objects.filter(school=school).order_by("-starts_on"):
        names.append({"name": item.name, "role": item.position})
    homerooms = (
        ClassGroup.objects.filter(school=school, homeroom_teacher__isnull=False)
        .values_list("homeroom_teacher__full_name", flat=True)
        .distinct()
    )
    names += [{"name": name, "role": "Wali kelas"} for name in sorted(homerooms)]
    seen, result = set(), []
    for item in names:
        key = signatures.name_key(item["name"])
        if key and key not in seen:
            seen.add(key)
            result.append(item)
    return result


def _bool(value, default):
    if value is None or value == "":
        return default
    return str(value).lower() in ("1", "true", "ya", "on")


class SignatureImagesView(APIView):
    """GET: daftar + saran nama. POST (multipart kind, name, image, remove_background): unggah / ganti gambar."""

    permission_classes = [OperatorWrite]

    def get(self, request):
        school = require_school(request)
        items = SignatureImage.objects.filter(school=school).select_related("uploaded_by")
        return Response({"items": [serialize(i) for i in items], "names": suggested_names(school)})

    def post(self, request):
        school = require_school(request)
        kind = request.data.get("kind")
        if kind not in SignatureKind.values:
            raise ValidationError({"kind": "Pilih tanda tangan atau stempel."})
        name = " ".join((request.data.get("name") or "").split()) if kind == SignatureKind.SIGNATURE else ""
        if kind == SignatureKind.SIGNATURE and not name:
            raise ValidationError({"name": "Isi nama penanda tangan persis seperti tercetak di dokumen."})
        if len(name) > 150:
            raise ValidationError({"name": "Nama maksimal 150 karakter."})
        upload = request.FILES.get("image")
        if upload is None:
            raise ValidationError({"image": "Pilih file gambar."})
        content = signatures.process(upload, _bool(request.data.get("remove_background"), True), kind)
        existing = next(
            (i for i in SignatureImage.objects.filter(school=school, kind=kind)
             if signatures.name_key(i.name) == signatures.name_key(name)),
            None,
        )  # fmt: skip
        if existing is None and SignatureImage.objects.filter(school=school).count() >= MAX_ITEMS:
            raise ValidationError({"detail": f"Maksimal {MAX_ITEMS} gambar per sekolah."})
        item = existing or SignatureImage(school=school, kind=kind)
        old_file = existing.image.name if existing else ""
        item.name = name
        item.is_active = True
        item.uploaded_by = request.user
        item.image.save(content.name, content, save=False)
        try:
            with transaction.atomic():
                item.save()
        except IntegrityError:
            item.image.delete(save=False)
            raise ValidationError({"name": "Gambar untuk nama ini sudah ada."})
        if old_file and old_file != item.image.name:
            item.image.storage.delete(old_file)  # gambar lama diganti: hapus dari disk
        return Response(serialize(item), status=201 if existing is None else 200)


class SignatureImageDetailView(APIView):
    """PATCH {is_active?, name?} / DELETE satu gambar."""

    permission_classes = [OperatorWrite]

    def item(self, request, pk):
        return get_object_or_404(SignatureImage, school=require_school(request), pk=pk)

    def patch(self, request, pk):
        item = self.item(request, pk)
        if "is_active" in request.data:
            item.is_active = _bool(request.data.get("is_active"), item.is_active)
        if "name" in request.data and item.kind == SignatureKind.SIGNATURE:
            name = " ".join((request.data.get("name") or "").split())
            if not name:
                raise ValidationError({"name": "Nama penanda tangan wajib diisi."})
            item.name = name[:150]
        try:
            with transaction.atomic():
                item.save()
        except IntegrityError:
            raise ValidationError({"name": "Gambar untuk nama ini sudah ada."})
        return Response(serialize(item))

    def delete(self, request, pk):
        self.item(request, pk).delete()  # file dihapus sinyal post_delete
        return Response(status=204)


class SignatureImageFileView(APIView):
    """GET gambar (pratinjau di Pengaturan). Tidak pernah lewat /media/."""

    permission_classes = [RaporAccess]

    def get(self, request, pk):
        item = get_object_or_404(SignatureImage, school=require_school(request), pk=pk)
        if not item.image:
            raise Http404
        return FileResponse(item.image.open("rb"), content_type="image/png")
