import io
import shutil
import tempfile
from datetime import timedelta

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school
from apps.school_settings.models import SchoolSetting

from . import attachments, groups
from .models import ChatPresence, Conversation, Message
from .rules import can_chat, contacts_for


def make_user(username, role, **extra):
    user = User.objects.create_user(
        username=username, password="x", full_name=username.title(), role=role, **extra
    )
    user.schools.add(default_school())
    return user


class ChatTestBase(APITestCase):
    def setUp(self):
        cache.clear()  # reset batas kirim pesan antar test
        self.admin = make_user("admin1", Role.ADMIN)
        self.teacher = make_user("guru1", Role.TEACHER)
        self.homeroom = make_user("wali", Role.TEACHER)
        self.other_teacher = make_user("guru2", Role.TEACHER)
        self.rpl = Classroom.objects.create(
            school=default_school(),
            name="XI RPL 1",
            grade="XI",
            major="RPL",
            academic_year="2026/2027",
            homeroom_teacher=self.homeroom,
        )
        tkj = Classroom.objects.create(
            school=default_school(), name="XI TKJ 1", grade="XI", major="TKJ", academic_year="2026/2027"
        )
        web = Subject.objects.create(school=default_school(), code="PWEB", name="Pemrograman Web")
        TeachingAssignment.objects.create(teacher=self.teacher, subject=web, classroom=self.rpl)
        TeachingAssignment.objects.create(teacher=self.other_teacher, subject=web, classroom=tkj)
        self.student = make_user("siswa1", Role.STUDENT, classroom=self.rpl)
        self.classmate = make_user("siswa2", Role.STUDENT, classroom=self.rpl)
        self.student_tkj = make_user("siswa3", Role.STUDENT, classroom=tkj)

    def start(self, user, other):
        self.client.force_authenticate(user)
        return self.client.post(reverse("conversation-list"), {"user": other.id})


class ChatRuleTests(ChatTestBase):
    def test_can_chat_rules(self):
        self.assertTrue(can_chat(self.admin, self.student_tkj))
        self.assertTrue(can_chat(self.teacher, self.other_teacher))
        self.assertTrue(can_chat(self.teacher, self.student))  # mengajar di kelasnya
        self.assertTrue(can_chat(self.student, self.homeroom))  # wali kelas
        self.assertFalse(can_chat(self.teacher, self.student_tkj))  # bukan kelasnya
        self.assertFalse(can_chat(self.student, self.classmate))  # siswa-siswa
        self.assertFalse(can_chat(self.student, self.student))
        self.classmate.is_active = False
        self.assertFalse(can_chat(self.admin, self.classmate))

    def test_contacts_match_rules(self):
        everyone = User.objects.all()
        for user in everyone:
            expected = {o.id for o in everyone if can_chat(user, o)}
            self.assertEqual(set(contacts_for(user).values_list("id", flat=True)), expected, user.username)


