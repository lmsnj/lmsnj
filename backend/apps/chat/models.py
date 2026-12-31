from django.conf import settings
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.common.files import RandomUploadPath, delete_file


class Conversation(models.Model):
    """Percakapan dua orang, atau grup kelas (`classroom` terisi, user_a & user_b kosong; lihat groups.py).

    Pasangan disimpan terurut (user_a.id < user_b.id) agar tidak ganda.
    """

    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    # CASCADE, bukan PROTECT: grup dibuat otomatis, jadi tidak boleh menghalangi penghapusan kelas.
    classroom = models.OneToOneField(
        "academics.Classroom", on_delete=models.CASCADE, null=True, blank=True, related_name="chat_group"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    # Diperbarui setiap ada pesan baru, untuk mengurutkan daftar percakapan.
    last_message_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "percakapan"
        verbose_name_plural = "percakapan"
        ordering = ["-last_message_at", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["user_a", "user_b"], name="unique_conversation_pair")]

    def __str__(self):
        return f"Grup {self.classroom}" if self.is_group else f"{self.user_a} - {self.user_b}"

    @property
    def is_group(self):
        return self.classroom_id is not None

    def other(self, user):
        return self.user_b if self.user_a_id == user.id else self.user_a

    def has_member(self, user):
        return user.id in (self.user_a_id, self.user_b_id)


class AttachmentKind(models.TextChoices):
    IMAGE = "image", "Foto"
    DOCUMENT = "document", "Dokumen"
    AUDIO = "audio", "Pesan suara"


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    body = models.TextField("pesan", max_length=2000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField("dibaca", null=True, blank=True)
    reply_to = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="membalas"
    )
    # Pesan yang dihapus pengirim hanya disembunyikan: isinya tetap ada di admin Django, agar sekolah
    # masih bisa memeriksa jika ada laporan (mis. perundungan).
    deleted_at = models.DateTimeField("dihapus", null=True, blank=True)
    # Lampiran (maks. satu). Jenis terisi tetapi file kosong = file lama yang sudah dibersihkan.
    attachment_kind = models.CharField(
        "jenis lampiran", max_length=10, choices=AttachmentKind.choices, blank=True, default=""
    )
    attachment = models.FileField("lampiran", upload_to=RandomUploadPath("chat"), blank=True, default="")
    attachment_name = models.CharField("nama file", max_length=255, blank=True, default="")
    attachment_size = models.PositiveIntegerField("ukuran", default=0)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    duration = models.PositiveIntegerField("durasi (detik)", null=True, blank=True)

    class Meta:
        verbose_name = "pesan"
        verbose_name_plural = "pesan"
        ordering = ["id"]

    def __str__(self):
        return self.body[:40] or self.attachment_name


@receiver(post_delete, sender=Message)
def delete_attachment(sender, instance, **kwargs):
    delete_file(instance.attachment)


class GroupRead(models.Model):
    """Pesan terakhir yang sudah dilihat satu anggota di grup kelas."""

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="group_reads")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    # Angka biasa, bukan FK: tetap benar walau pesannya terhapus.
    last_read_id = models.PositiveBigIntegerField(default=0)

    class Meta:
        verbose_name = "bacaan grup"
        verbose_name_plural = "bacaan grup"
        constraints = [models.UniqueConstraint(fields=["conversation", "user"], name="unique_group_read")]

    def __str__(self):
        return f"{self.user} - {self.last_read_id}"


class ChatPresence(models.Model):
    """Terakhir terlihat & sedang mengetik. Disimpan di database (bukan cache) karena server multi-proses."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="chat_presence"
    )
    last_seen_at = models.DateTimeField("terakhir dilihat")
    typing_in = models.ForeignKey(
        Conversation, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    typing_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "kehadiran obrolan"
        verbose_name_plural = "kehadiran obrolan"

    def __str__(self):
        return str(self.user)
