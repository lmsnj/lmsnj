from datetime import timedelta

from django.db.models import Count, OuterRef, Q, Subquery
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.functional import cached_property
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.accounts.models import User
from apps.accounts.views import impersonator_id
from apps.common.files import file_response

from . import attachments, groups, presence
from .models import AttachmentKind, Conversation, Message
from .rules import can_chat, contacts_for

HISTORY_LIMIT = 100  # jumlah pesan terakhir yang dimuat saat percakapan dibuka / digulir ke atas
DELETE_WITHIN = timedelta(hours=24)
DELETED_SYNC_LIMIT = 200
DELETED_TEXT = "Pesan ini dihapus"
QUOTE_LENGTH = 160


def person(user):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "role": user.role,
        "role_display": user.get_role_display(),
        "classroom_name": user.classroom.name if user.classroom_id else None,
    }


def summary_of(message):
    return attachments.summary(message.attachment_kind, message.attachment_name, message.body)


def attachment_data(message):
    if not message.attachment_kind:
        return None
    return {
        "kind": message.attachment_kind,
        "name": message.attachment_name,
        "size": message.attachment_size,
        "width": message.width,
        "height": message.height,
        "duration": message.duration,
        "expired": not message.attachment,
    }


def quote_data(message):
    """Potongan pesan yang dibalas."""
    deleted = message.deleted_at is not None
    return {
        "id": message.id,
        "sender": message.sender_id,
        "sender_name": message.sender.full_name,
        "body": "" if deleted else summary_of(message)[:QUOTE_LENGTH],
        "deleted": deleted,
    }


def group_data(classroom):
    """Bentuknya sama dengan `person`, jadi daftar, lonceng, dan pemberitahuan tidak perlu dibedakan."""
    return {
        "id": None,
        "full_name": f"Grup {classroom.name}",
        "role": "group",
        "role_display": "Grup kelas",
        "classroom_name": None,
    }


def message_data(message):
    deleted = message.deleted_at is not None
    return {
        "id": message.id,
        "sender": message.sender_id,
        "sender_name": message.sender.full_name,
        "body": "" if deleted else message.body,
        "deleted": deleted,
        "attachment": None if deleted else attachment_data(message),
        "reply_to": quote_data(message.reply_to) if message.reply_to_id and not deleted else None,
        "created_at": message.created_at,
        "read_at": message.read_at,
    }


class MessageInputSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000, trim_whitespace=True, required=False, allow_blank=True)
    reply_to = serializers.IntegerField(required=False, allow_null=True)
    file = serializers.FileField(required=False)
    kind = serializers.ChoiceField(choices=AttachmentKind.choices, required=False)
    duration = serializers.IntegerField(required=False)

    def validate(self, attrs):
        if attrs.get("file") and not attrs.get("kind"):
            raise serializers.ValidationError({"kind": "Jenis lampiran wajib diisi."})
        if not attrs.get("file") and not attrs.get("body"):
            raise serializers.ValidationError({"body": "Pesan tidak boleh kosong."})
        return attrs