class ChatApiTests(ChatTestBase):
    def test_conversation_flow(self):
        res = self.start(self.teacher, self.student)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        conv_id = res.data["id"]
        self.assertEqual(res.data["other"]["full_name"], "Siswa1")
        # Membuka lagi tidak membuat percakapan ganda (dari sisi mana pun).
        self.assertEqual(self.start(self.student, self.teacher).data["id"], conv_id)

        url = reverse("conversation-messages", args=[conv_id])
        self.client.force_authenticate(self.teacher)
        first = self.client.post(url, {"body": "  Jangan lupa tugas besok  "}).data
        self.assertEqual(first["body"], "Jangan lupa tugas besok")
        self.assertEqual(self.client.post(url, {"body": "   "}).status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(reverse("conversation-unread-count")).data["unread"], 1)
        conversations = self.client.get(reverse("conversation-list")).data
        self.assertEqual((conversations[0]["unread"], conversations[0]["last_message"]), (1, first["body"]))
        self.assertEqual([m["body"] for m in self.client.get(url).data], ["Jangan lupa tugas besok"])
        self.assertEqual(
            self.client.get(reverse("conversation-unread-count")).data["unread"], 0
        )  # sudah dibaca

        reply = self.client.post(url, {"body": "Baik, Pak"}).data
        self.client.force_authenticate(self.teacher)
        new = self.client.get(url, {"after": first["id"]}).data
        self.assertEqual([m["id"] for m in new], [reply["id"]])

    def test_forbidden_pairs_and_outsiders(self):
        self.assertEqual(self.start(self.student, self.classmate).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.start(self.teacher, self.student_tkj).status_code, status.HTTP_403_FORBIDDEN)
        conv_id = self.start(self.teacher, self.student).data["id"]
        self.client.force_authenticate(self.classmate)
        url = reverse("conversation-messages", args=[conv_id])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post(url, {"body": "ikut"}).status_code, status.HTTP_404_NOT_FOUND)

    def test_cannot_send_after_student_moves_class(self):
        conv_id = self.start(self.teacher, self.student).data["id"]
        self.student.classroom = None
        self.student.save()
        self.client.force_authenticate(self.teacher)
        url = reverse("conversation-messages", args=[conv_id])
        self.assertEqual(self.client.post(url, {"body": "halo"}).status_code, status.HTTP_403_FORBIDDEN)
        rows = self.client.get(reverse("conversation-list")).data
        self.assertFalse(next(c for c in rows if c["id"] == conv_id)["can_send"])

    def test_contacts_search(self):
        self.client.force_authenticate(self.student)
        names = [p["full_name"] for p in self.client.get(reverse("conversation-contacts")).data]
        self.assertEqual(sorted(names), ["Admin1", "Guru1", "Wali"])
        res = self.client.get(reverse("conversation-contacts"), {"search": "wal"})
        self.assertEqual([p["full_name"] for p in res.data], ["Wali"])

    def test_send_is_rate_limited(self):
        conv_id = self.start(self.teacher, self.student).data["id"]
        url = reverse("conversation-messages", args=[conv_id])
        codes = [self.client.post(url, {"body": f"pesan {i}"}).status_code for i in range(31)]
        self.assertEqual(codes[-1], status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)  # membaca tidak dibatasi


