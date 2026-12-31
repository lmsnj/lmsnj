"""Status "online", "terakhir dilihat", dan "sedang mengetik" di Ruang Obrolan."""

from datetime import timedelta

from django.utils import timezone

from .models import ChatPresence

# Ditulis paling sering semenit sekali per orang: aplikasi bertanya tiap 15 detik di semua halaman,
# dan menulis setiap kali akan membebani database saat ratusan siswa ujian bersamaan.
WRITE_EVERY = timedelta(seconds=60)
ONLINE_WITHIN = timedelta(seconds=90)
TYPING_WITHIN = timedelta(seconds=6)


def _save(user, **values):
    if not ChatPresence.objects.filter(user=user).update(**values):
        ChatPresence.objects.get_or_create(user=user, defaults=values)


def touch(user):
    """Catat bahwa pengguna sedang membuka aplikasi."""
    now = timezone.now()
    last_seen = ChatPresence.objects.filter(user=user).values_list("last_seen_at", flat=True).first()
    if last_seen is None or now - last_seen > WRITE_EVERY:
        _save(user, last_seen_at=now)


def set_typing(user, conversation):
    now = timezone.now()
    _save(user, last_seen_at=now, typing_in=conversation, typing_at=now)


def clear_typing(user):
    ChatPresence.objects.filter(user=user, typing_in__isnull=False).update(typing_in=None, typing_at=None)


def status_of(user, conversation):
    presence = ChatPresence.objects.filter(user=user).first()
    if presence is None:
        return {"online": False, "typing": False, "last_seen_at": None}
    now = timezone.now()
    typing = (
        presence.typing_in_id == conversation.id
        and presence.typing_at is not None
        and now - presence.typing_at < TYPING_WITHIN
    )
    return {
        "online": now - presence.last_seen_at < ONLINE_WITHIN,
        "typing": typing,
        "last_seen_at": presence.last_seen_at,
    }
