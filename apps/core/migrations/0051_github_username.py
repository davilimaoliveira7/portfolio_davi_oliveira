# O usuário do GitHub mudou de davioliveiraes para davilimaoliveira7: troca o
# endereço nos repositórios dos projetos e nos estudos que apontam para um
# repositório próprio. LinkedIn, Instagram e e-mail continuam os mesmos.

from django.db import migrations

OLD = "https://github.com/davioliveiraes/"
NEW = "https://github.com/davilimaoliveira7/"

FIELDS = ("github_url", "studies", "studies_en")


def _replace(apps, schema_editor, current, new):
    Project = apps.get_model("core", "Project")
    for project in Project.objects.using(schema_editor.connection.alias).all():
        for field in FIELDS:
            setattr(project, field, getattr(project, field).replace(current, new))
        project.save(update_fields=FIELDS)


def use_new_username(apps, schema_editor):
    _replace(apps, schema_editor, OLD, NEW)


def restore_old_username(apps, schema_editor):
    _replace(apps, schema_editor, NEW, OLD)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0050_data_engineering_and_applied_ai"),
    ]

    operations = [
        migrations.RunPython(use_new_username, restore_old_username),
    ]
