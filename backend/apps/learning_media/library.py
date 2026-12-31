"""Menyalin media beserta gambarnya, dan mengambil media sekolah ke Pustaka (khusus Super Admin)."""

from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models import Max
from rest_framework.exceptions import ValidationError

from apps.common.files import delete_file

from . import assets as media_assets
from . import schema
from .models import InteractiveMedia, InteractiveMediaAsset, InteractiveMediaShare, InteractiveMediaVersion


def publish_version(media, source, user, note=""):
    """Simpan `source` (sudah diperiksa lengkap) sebagai versi terbit berikutnya."""
    compiled = schema.compile_media(source)
    with transaction.atomic():
        InteractiveMedia.objects.select_for_update().filter(pk=media.pk).first()
        last = media.versions.aggregate(last=Max("number"))["last"] or 0
        version = InteractiveMediaVersion.objects.create(
            media=media,
            number=last + 1,
            source=source,
            content=compiled["content"],
            keys=compiled["keys"],
            required_stations=schema.required_station_ids(source),
            note=note,
            published_by=user,
        )
        # Id yang dibuat otomatis ikut disimpan ke draf, agar progres terikat ke id yang sama.
        media.draft = source
        media.save(update_fields=["draft", "updated_at"])
    return version


def clone_media(source, draft, user, saved_files=None, **fields):
    """Media baru berisi `draft` + salinan file gambarnya. `saved_files` diisi file yang ditulis ke disk,
    agar pemanggil bisa menghapusnya jika transaksinya batal."""
    copy = InteractiveMedia.objects.create(
        description=source.description, draft=draft, created_by=user, **fields
    )
    mapping = {}
    for asset in source.assets.filter(id__in=media_assets.asset_ids(draft)):
        with asset.file.open("rb") as handle:
            clone = InteractiveMediaAsset(
                media=copy, original_filename=asset.original_filename, size=asset.size,
                width=asset.width, height=asset.height, created_by=user,
            )  # fmt: skip
            clone.file.save(asset.original_filename or "gambar.webp", ContentFile(handle.read()), save=True)
        if saved_files is not None:
            saved_files.append(clone.file)
        mapping[asset.id] = clone.id
    if mapping:
        copy.draft = media_assets.remap_assets(draft, mapping)
        copy.save(update_fields=["draft"])
    return copy


def published_media(school):
    """Media terbit milik satu sekolah (draf guru yang belum terbit tidak ikut)."""
    return (
        InteractiveMedia.objects.filter(school=school, versions__isnull=False)
        .distinct()
        .select_related("subject", "created_by")
        .order_by("title", "id")
    )


def in_library(media_ids):
    """Id media sekolah yang salinannya sudah ada di Pustaka."""
    return set(
        InteractiveMedia.objects.filter(school__isnull=True, origin_id__in=media_ids).values_list(
            "origin_id", flat=True
        )
    )


def take_from_school(school, media_ids, target_schools, user):
    """Salin media terbit sekolah ke Pustaka (langsung terbit) lalu bagikan. Semua atau tidak sama sekali;
    media aslinya tidak diubah."""
    items = list(published_media(school).filter(pk__in=media_ids))
    if len(items) != len(set(media_ids)):
        raise ValidationError({"media": "Ada media yang tidak ditemukan atau belum diterbitkan."})
    taken = in_library([item.id for item in items])
    if taken:
        titles = ", ".join(f"“{item.title}”" for item in items if item.id in taken)
        raise ValidationError({"media": f"Sudah ada di Pustaka: {titles}."})
    saved_files, created = [], []
    try:
        with transaction.atomic():
            for item in items:
                created.append(_take(item, school, user, saved_files))
            InteractiveMediaShare.objects.bulk_create(
                InteractiveMediaShare(media=media, school=target)
                for media in created
                for target in target_schools
            )
    except Exception:
        # Transaksi hanya membatalkan database; file yang terlanjur disalin dihapus sendiri.
        for file in saved_files:
            delete_file(file)
        raise
    return created


def _take(item, school, user, saved_files):
    author = item.created_by.full_name if item.created_by else ""
    try:
        copy = clone_media(
            item,
            item.latest_version().source,
            user,
            saved_files,
            title=item.title,
            origin=item,
            origin_label=" · ".join(filter(None, [author, school.name]))[:300],
        )
        source = schema.validate_media(copy.draft, full=True)
    except FileNotFoundError:
        raise ValidationError({"media": f"“{item.title}”: file gambarnya tidak ditemukan di server."})
    except schema.MediaError:
        raise ValidationError(
            {"media": f"“{item.title}”: isinya belum lengkap menurut aturan terbaru. Terbitkan ulang dulu."}
        )
    if media_assets.asset_ids(source) - set(copy.assets.values_list("id", flat=True)):
        raise ValidationError({"media": f"“{item.title}”: ada gambar yang hilang. Unggah ulang di Studio."})
    publish_version(copy, source, user, note=f"Diambil dari {school.name}"[:200])
    return copy
