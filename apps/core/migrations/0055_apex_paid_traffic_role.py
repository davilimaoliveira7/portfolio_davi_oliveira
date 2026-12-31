# O cargo na Apex Acelera passa a ser "Gestor de Tráfego Pago", igual ao
# currículo (docs/curriculo). Atividades e tags da experiência não mudam.

from django.db import migrations

COMPANY = "Apex Acelera"

NEW_ROLE = "Gestor de Tráfego Pago"
NEW_ROLE_EN = "Paid Traffic Manager"

OLD_ROLE = "Gestor de Dados e Tráfego Pago"
OLD_ROLE_EN = "Data and Paid Traffic Manager"


def apply_role(apps, schema_editor):
    Experience = apps.get_model("core", "Experience")
    Experience.objects.using(schema_editor.connection.alias).filter(
        company=COMPANY, role=OLD_ROLE
    ).update(role=NEW_ROLE, role_en=NEW_ROLE_EN)


def revert_role(apps, schema_editor):
    Experience = apps.get_model("core", "Experience")
    Experience.objects.using(schema_editor.connection.alias).filter(
        company=COMPANY, role=NEW_ROLE
    ).update(role=OLD_ROLE, role_en=OLD_ROLE_EN)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0054_apex_studio_project"),
    ]

    operations = [
        migrations.RunPython(apply_role, revert_role),
    ]