class ChatLiveTests(ChatTestBase):
    """Balas, hapus, centang dibaca, status online & mengetik, riwayat lama."""

    def setUp(self):
        super().setUp()
        self.conv_id = self.start(self.teacher, self.student).data["id"]
        self.url = reverse("conversation-messages", args=[self.conv_id])
        self.sync_url = reverse("conversation-sync", args=[self.conv_id])

    def send(self, user, body, **extra):
        self.client.force_authenticate(user)
        return self.client.post(self.url, {"body": body, **extra}, format="json")

    def sync(self, user, after=0):
        self.client.force_authenticate(user)
        return self.client.get(self.sync_url, {"after": after}).data

    def delete(self, user, message_id):
        self.client.force_authenticate(user)
        return self.client.delete(reverse("conversation-delete-message", args=[self.conv_id, message_id]))

    def test_reply_quotes_message_of_same_conversation(self):
        first = self.send(self.teacher, "Kumpulkan besok").data
        reply = self.send(self.student, "Baik", reply_to=first["id"]).data
        self.assertEqual(
            (reply["reply_to"]["id"], reply["reply_to"]["body"]), (first["id"], "Kumpulkan besok")
        )
        other_id = self.start(self.teacher, self.admin).data["id"]
        foreign = self.client.post(
            reverse("conversation-messages", args=[other_id]), {"body": "rahasia"}
        ).data
        self.assertEqual(self.send(self.student, "x", reply_to=foreign["id"]).status_code, 400)

    def test_sync_reports_read_ticks(self):
        sent = self.send(self.teacher, "Halo").data
        self.assertEqual(self.sync(self.teacher)["read_up_to"], 0)
        self.assertEqual([m["id"] for m in self.sync(self.student)["messages"]], [sent["id"]])
        self.assertEqual(self.sync(self.teacher, sent["id"])["read_up_to"], sent["id"])
        self.assertTrue(self.client.get(reverse("conversation-list")).data[0]["last_message_read"])

    def test_delete_hides_text_everywhere_but_keeps_record(self):
        sent = self.send(self.teacher, "salah kirim").data
        self.send(self.teacher, "kutipan", reply_to=sent["id"])
        last = self.send(self.teacher, "terakhir").data
        self.assertEqual(self.delete(self.student, sent["id"]).status_code, 403)
        for message in (sent, last):
            self.assertEqual(self.delete(self.teacher, message["id"]).status_code, 200)
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(reverse("conversation-unread-count")).data["unread"], 1)
        row = self.client.get(reverse("conversation-list")).data[0]
        self.assertEqual((row["last_message"], row["unread"]), ("Pesan ini dihapus", 1))
        messages = self.client.get(self.url).data
        self.assertEqual([m["body"] for m in messages], ["", "kutipan", ""])
        self.assertEqual((messages[1]["reply_to"]["body"], messages[1]["reply_to"]["deleted"]), ("", True))
        self.assertEqual(set(self.sync(self.student)["deleted"]), {sent["id"], last["id"]})
        self.assertEqual(Message.objects.get(pk=sent["id"]).body, "salah kirim")

    def test_delete_only_within_a_day(self):
        sent = self.send(self.teacher, "lama").data
        Message.objects.filter(pk=sent["id"]).update(created_at=timezone.now() - timedelta(hours=25))
        self.assertEqual(self.delete(self.teacher, sent["id"]).status_code, 400)

    def test_typing_and_online(self):
        typing_url = reverse("conversation-typing", args=[self.conv_id])
        self.assertFalse(self.sync(self.teacher)["other"]["online"])
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.post(typing_url).status_code, 204)
        other = self.sync(self.teacher)["other"]
        self.assertTrue(other["online"] and other["typing"])
        self.send(self.student, "selesai")  # mengirim = berhenti mengetik
        self.assertFalse(self.sync(self.teacher)["other"]["typing"])
        ChatPresence.objects.filter(user=self.student).update(
            last_seen_at=timezone.now() - timedelta(minutes=5)
        )
        self.assertFalse(self.sync(self.teacher)["other"]["online"])

    def test_outsider_cannot_sync_type_or_delete(self):
        sent = self.send(self.teacher, "Halo").data
        self.client.force_authenticate(self.classmate)
        self.assertEqual(self.client.get(self.sync_url).status_code, 404)
        self.assertEqual(
            self.client.post(reverse("conversation-typing", args=[self.conv_id])).status_code, 404
        )
        self.assertEqual(self.delete(self.classmate, sent["id"]).status_code, 404)

    def test_impersonation_does_not_show_user_online(self):
        super_admin = User.objects.create_user(
            username="super", password="x", full_name="Super", role=Role.FOUNDATION
        )
        self.client.force_authenticate(super_admin)
        access = self.client.post(reverse("auth-impersonate"), {"user": self.student.id}).data["access"]
        self.client.force_authenticate(None)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(self.client.get(reverse("conversation-unread-count")).status_code, 200)
        self.assertFalse(ChatPresence.objects.filter(user=self.student).exists())

    def test_older_messages(self):
        Message.objects.bulk_create(
            Message(conversation_id=self.conv_id, sender=self.teacher, body=str(i)) for i in range(130)
        )
        self.client.force_authenticate(self.student)
        latest = self.client.get(self.url).data
        older = self.client.get(self.url, {"before": latest[0]["id"]}).data
        self.assertEqual((len(latest), len(older)), (100, 30))
        self.assertEqual((older[0]["body"], older[-1]["body"]), ("0", "29"))


MEDIA = tempfile.mkdtemp(prefix="chat-test-")
PDF = b"%PDF-1.4 isi"
WEBM = b"\x1a\x45\xdf\xa3 suara"


