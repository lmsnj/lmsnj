"""Acak urutan soal & pilihan PG per siswa (pengaturan asesmen `shuffle_questions`, `shuffle_choices`).

Yang diacak hanya URUTAN TAMPIL. Jawaban tetap memakai nomor pilihan asli, jadi penilaian, kunci, rekap,
dan tampilan guru tidak berubah. Seed = id pengerjaan, sehingga urutan tetap sama saat siswa me-refresh
atau pindah perangkat, tetapi berbeda antar siswa (dan antar percobaan remedial).
"""

import random

from .models import QuestionKind

SHUFFLED_CHOICE_KINDS = (QuestionKind.CHOICE, QuestionKind.MULTIPLE)


def question_order(questions, seed):
    """Soal dalam urutan acak. Soal grup (stimulus bersama) tetap berurutan dan tidak terpisah."""
    blocks = []
    for question in questions:
        if question.group and blocks and blocks[-1][0].group == question.group:
            blocks[-1].append(question)
        else:
            blocks.append([question])
    random.Random(f"soal-{seed}").shuffle(blocks)
    return [question for block in blocks for question in block]


def choice_order(question, seed):
    """Urutan tampil pilihan PG/PG kompleks, mis. [2, 0, 3, 1] = pilihan asli C, A, D, B. None = tidak diacak."""
    if question.kind not in SHUFFLED_CHOICE_KINDS or len(question.choices) < 2:
        return None
    order = list(range(len(question.choices)))
    random.Random(f"pilihan-{seed}-{question.id}").shuffle(order)
    return order
