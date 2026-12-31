# Apex Studio entra nas Soluções como estudo de caso, o primeiro da lista por ser
# o mais recente. O texto da página fica em templates/core/cases/apex-studio.html
# (o inglês, em django.po); aqui vão só o card, o topo e o selo. O repositório é
# privado: sem link de código nem de demonstração.

from django.db import migrations

SLUG = "apex-studio"

PROJECT = {
    "category": "solucao",
    "title": "Apex Acelera | Studio",
    "title_en": "Apex Acelera | Studio",
    "description": (
        "Motor de edição de vídeo com IA para anúncios no Meta Ads. Do bruto ao "
        "arquivo pronto. 239 testes."
    ),
    "description_en": (
        "AI video editing engine for Meta Ads. From raw footage to the finished "
        "file. 239 tests."
    ),
    "tags": "Python, Claude Code, Codex, FFmpeg, Whisper",
    "image": "images/projects/apex-studio.webp",
    "code_note": "O código é privado.",
    "code_note_en": "The source code is private.",
    "status": "Projeto concluído",
    "status_en": "Completed project",
    # Acima do Apex Reports (6)
    "order": 7,
}


def add_project(apps, schema_editor):
    Project = apps.get_model("core", "Project")
    projects = Project.objects.using(schema_editor.connection.alias)
    if not projects.filter(slug=SLUG).exists():
        projects.create(slug=SLUG, **PROJECT)


def remove_project(apps, schema_editor):
    Project = apps.get_model("core", "Project")
    Project.objects.using(schema_editor.connection.alias).filter(slug=SLUG).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0053_apex_reports_case_study"),
    ]

    operations = [
        migrations.RunPython(add_project, remove_project),
    ]