@override_settings(MEDIA_ROOT=MEDIA)
class ChatAttachmentTests(ChatTestBase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        super().setUp()
        self.conv_id = self.start(self.teacher, self.student).data["id"]
        self.url = reverse("conversation-messages", args=[self.conv_id])

    def send(self, name, data, kind, user=None, **extra):
        self.client.force_authenticate(user or self.teacher)
        return self.client.post(self.url, {"file": SimpleUploadedFile(name, data), "kind": kind, **extra})

    def file(self, user, message_id):
        self.client.force_authenticate(user)
        return self.client.get(reverse("conversation-file", args=[self.conv_id, message_id]))

    def test_photo_is_compressed_and_private(self):
        buffer = io.BytesIO()
        Image.new("RGB", (3000, 1500), "red").save(buffer, "JPEG")
        res = self.send("papan.jpg", buffer.getvalue(), "image", body="Catatan papan")
        self.assertEqual(res.status_code, 201, res.data)
        info = res.data["attachment"]
        self.assertEqual((info["kind"], info["width"], info["height"]), ("image", 1600, 800))
        got = self.file(self.student, res.data["id"])
        self.assertEqual((got.status_code, got["Content-Type"]), (200, "image/webp"))
        got.close()
        self.assertEqual(self.file(self.classmate, res.data["id"]).status_code, 404)
        self.client.force_authenticate(self.student)
        self.assertEqual(
            self.client.get(reverse("conversation-list")).data[0]["last_message"], "📷 Catatan papan"
        )

    def test_document_and_voice(self):
        doc = self.send("modul.pdf", PDF, "document").data
        got = self.file(self.student, doc["id"])
        self.assertIn("attachment", got["Content-Disposition"])
        got.close()
        voice = self.send("suara.webm", WEBM, "audio", duration=9999, reply_to=doc["id"]).data
        self.assertEqual(voice["attachment"]["duration"], attachments.MAX_AUDIO_SECONDS)
        self.assertEqual(voice["reply_to"]["body"], "📄 modul.pdf")
        got = self.file(self.student, voice["id"])
        self.assertEqual(got["Content-Type"], "audio/webm")
        got.close()

    def test_rejects_wrong_files(self):
        cases = [
            ("a.exe", b"MZ", "document"),
            ("a.pdf", b"<html>", "document"),
            ("a.svg", b"<svg/>", "image"),
            ("a.jpg", b"bukan gambar", "image"),
            ("a.webm", b"bukan suara", "audio"),
        ]
        for name, data, kind in cases:
            self.assertEqual(self.send(name, data, kind).status_code, 400, name)
        self.assertEqual(self.client.post(self.url, {"body": ""}).status_code, 400)
        self.assertEqual(Message.objects.count(), 0)

    def test_daily_limit(self):
        sent = self.send("a.pdf", PDF, "document").data
        Message.objects.filter(pk=sent["id"]).update(attachment_size=attachments.DAILY_LIMIT_MB * 1024 * 1024)
        self.assertEqual(self.send("b.pdf", PDF, "document").status_code, 400)
        self.assertEqual(self.send("c.pdf", PDF, "document", user=self.student).status_code, 201)

    def test_deleted_message_file_is_closed(self):
        sent = self.send("a.pdf", PDF, "document").data
        res = self.client.delete(reverse("conversation-delete-message", args=[self.conv_id, sent["id"]]))
        self.assertIsNone(res.data["attachment"])
        self.assertEqual(self.file(self.student, sent["id"]).status_code, 404)

    def test_old_files_are_cleaned_and_removed_with_message(self):
        old = Message.objects.get(pk=self.send("lama.pdf", PDF, "document").data["id"])
        Message.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=181))
        new = Message.objects.get(pk=self.send("baru.pdf", PDF, "document").data["id"])
        storage = new.attachment.storage
        self.assertFalse(storage.exists(old.attachment.name))
        self.assertTrue(storage.exists(new.attachment.name))
        self.assertTrue(self.client.get(self.url).data[0]["attachment"]["expired"])
        self.assertEqual(self.file(self.student, old.pk).status_code, 404)
        new.delete()
        self.assertFalse(storage.exists(new.attachment.name))