class ConversationViewSet(viewsets.GenericViewSet):
    """Ruang Obrolan: daftar percakapan, mulai percakapan, baca & kirim pesan."""

    @cached_property
    def group_classrooms(self):
        return groups.classrooms_of(self.request.user)

    def get_queryset(self):
        user = self.request.user
        last = Message.objects.filter(conversation=OuterRef("pk")).order_by("-id")
        return (
            Conversation.objects.filter(
                Q(user_a=user) | Q(user_b=user) | Q(classroom__in=[c.pk for c in self.group_classrooms])
            )
            .select_related("user_a__classroom", "user_b__classroom", "classroom")
            .annotate(
                unread=Count(
                    "messages",
                    filter=Q(messages__read_at__isnull=True, messages__deleted_at__isnull=True)
                    & ~Q(messages__sender=user),
                ),
                last_body=Subquery(last.values("body")[:1]),
                last_kind=Subquery(last.values("attachment_kind")[:1]),
                last_name=Subquery(last.values("attachment_name")[:1]),
                last_id=Subquery(last.values("id")[:1]),
                last_sender=Subquery(last.values("sender")[:1]),
                last_sender_name=Subquery(last.values("sender__full_name")[:1]),
                last_read_at=Subquery(last.values("read_at")[:1]),
                last_deleted_at=Subquery(last.values("deleted_at")[:1]),
            )
            .order_by("-last_message_at", "-created_at")
        )

    def get_throttles(self):
        # Batasi pengiriman pesan (bukan membaca) agar tidak dipakai untuk spam.
        if self.action == "messages" and self.request.method == "POST":
            self.throttle_scope = "chat"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def last_summary(self, conversation):
        if conversation.last_body is None:
            return None  # belum ada pesan
        text = attachments.summary(conversation.last_kind, conversation.last_name, conversation.last_body)
        if conversation.is_group and conversation.last_sender != self.request.user.id:
            return f"{conversation.last_sender_name}: {text}"
        return text

    @cached_property
    def group_unread(self):
        return groups.unread_counts(self.request.user, self.group_classrooms)

    def is_sender(self, conversation):
        """Boleh mengirim di percakapan ini?"""
        if conversation.is_group:
            return groups.can_send(self.request.user, conversation.classroom)
        return can_chat(self.request.user, conversation.other(self.request.user))

    def is_last_read(self, conversation):
        if not conversation.is_group:
            return getattr(conversation, "last_read_at", None) is not None
        # Dihitung hanya untuk pesan sendiri (centang tidak tampil untuk pesan orang lain).
        if conversation.last_sender != self.request.user.id:
            return False
        return groups.read_by_all(conversation) >= conversation.last_id

    def conversation_data(self, conversation):
        user = self.request.user
        deleted = getattr(conversation, "last_deleted_at", None) is not None
        return {
            "id": conversation.id,
            "is_group": conversation.is_group,
            "other": (
                group_data(conversation.classroom)
                if conversation.is_group
                else person(conversation.other(user))
            ),
            "last_message": DELETED_TEXT if deleted else self.last_summary(conversation),
            "last_message_deleted": deleted,
            "last_message_read": self.is_last_read(conversation),
            "last_message_is_mine": getattr(conversation, "last_sender", None) == user.id,
            "last_message_at": conversation.last_message_at,
            "unread": (
                self.group_unread.get(conversation.id, 0)
                if conversation.is_group
                else getattr(conversation, "unread", 0)
            ),
            "can_send": self.is_sender(conversation),
        }

    def list(self, request):
        groups.ensure_groups(self.group_classrooms)
        return Response([self.conversation_data(c) for c in self.get_queryset()])

    def create(self, request):
        """Mulai (atau buka kembali) percakapan dengan user lain: {"user": <id>}."""
        other = get_object_or_404(User, pk=request.data.get("user"))
        if not can_chat(request.user, other):
            raise PermissionDenied("Anda tidak bisa mengirim pesan ke pengguna ini.")
        first, second = sorted([request.user, other], key=lambda u: u.id)
        conversation, created = Conversation.objects.get_or_create(user_a=first, user_b=second)
        conversation = self.get_queryset().get(pk=conversation.pk)
        return Response(
            self.conversation_data(conversation),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        conversation = get_object_or_404(self.get_queryset(), pk=pk)
        user = request.user

        if request.method == "POST":
            if not self.is_sender(conversation):
                raise PermissionDenied("Anda tidak bisa lagi mengirim pesan dalam percakapan ini.")
            serializer = MessageInputSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            quoted = self.quoted_message(conversation, data.get("reply_to"))
            files = {}
            if data.get("file"):
                files = attachments.build(user, data["file"], data["kind"], data.get("duration"))
                attachments.clean_expired()
            message = Message.objects.create(
                conversation=conversation, sender=user, body=data.get("body", ""), reply_to=quoted, **files
            )
            if not impersonator_id(request):
                presence.clear_typing(user)
            conversation.last_message_at = message.created_at
            conversation.save(update_fields=["last_message_at"])
            return Response(message_data(message), status=status.HTTP_201_CREATED)

        # GET: ?after=<id> hanya pesan baru; ?before=<id> pesan lebih lama; tanpa itu = riwayat terakhir.
        after = self.id_param("after")
        before = self.id_param("before")
        messages = conversation.messages.select_related("sender", "reply_to__sender")
        if after is not None:
            messages = list(messages.filter(id__gt=after))
        else:
            if before is not None:
                messages = messages.filter(id__lt=before)
            messages = list(messages.order_by("-id")[:HISTORY_LIMIT])[::-1]
        data = self.messages_data(conversation, messages)
        self.mark_read(conversation, messages)
        return Response(data)

    def messages_data(self, conversation, messages):
        data = [message_data(m) for m in messages]
        if conversation.is_group and messages:
            # Grup tidak memakai Message.read_at (pembacanya banyak): diisi menurut anggota yang melihat.
            user = self.request.user
            seen = groups.last_read(user, conversation)
            seen_by_all = groups.read_by_all(conversation) if self.is_sender(conversation) else 0
            for row in data:
                limit = seen_by_all if row["sender"] == user.id else seen
                row["read_at"] = row["created_at"] if row["id"] <= limit else None
        return data

    def id_param(self, name):
        value = self.request.query_params.get(name)
        if not value:
            return None
        if not value.isdecimal():
            raise ValidationError({name: "Harus berupa angka."})
        return int(value)

    def quoted_message(self, conversation, message_id):
        if message_id is None:
            return None
        message = conversation.messages.filter(pk=message_id, deleted_at__isnull=True).first()
        if message is None:
            raise ValidationError({"reply_to": "Pesan yang dibalas tidak ditemukan atau sudah dihapus."})
        return message

    def mark_read(self, conversation, messages):
        """Pesan lawan bicara dianggap dibaca saat dimuat (hanya sampai pesan terakhir yang terkirim ke layar)."""
        if not messages:
            return
        if conversation.is_group:
            # "Masuk sebagai" tidak dihitung: guru memakai daftar pembaca untuk tahu siapa yang sudah membaca.
            if not impersonator_id(self.request):
                groups.mark_read(self.request.user, conversation, messages[-1].id)
        else:
            conversation.messages.filter(read_at__isnull=True, id__lte=messages[-1].id).exclude(
                sender=self.request.user
            ).update(read_at=timezone.now())

    @action(detail=True)
    def sync(self, request, pk=None):
        """Pengecekan berkala saat percakapan terbuka: pesan baru, centang dibaca, pesan dihapus, status."""
        conversation = get_object_or_404(self.get_queryset(), pk=pk)
        user = request.user
        if not impersonator_id(request):
            presence.touch(user)
        fresh = list(
            conversation.messages.select_related("sender", "reply_to__sender").filter(
                id__gt=self.id_param("after") or 0
            )
        )
        messages = self.messages_data(conversation, fresh)
        self.mark_read(conversation, fresh)
        if conversation.is_group:
            read_up_to = groups.read_by_all(conversation) if self.is_sender(conversation) else 0
            other = None
        else:
            read_up_to = (
                conversation.messages.filter(sender=user, read_at__isnull=False)
                .order_by("-id")
                .values_list("id", flat=True)
                .first()
            )
            other = presence.status_of(conversation.other(user), conversation)
        deleted = conversation.messages.filter(deleted_at__isnull=False).order_by("-deleted_at")
        return Response(
            {
                "messages": messages,
                "read_up_to": read_up_to or 0,
                "deleted": list(deleted.values_list("id", flat=True)[:DELETED_SYNC_LIMIT]),
                "other": other,
            }
        )

    @action(detail=True, url_path=r"messages/(?P<message_id>[0-9]+)/file")
    def file(self, request, pk=None, message_id=None):
        """Lampiran pesan: hanya anggota percakapan, dan tidak bisa dibuka lagi setelah pesan dihapus."""
        conversation = get_object_or_404(self.get_queryset(), pk=pk)
        message = get_object_or_404(conversation.messages.filter(deleted_at__isnull=True), pk=message_id)
        is_document = message.attachment_kind == AttachmentKind.DOCUMENT
        response = file_response(message.attachment, message.attachment_name, as_attachment=is_document)
        if attachments.content_type(message):
            response["Content-Type"] = attachments.content_type(message)
        return response

    @action(detail=True, methods=["post"])
    def typing(self, request, pk=None):
        conversation = get_object_or_404(self.get_queryset(), pk=pk)
        if conversation.is_group:
            return Response(status=status.HTTP_204_NO_CONTENT)  # grup tidak menampilkan siapa yang mengetik
        if not impersonator_id(request) and self.is_sender(conversation):
            presence.set_typing(request.user, conversation)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["delete"], url_path=r"messages/(?P<message_id>[0-9]+)")
    def delete_message(self, request, pk=None, message_id=None):
        """Hapus pesan sendiri untuk kedua pihak (isinya disembunyikan, lihat Message.deleted_at)."""
        conversation = get_object_or_404(self.get_queryset(), pk=pk)
        message = get_object_or_404(
            conversation.messages.select_related("sender", "reply_to__sender"), pk=message_id
        )
        if message.sender_id != request.user.id:
            raise PermissionDenied("Anda hanya bisa menghapus pesan Anda sendiri.")
        if message.deleted_at is None:
            if timezone.now() - message.created_at > DELETE_WITHIN:
                raise ValidationError("Pesan hanya bisa dihapus dalam 24 jam setelah dikirim.")
            message.deleted_at = timezone.now()
            message.save(update_fields=["deleted_at"])
        return Response(message_data(message))

    @action(detail=True)
    def members(self, request, pk=None):
        """Anggota grup kelas."""
        classroom = get_object_or_404(self.get_queryset().filter(classroom__isnull=False), pk=pk).classroom
        return Response(
            {
                "teachers": [
                    {**person(t), "is_homeroom": t.id == classroom.homeroom_teacher_id}
                    for t in groups.teachers_of(classroom).select_related("classroom").order_by("full_name")
                ],
                "students": [
                    person(s)
                    for s in groups.students_of(classroom).select_related("classroom").order_by("full_name")
                ],
            }
        )

    @action(detail=True, url_path=r"messages/(?P<message_id>[0-9]+)/readers")
    def readers(self, request, pk=None, message_id=None):
        """Siswa yang sudah / belum membaca pesan grup: hanya untuk guru di grup itu."""
        conversation = get_object_or_404(self.get_queryset().filter(classroom__isnull=False), pk=pk)
        if not self.is_sender(conversation):
            raise PermissionDenied("Hanya guru di kelas ini yang bisa melihat siapa yang sudah membaca.")
        return Response(groups.readers(conversation, get_object_or_404(conversation.messages, pk=message_id)))

    @action(detail=False)
    def contacts(self, request):
        """Orang yang boleh diajak mengobrol. ?search= untuk mencari nama."""
        people = contacts_for(request.user).select_related("classroom").order_by("role", "full_name")
        search = request.query_params.get("search", "").strip()
        if search:
            people = people.filter(Q(full_name__icontains=search) | Q(username__icontains=search))
        return Response([person(p) for p in people[:50]])

    @action(detail=False, url_path="unread-count")
    def unread_count(self, request):
        user = request.user
        if not impersonator_id(request):
            presence.touch(user)
        count = (
            Message.objects.filter(
                Q(conversation__user_a=user) | Q(conversation__user_b=user),
                read_at__isnull=True,
                deleted_at__isnull=True,
            )
            .exclude(sender=user)
            .count()
        )
        return Response({"unread": count + sum(self.group_unread.values())})
