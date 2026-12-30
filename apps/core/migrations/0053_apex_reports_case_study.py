# Apex Reports foi encerrado e saiu do ar em 29/12/2026. A página vira um estudo
# de caso (templates/core/cases/apex-reports.html, com o inglês em django.po):
# - o card e o topo falam do uso no passado, sem o link da demonstração;
# - o selo "Projeto concluído" entra no topo da página;
# - a galeria e os blocos da ficha saem do banco: o estudo de caso ocupa o lugar
#   deles, e os textos antigos descreviam o sistema no presente.

from importlib import import_module

from django.db import migrations

SLUG = "apex-reports"

NEW = {
    "description": (
        "Relatórios de Meta Ads com IA conferida por código. Em produção até "
        "dez/2026, com 3 mil+ testes."
    ),
    "description_en": (
        "Meta Ads reports with code-checked AI. In production until Dec 2026, with "
        "3,000+ tests."
    ),
    "live_url": "",
    "code_note": "O código é privado.",
    "code_note_en": "The source code is private.",
    "status": "Projeto concluído",
    "status_en": "Completed project",
    "gallery": "",
    "gallery_en": "",
    "context": "",
    "context_en": "",
    "problem": "",
    "problem_en": "",
    "flow": "",
    "flow_en": "",
    "solution": "",
    "solution_en": "",
    "highlights": "",
    "highlights_en": "",
    "skills": "",
    "skills_en": "",
}


def _previous():
    """Os valores publicados antes desta migração, de onde cada um foi escrito."""

    def module(name):
        return import_module(f"apps.core.migrations.{name}")

    copy = module("0038_apex_reports_gallery_and_copy")
    demo = module("0039_apex_reports_demo")
    pages = module("0043_solutions_and_studies")
    roles = module("0045_apex_reports_roles_and_ai")
    shorter = module("0046_apex_shorter_solution")
    positioning = module("0050_data_engineering_and_applied_ai")
    values = {
        **copy.NEW,
        **demo.NEW,
        **pages.PAGES[pages.APEX],
        **roles.NEW,
        **shorter.NEW,
        **positioning.PROJECTS[SLUG]["new"],
        "status": "",
        "status_en": "",
    }
    return {field: values[field] for field in NEW}


def _update(apps, schema_editor, values):
    Project = apps.get_model("core", "Project")
    Project.objects.using(schema_editor.connection.alias).filter(slug=SLUG).update(
        **values
    )


def apply_case_study(apps, schema_editor):
    _update(apps, schema_editor, NEW)


def restore_page(apps, schema_editor):
    _update(apps, schema_editor, _previous())


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0052_project_status"),
    ]

    operations = [
        migrations.RunPython(apply_case_study, restore_page),
    ]
