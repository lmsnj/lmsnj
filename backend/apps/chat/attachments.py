"""Lampiran obrolan: foto (dikompres), dokumen, dan pesan suara.

File hanya bisa diambil anggota percakapan lewat API. Agar ruang hosting tidak penuh, file lebih lama dari
CHAT_FILE_DAYS hari dihapus sedikit demi sedikit setiap ada unggahan baru (tidak perlu cron); pesannya tetap ada.
"""

import os
from datetime import timedelta

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.common.files import delete_file, validate_upload
from apps.learning_media.assets import compress

from .models import AttachmentKind, Message

DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip"}
AUDIO_TYPES = {".webm": "audio/webm", ".m4a": "audio/mp4", ".ogg": "audio/ogg"}
MAX_AUDIO_MB = 4
MAX_AUDIO_SECONDS = 180
DAILY_LIMIT_MB = 100  # per orang per 24 jam
CLEAN_BATCH = 20

LABELS = {AttachmentKind.IMAGE: "📷 Foto", AttachmentKind.AUDIO: "🎤 Pesan suara"}


def summary(kind, name, body):
    """Teks singkat pesan untuk daftar percakapan, kutipan, dan pemberitahuan."""
    if not kind:
        return body
    if kind == AttachmentKind.DOCUMENT:
        return f"📄 {body or name}"
    return f"📷 {body}" if kind == AttachmentKind.IMAGE and body else LABELS[kind]


def _signature_ok(ext, head):
    if ext == ".pdf":
        return b"%PDF-" in head
    if ext in (".doc", ".xls", ".ppt"):
        return head.startswith(b"\xd0\xcf\x11\xe0")
    if ext == ".webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if ext == ".m4a":
        return head[4:8] == b"ftyp"
    if ext == ".ogg":
        return head.startswith(b"OggS")
    return head.startswith(b"PK")  # docx, xlsx, pptx, zip


def _check(upload, extensions, max_mb=None):
    try:
        validate_upload(upload, extensions, max_mb)
    except ValidationError as error:
        raise ValidationError({"file": error.detail})
    head = upload.read(1024)
    upload.seek(0)
    if not _signature_ok(os.path.splitext(upload.name)[1].lower(), head):
        raise ValidationError({"file": "Isi file tidak sesuai dengan jenisnya atau rusak."})


def check_quota(user, size):
    since = timezone.now() - timedelta(hours=24)
    used = Message.objects.filter(sender=user, created_at__gte=since).aggregate(n=Sum("attachment_size"))["n"]
    if (used or 0) + size > DAILY_LIMIT_MB * 1024 * 1024:
        raise ValidationError({"file": f"Batas kirim file {DAILY_LIMIT_MB} MB per hari sudah tercapai."})


def build(user, upload, kind, duration=None):
    """Periksa file unggahan -> nilai field Message. Raise ValidationError."""
    check_quota(user, upload.size)
    name = os.path.basename(upload.name)[-200:]
    values = {"attachment_kind": kind}
    if kind == AttachmentKind.IMAGE:
        upload, name, values["width"], values["height"] = compress(upload)
        upload.name = name
    elif kind == AttachmentKind.AUDIO:
        _check(upload, set(AUDIO_TYPES), MAX_AUDIO_MB)
        values["duration"] = min(max(duration or 1, 1), MAX_AUDIO_SECONDS)
    else:
        _check(upload, DOCUMENT_EXTENSIONS)
    return {**values, "attachment": upload, "attachment_name": name, "attachment_size": upload.size}


def content_type(message):
    """Tanpa ini .webm dikirim sebagai video dan sebagian HP menolak memutarnya."""
    if message.attachment_kind != AttachmentKind.AUDIO:
        return None
    return AUDIO_TYPES.get(os.path.splitext(message.attachment.name)[1])


def clean_expired():
    limit = timezone.now() - timedelta(days=settings.CHAT_FILE_DAYS)
    old = Message.objects.filter(created_at__lt=limit).exclude(attachment="").order_by("id")[:CLEAN_BATCH]
    for message in old:
        delete_file(message.attachment)
        message.attachment = ""
        message.save(update_fields=["attachment"])
