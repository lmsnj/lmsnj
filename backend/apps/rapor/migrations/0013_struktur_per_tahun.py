"""Struktur kurikulum & bank deskripsi per tahun ajaran.

Sebelumnya tahun kosong = "struktur yang sedang berlaku". Isinya dijadikan milik tahun semester aktif sekolah itu
(cadangan: semester terbaru). Jika struktur berlaku sudah dipakai nilai tahun LAIN, tahun itu mendapat salinannya sendiri
sehingga rapornya tidak berubah. Kembali ke 0012: struktur tahun aktif dikosongkan lagi tahunnya.
"""

from django.db import migrations, models
from django.db.models import Q


def target_year(AcademicTerm, school_id):
    terms = AcademicTerm.objects.filter(school_id=school_id).order_by("-academic_year", "-semester")
    term = terms.filter(is_active=True).first() or terms.first()
    return term.academic_year if term else ""


def forwards(apps, schema_editor):
    Curriculum = apps.get_model("rapor", "Curriculum")
    Bank = apps.get_model("rapor", "DescriptionBank")
    Grade = apps.get_model("rapor", "ReportGrade")
    AcademicTerm = apps.get_model("rapor", "AcademicTerm")
    # tahun kalimat mapel mengikuti strukturnya
    for year in set(Curriculum.objects.exclude(academic_year="").values_list("academic_year", flat=True)):
        Bank.objects.filter(curriculum__academic_year=year).update(academic_year=year)
    schools = set(Curriculum.objects.filter(academic_year="").values_list("school_id", flat=True))
    schools |= set(Bank.objects.filter(academic_year="").values_list("school_id", flat=True))
    for school_id in schools:
        year = target_year(AcademicTerm, school_id)
        if not year:
            continue
        used_years = set()
        for item in Curriculum.objects.filter(school_id=school_id, academic_year=""):
            sentences = list(Bank.objects.filter(curriculum=item))
            graded = set(
                Grade.objects.filter(curriculum=item).order_by().values_list("term__academic_year", flat=True)
            )
            for other in graded - {year}:
                used_years.add((item.program_id, item.semester_number, other))
                copy, created = Curriculum.objects.get_or_create(
                    program_id=item.program_id, semester_number=item.semester_number, subject_id=item.subject_id,
                    academic_year=other,
                    defaults={"school_id": school_id, "subject_group_id": item.subject_group_id, "order": item.order,
                              "leger_code": item.leger_code, "teacher_id": item.teacher_id, "weights": item.weights},
                )
                if created:
                    for s in sentences:
                        Bank.objects.create(
                            school_id=school_id, program_id=s.program_id, semester_number=s.semester_number,
                            curriculum=copy, predicate_id=s.predicate_id, academic_year=other, text=s.text,
                        )
                Grade.objects.filter(curriculum=item, term__academic_year=other).update(curriculum=copy)
            item.academic_year = year
            item.save(update_fields=["academic_year"])
            Bank.objects.filter(curriculum=item).update(academic_year=year)
        # Kokurikuler
        for s in Bank.objects.filter(school_id=school_id, curriculum=None, academic_year=""):
            for program_id, number, other in used_years:
                if (program_id, number) == (s.program_id, s.semester_number):
                    Bank.objects.get_or_create(
                        program_id=program_id, semester_number=number, curriculum=None, predicate_id=s.predicate_id,
                        academic_year=other, defaults={"school_id": school_id, "text": s.text},
                    )
            s.academic_year = year
            s.save(update_fields=["academic_year"])


def backwards(apps, schema_editor):
    Curriculum = apps.get_model("rapor", "Curriculum")
    Bank = apps.get_model("rapor", "DescriptionBank")
    AcademicTerm = apps.get_model("rapor", "AcademicTerm")
    for school_id in set(Curriculum.objects.values_list("school_id", flat=True)):
        year = target_year(AcademicTerm, school_id)
        if year:
            Curriculum.objects.filter(school_id=school_id, academic_year=year).update(academic_year="")
            # skema lama hanya mengenal satu kalimat Kokurikuler per jurusan & semester
            Bank.objects.filter(school_id=school_id, curriculum=None).exclude(academic_year=year).delete()


class Migration(migrations.Migration):

    dependencies = [("rapor", "0012_arsip_rapor_lama")]

    operations = [
        migrations.AlterField(
            model_name="curriculum",
            name="academic_year",
            field=models.CharField(blank=True, default="", max_length=9, verbose_name="tahun ajaran"),
        ),
        migrations.AddField(
            model_name="descriptionbank",
            name="academic_year",
            field=models.CharField(blank=True, default="", max_length=9, verbose_name="tahun ajaran"),
        ),
        migrations.RemoveConstraint(
            model_name="descriptionbank", name="rpt_unique_cocurricular_description"
        ),
        migrations.AddConstraint(
            model_name="descriptionbank",
            constraint=models.UniqueConstraint(
                condition=Q(("curriculum__isnull", True)),
                fields=("program", "semester_number", "predicate", "academic_year"),
                name="rpt_unique_cocurricular_description",
            ),
        ),
        migrations.RunPython(forwards, backwards),
    ]
