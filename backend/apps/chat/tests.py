from datetime import timedelta

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.academics.models import Classroom, Subject, TeachingAssignment
from apps.accounts.models import Role, User
from apps.common.testing import default_school

from .models import ChatPresence, Message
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
        self.assertFalse(self.client.get(reverse("conversation-list")).data[0]["can_send"])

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