class ClassGroupTests(ChatTestBase):
    def group(self, user):
        self.client.force_authenticate(user)
        rows = [c for c in self.client.get(reverse("conversation-list")).data if c["is_group"]]
        return rows[0] if rows else None

    def names(self, user):
        self.client.force_authenticate(user)
        rows = self.client.get(reverse("conversation-list")).data
        return [c["other"]["full_name"] for c in rows if c["is_group"]]

    def url(self, name, *args):
        return reverse(f"conversation-{name}", args=[self.group_id, *args])

    def setUp(self):
        super().setUp()
        self.group_id = self.group(self.teacher)["id"]

    def send(self, user, body="Besok ulangan", **extra):
        self.client.force_authenticate(user)
        return self.client.post(self.url("messages"), {"body": body, **extra}, format="json")

    def unread(self, user):
        self.client.force_authenticate(user)
        return self.client.get(reverse("conversation-unread-count")).data["unread"]

    def test_groups_are_created_once_per_class_for_members_only(self):
        for user in (self.teacher, self.homeroom, self.student, self.classmate):
            self.assertEqual(self.names(user), ["Grup XI RPL 1"], user.username)
        self.assertEqual(self.names(self.student_tkj), ["Grup XI TKJ 1"])
        self.assertEqual(self.names(self.admin), [])
        self.assertEqual(Conversation.objects.filter(classroom=self.rpl).count(), 1)

    def test_only_class_teachers_can_send(self):
        self.assertEqual(self.send(self.teacher).status_code, 201)
        self.assertEqual(self.send(self.homeroom).status_code, 201)
        self.assertEqual(self.send(self.student).status_code, 403)
        self.assertEqual(self.send(self.student_tkj).status_code, 404)
        self.assertEqual(self.send(self.other_teacher).status_code, 404)
        self.assertEqual(self.send(self.admin).status_code, 404)
        self.assertFalse(self.group(self.student)["can_send"])
        self.assertTrue(self.group(self.homeroom)["can_send"])

    def test_unread_and_read_by_everyone(self):
        sent = self.send(self.teacher).data
        self.assertEqual((self.unread(self.teacher), self.unread(self.student)), (0, 1))
        row = self.group(self.student)
        self.assertEqual((row["unread"], row["last_message"]), (1, "Guru1: Besok ulangan"))
        first = self.client.get(self.url("messages")).data[0]
        self.assertEqual((first["read_at"], first["sender_name"]), (None, "Guru1"))
        self.assertEqual(self.unread(self.student), 0)
        self.assertIsNotNone(self.client.get(self.url("messages")).data[0]["read_at"])

        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(self.url("sync")).data["read_up_to"], 0)  # siswa2 belum
        data = self.client.get(self.url("readers", sent["id"])).data
        self.assertEqual([s["full_name"] for s in data["read"]], ["Siswa1"])
        self.assertEqual([s["full_name"] for s in data["unread"]], ["Siswa2"])
        self.client.force_authenticate(self.classmate)
        self.client.get(self.url("sync"))
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get(self.url("sync")).data["read_up_to"], sent["id"])
        self.assertTrue(self.group(self.teacher)["last_message_read"])

    def test_loading_old_messages_does_not_reset_read_position(self):
        ids = [self.send(self.teacher, str(i)).data["id"] for i in range(3)]
        conversation = Conversation.objects.get(pk=self.group_id)
        groups.mark_read(self.student, conversation, ids[2])
        groups.mark_read(self.student, conversation, ids[0])
        self.assertEqual(groups.last_read(self.student, conversation), ids[2])

    def test_readers_and_members_access(self):
        sent = self.send(self.teacher).data
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(self.url("readers", sent["id"])).status_code, 403)
        data = self.client.get(self.url("members")).data
        self.assertEqual(
            {t["full_name"]: t["is_homeroom"] for t in data["teachers"]}, {"Guru1": False, "Wali": True}
        )
        self.assertEqual(len(data["students"]), 2)
        self.client.force_authenticate(self.student_tkj)
        self.assertEqual(self.client.get(self.url("members")).status_code, 404)

    def test_membership_follows_class(self):
        self.send(self.teacher)
        self.student.classroom = self.student_tkj.classroom
        self.student.save()
        self.assertEqual(self.names(self.student), ["Grup XI TKJ 1"])
        self.assertEqual(self.client.get(self.url("messages")).status_code, 404)

    def test_teacher_sees_newest_year_only(self):
        new = Classroom.objects.create(
            school=default_school(), name="XII RPL 1", grade="XII", major="RPL", academic_year="2027/2028",
            homeroom_teacher=self.homeroom,
        )  # fmt: skip
        self.assertEqual(self.names(self.homeroom), [f"Grup {new.name}"])

    def test_school_can_turn_groups_off(self):
        self.send(self.teacher)
        SchoolSetting.objects.create(school=default_school(), key=groups.SETTING, value=False)
        self.assertEqual((self.names(self.student), self.unread(self.student)), ([], 0))
        self.assertEqual(self.client.get(self.url("messages")).status_code, 404)

    def test_group_does_not_block_deleting_class(self):
        empty = Classroom.objects.create(
            school=default_school(), name="X RPL 9", grade="X", major="RPL", academic_year="2026/2027"
        )
        Conversation.objects.create(classroom=empty)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(reverse("classroom-detail", args=[empty.pk])).status_code, 204)
