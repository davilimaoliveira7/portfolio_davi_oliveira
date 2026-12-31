from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import connection
from django.utils import translation

import pytest

from apps.core.models import Certification, Experience, Project, SkillCategory
from apps.core.views import case_template

positioning = import_module("apps.core.migrations.0050_data_engineering_and_applied_ai")
# As migrações até a 0049 localizam os projetos pelo usuário antigo do GitHub:
# para testá-las, a 0051 é desfeita antes, como na reversão de verdade
github_username = import_module("apps.core.migrations.0051_github_username")
# A 0053 trocou a página do Apex Reports pelo estudo de caso e esvaziou a ficha:
# as migrações anteriores do projeto são testadas com ela desfeita
case_study = import_module("apps.core.migrations.0053_apex_reports_case_study")
# A 0054 cadastrou o Apex Studio: as migrações anteriores que contam ou
# percorrem todos os projetos são testadas sem ele
apex_studio = import_module("apps.core.migrations.0054_apex_studio_project")


def _undo_hiper_split(editor):
    # Migrações anteriores à 0032 localizam a Hiper só pela empresa e esperam
    # uma única experiência; revertê-las exige desfazer a separação antes.
    import_module("apps.core.migrations.0032_split_hiper_experience").restore_content(
        apps, editor
    )


@pytest.mark.django_db
class TestSeededContent:
    """A migration de carga deve popular o conteúdo do portfólio."""

    def test_seed_populates_all_models(self):
        assert SkillCategory.objects.count() == 6
        assert Project.objects.count() == 7
        assert Experience.objects.count() == 6
        assert Certification.objects.count() == 9

    def test_projects_follow_resume_then_portfolio_then_collections(self):
        assert list(Project.objects.values_list("title", flat=True)) == [
            "Apex Acelera | Studio",
            "Apex Acelera | Reports",
            "Atalho Prancheta",
            "E-commerce iBeize",
            "Portfólio Pessoal",
            "Engenharia e Ciência de Dados",
            "Projetos Python",
        ]

    def test_projects_by_category(self):
        by_category = {}
        for title, category in Project.objects.values_list("title", "category"):
            by_category.setdefault(category, []).append(title)
        assert by_category == {
            "solucao": [
                "Apex Acelera | Studio",
                "Apex Acelera | Reports",
                "Atalho Prancheta",
                "E-commerce iBeize",
                "Portfólio Pessoal",
            ],
            "estudo": ["Engenharia e Ciência de Dados", "Projetos Python"],
        }

    def test_certifications_list_newest_first(self):
        ids = list(Certification.objects.values_list("id", flat=True))
        assert ids == sorted(ids, reverse=True)

    def test_order_field_pins_item_to_the_top(self):
        oldest = Project.objects.order_by("id").first()
        oldest.order = 99
        oldest.save(update_fields=["order"])
        assert Project.objects.first() == oldest


@pytest.mark.django_db
class TestTranslatableFields:
    def test_returns_portuguese_by_default(self):
        with translation.override("pt-br"):
            project = Project.objects.get(github_url__endswith="python-projects")
            assert project.title_i18n == "Projetos Python"

    def test_returns_english_when_active(self):
        with translation.override("en"):
            project = Project.objects.get(github_url__endswith="python-projects")
            assert project.title_i18n == "Python Projects"

    def test_falls_back_to_portuguese_without_translation(self):
        with translation.override("en"):
            project = Project.objects.get(
                github_url__endswith="portfolio_davi_oliveira"
            )
            # tags_en vazio → usa tags PT
            assert "Deploy VPS" in project.tag_list


@pytest.mark.django_db
class TestProjectHelpers:
    def test_tag_list_splits_and_strips(self):
        project = Project.objects.get(github_url__endswith="atalho-prancheta")
        assert project.tag_list == ["Django", "DRF", "PostgreSQL", "Redis"]

    def test_every_project_has_a_preview(self):
        assert not Project.objects.filter(image="").exists()

    def test_collections_use_generated_covers(self):
        covers = dict(
            Project.objects.filter(
                github_url__regex=r"(python-projects|data_science_projects)$"
            ).values_list("github_url", "image")
        )
        assert sorted(covers.values()) == [
            "images/projects/data-science-projects.webp",
            "images/projects/python-projects.webp",
        ]

    def test_preview_paths_point_to_static_files(self):
        for path in Project.objects.exclude(image="").values_list("image", flat=True):
            assert (settings.BASE_DIR / "static" / path).exists()

    def test_gallery_paths_point_to_static_files(self):
        for project in Project.objects.exclude(gallery=""):
            for language in ("pt-br", "en"):
                with translation.override(language):
                    for item in project.gallery_list:
                        assert (settings.BASE_DIR / "static" / item["src"]).exists()

    def test_apex_is_a_closed_project_with_a_case_study(self):
        project = Project.objects.get(title="Apex Acelera | Reports")
        # Saiu do ar em 29/12/2026: sem link, com o selo e o uso no passado
        assert project.live_url == ""
        assert (project.status, project.status_en) == (
            "Projeto concluído",
            "Completed project",
        )
        assert "Em produção até dez/2026, com 3 mil+ testes." in project.description
        assert "In production until Dec 2026" in project.description_en
        assert "3,000+ tests." in project.description_en
        assert project.code_note == "O código é privado."
        assert project.code_note_en == "The source code is private."
        with translation.override("en"):
            assert project.status_i18n == "Completed project"
        # O estudo de caso ocupa o lugar da galeria e da ficha
        assert case_template(project) == "core/cases/apex-reports.html"
        assert project.gallery_list == []
        for field in ("context", "problem", "flow", "solution", "highlights", "skills"):
            assert getattr(project, field) == "", field
            assert getattr(project, f"{field}_en") == "", field

    def test_only_the_apex_projects_have_a_case_study(self):
        slugs = [p.slug for p in Project.objects.all() if case_template(p)]
        assert slugs == ["apex-studio", "apex-reports"]

    def test_apex_studio_is_a_case_study_without_links(self):
        project = Project.objects.get(slug="apex-studio")
        assert project.title == project.title_en == "Apex Acelera | Studio"
        assert project.category == Project.Category.SOLUCAO
        # O mais recente: primeiro da lista, acima do Apex Reports
        assert Project.objects.first() == project
        assert project.description == (
            "Motor de edição de vídeo com IA para anúncios no Meta Ads. Do bruto ao "
            "arquivo pronto. 239 testes."
        )
        assert project.description_en == (
            "AI video editing engine for Meta Ads. From raw footage to the finished "
            "file. 239 tests."
        )
        assert project.tag_list == [
            "Python",
            "Claude Code",
            "Codex",
            "FFmpeg",
            "Whisper",
        ]
        assert finders.find(project.image)
        # Repositório privado e sem demonstração: nenhum link no card nem no topo
        assert (project.github_url, project.live_url) == ("", "")
        assert project.code_note == "O código é privado."
        assert project.code_note_en == "The source code is private."
        assert (project.status, project.status_en) == (
            "Projeto concluído",
            "Completed project",
        )
        # O texto da página fica no template do estudo de caso
        assert case_template(project) == "core/cases/apex-studio.html"
        for field in ("gallery", "context", "problem", "flow", "solution", "skills"):
            assert getattr(project, field) == "", field

    def test_apex_studio_project_is_reversible(self):
        editor = SimpleNamespace(connection=connection)
        apex_studio.remove_project(apps, editor)
        assert not Project.objects.filter(slug="apex-studio").exists()
        assert Project.objects.count() == 6

        apex_studio.add_project(apps, editor)
        apex_studio.add_project(apps, editor)
        project = Project.objects.get(slug="apex-studio")
        for field, value in apex_studio.PROJECT.items():
            assert getattr(project, field) == value, field
        assert Project.objects.count() == 7

    def test_apex_texts_do_not_point_to_the_closed_system(self):
        project = Project.objects.get(title="Apex Acelera | Reports")
        text = " ".join(
            str(getattr(project, field.name)) for field in project._meta.fields
        ).lower()
        for outdated in (
            "apexreports",
            "demonstração",
            "demo",
            "equipe",
            "team",
            "live in production",
        ):
            assert outdated not in text, outdated

    def test_demo_links_are_recognised_by_the_address(self):
        assert Project(live_url="https://exemplo.com/demo/").live_is_demo
        assert not Project(live_url="https://ibeize.com.br").live_is_demo
        assert not Project().live_is_demo

    def test_ibeize_gallery_shows_the_live_store(self):
        project = Project.objects.get(live_url="https://ibeize.com.br")
        names = [item["src"].rsplit("/", 1)[-1] for item in project.gallery_list]
        assert names == [
            "ibeize-home.webp",
            "ibeize-vitrine.webp",
            "ibeize-categoria.webp",
            "ibeize-produto.webp",
            "ibeize-mobile.webp",
        ]
        assert all(item["caption"] for item in project.gallery_list)
        with translation.override("en"):
            assert project.gallery_list[-1]["caption"].startswith("Mobile version")

    def test_gallery_list_splits_paths_and_captions(self):
        project = Project(
            gallery="a.webp | Primeira\n\n  b.webp  \n | sem caminho",
            gallery_en="a.webp | First",
        )
        assert project.gallery_list == [
            {"src": "a.webp", "caption": "Primeira"},
            {"src": "b.webp", "caption": ""},
        ]
        with translation.override("en"):
            assert project.gallery_list == [{"src": "a.webp", "caption": "First"}]
        assert Project().gallery_list == []

    def test_apex_uses_webp_preview_and_hides_private_repo(self):
        project = Project.objects.get(title="Apex Acelera | Reports")
        assert project.image == "images/projects/apex-reports.webp"
        # Repositório privado: sem URL, o card não mostra o botão "Código"
        assert project.github_url == ""

    def test_repo_name_extracted_from_url(self):
        project = Project.objects.get(title="Portfólio Pessoal")
        assert project.repo_name == "portfolio_davi_oliveira"

    def test_every_project_has_a_bilingual_page(self):
        for project in Project.objects.all():
            # O texto do estudo de caso fica no template dele, não na ficha
            if case_template(project):
                continue
            fields = ["context", "skills"]
            if project.category == Project.Category.ESTUDO:
                fields.append("studies")
            else:
                fields += ["problem", "solution"]
            for field in fields:
                assert getattr(project, field), (project.title, field)
                assert getattr(project, f"{field}_en"), (project.title, field)
            assert len(project.skill_list) >= 3, project.title

    def test_row_lists_match_between_languages(self):
        for project in Project.objects.all():
            for name in ("flow_list", "highlight_list", "study_list"):
                rows = getattr(project, name)
                with translation.override("en"):
                    rows_en = getattr(project, name)
                assert len(rows) == len(rows_en), (project.title, name)
                assert all(all(row.values()) for row in rows + rows_en)
                # A pasta do repositório é a mesma nos dois idiomas
                assert [r.get("path") for r in rows] == [r.get("path") for r in rows_en]

    def test_page_helpers_split_and_translate(self):
        project = Project(
            title="Teste",
            context="  Contexto  ",
            solution="Primeiro ponto\n\n  Segundo ponto \n",
            solution_en="First point\nSecond point",
            skills="APIs, , Testes ",
            flow="Entrada | Planilha\n\nSaída",
            studies="pasta/a | Título | O que foi feito | Flask, , SQL \n"
            "https://github.com/x/outro | Repositório próprio | Texto",
            github_url="https://github.com/x/repo/",
        )
        assert project.context_i18n == "Contexto"
        assert project.solution_list == ["Primeiro ponto", "Segundo ponto"]
        assert project.skill_list == ["APIs", "Testes"]
        assert project.flow_list == [
            {"step": "Entrada", "detail": "Planilha"},
            {"step": "Saída", "detail": ""},
        ]
        assert project.study_list == [
            {
                "path": "pasta/a",
                "title": "Título",
                "detail": "O que foi feito",
                "tags": ["Flask", "SQL"],
                "url": "https://github.com/x/repo/tree/HEAD/pasta/a",
            },
            {
                "path": "https://github.com/x/outro",
                "title": "Repositório próprio",
                "detail": "Texto",
                "tags": [],
                "url": "https://github.com/x/outro",
            },
        ]
        with translation.override("en"):
            assert project.solution_list == ["First point", "Second point"]
            # Sem tradução, cai no português
            assert project.skill_list == ["APIs", "Testes"]
        project.github_url = ""
        assert [study["url"] for study in project.study_list] == [
            "",
            "https://github.com/x/outro",
        ]

    def test_slug_comes_from_the_title_and_never_repeats(self):
        first = Project.objects.create(title="Ação & Reação", description="x.")
        second = Project.objects.create(title="Ação & Reação", description="x.")
        assert (first.slug, second.slug) == ("acao-reacao", "acao-reacao-2")
        assert first.get_absolute_url() == "/projetos/acao-reacao/"
        # Mudar o título não troca um endereço já publicado
        first.title = "Outro"
        first.save()
        assert first.slug == "acao-reacao"

    def test_project_descriptions_are_short_complete_previews(self):
        for project in Project.objects.all():
            assert project.description.endswith("."), project.title
            assert project.description_en.endswith("."), project.title
            assert len(project.description) <= 180, project.title
            assert len(project.description_en) <= 180, project.title
            if project.image:
                assert len(project.description) <= 100, project.title
                assert len(project.description_en) <= 100, project.title


@pytest.mark.django_db
class TestExperienceHelpers:
    def test_details_list_splits_lines(self):
        experience = Experience.objects.get(company="iBeize")
        assert len(experience.details_list) == 4

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    @pytest.mark.parametrize(
        "company,role,count",
        [
            ("Apex Acelera", "", 3),
            ("iBeize", "", 4),
            ("Hiper Morada Nova", "Assistente Administrativo", 2),
            ("Hiper Morada Nova", "Jovem Aprendiz", 1),
            ("Betânia Lácteos", "", 1),
            ("Prisma Informática", "", 1),
        ],
    )
    def test_experience_keeps_requested_details(self, company, role, count, language):
        with translation.override(language):
            # role vazio casa com qualquer cargo (empresas com uma só experiência)
            experience = Experience.objects.get(company=company, role__contains=role)
            assert len(experience.details_list) == count
            assert all(not detail.startswith("•") for detail in experience.details_list)

    def test_hiper_is_split_into_two_roles_like_the_resume(self):
        assistant, apprentice = Experience.objects.filter(company="Hiper Morada Nova")
        assert (assistant.role, assistant.period) == (
            "Assistente Administrativo",
            "Abr 2022 a Abr 2025 · Morada Nova, CE",
        )
        assert assistant.details_list == [
            "Desenvolvi dashboards e relatórios automatizados em Excel, "
            "transformando dados brutos em insights de negócio",
            "Gerenciei o ciclo de NF-e via SysPDV, com conferência tributária e "
            "conformidade fiscal diária",
        ]
        assert (apprentice.role, apprentice.period) == (
            "Jovem Aprendiz",
            "Abr 2021 a Abr 2022 · Morada Nova, CE",
        )
        assert apprentice.details_list == [
            "Organizei boletos e processos administrativos e ofereci suporte "
            "técnico básico",
        ]

    def test_experiences_follow_resume_order(self):
        assert list(Experience.objects.values_list("company", "role")) == [
            ("Apex Acelera", "Gestor de Tráfego Pago"),
            ("iBeize", "Analista de E-commerce"),
            ("Hiper Morada Nova", "Assistente Administrativo"),
            ("Hiper Morada Nova", "Jovem Aprendiz"),
            ("Betânia Lácteos", "Jovem Aprendiz"),
            ("Prisma Informática", "Estagiário de TI"),
        ]

    def test_hiper_split_is_reversible(self):
        migration = import_module("apps.core.migrations.0032_split_hiper_experience")
        editor = SimpleNamespace(connection=connection)

        migration.restore_content(apps, editor)
        experience = Experience.objects.get(company="Hiper Morada Nova")
        for field, value in migration.ASSISTANT[0].items():
            assert getattr(experience, field) == value, field
        assert Experience.objects.get(company="Prisma Informática").order == 4

        migration.apply_content(apps, editor)
        assert Experience.objects.filter(company="Hiper Morada Nova").count() == 2
        assert Experience.objects.get(company="Prisma Informática").order == 5

    def test_ibeize_and_prisma_include_requested_web_technologies(self):
        ibeize = Experience.objects.get(company="iBeize")
        prisma = Experience.objects.get(company="Prisma Informática")
        assert "CSS/HTML/JS/GoTemplate avançado" in ibeize.details_list[1]
        assert "integração com operação logística" in ibeize.details_list[3]
        assert prisma.role == "Estagiário de TI"
        assert "primeiro contato com desenvolvimento web" in prisma.details_list[0]

    def test_content_update_is_reversible(self):
        # Migrações posteriores (0027, 0029) reescrevem parte desses textos,
        # então o teste recria o estado que a 0025 deixou antes de revertê-la.
        migration = import_module(
            "apps.core.migrations.0025_refresh_experience_details_and_apex_image"
        )
        editor = SimpleNamespace(connection=connection)
        _undo_hiper_split(editor)
        migration.apply_content(apps, editor)
        migration.restore_content(apps, editor)
        for company, (details, details_en) in migration.OLD_DETAILS.items():
            experience = Experience.objects.get(company=company)
            assert (experience.details, experience.details_en) == (details, details_en)
        assert (
            Project.objects.get(title=migration.PROJECT_TITLE).image
            == migration.OLD_IMAGE
        )

        migration.apply_content(apps, editor)
        for company, (details, details_en) in migration.NEW_DETAILS.items():
            experience = Experience.objects.get(company=company)
            assert (experience.details, experience.details_en) == (details, details_en)
        assert (
            Project.objects.get(title=migration.PROJECT_TITLE).image
            == migration.NEW_IMAGE
        )

    def test_resume_update_is_reversible(self):
        migration = import_module("apps.core.migrations.0029_match_new_resume")
        editor = SimpleNamespace(connection=connection)
        github_username.restore_old_username(apps, editor)
        _undo_hiper_split(editor)

        migration.restore_content(apps, editor)
        assert SkillCategory.objects.count() == len(migration.OLD_CATEGORIES)
        for company, (before, _after) in migration.EXPERIENCES.items():
            experience = Experience.objects.get(company=company)
            for field, value in before.items():
                assert getattr(experience, field) == value, (company, field)
        shortener = Project.objects.get(github_url__endswith="url_shortener_api")
        assert shortener.title == "API Encurtador de Links"
        assert shortener.order == 0

        migration.apply_content(apps, editor)
        assert SkillCategory.objects.count() == len(migration.NEW_CATEGORIES)
        for company, (_before, after) in migration.EXPERIENCES.items():
            experience = Experience.objects.get(company=company)
            for field, value in after.items():
                assert getattr(experience, field) == value, (company, field)
        shortener = Project.objects.get(github_url__endswith="atalho-prancheta")
        assert shortener.title == "Atalho Prancheta"
        assert shortener.order == 2

    def test_project_curation_is_reversible(self):
        migration = import_module("apps.core.migrations.0030_curate_projects")
        editor = SimpleNamespace(connection=connection)
        apex_studio.remove_project(apps, editor)
        github_username.restore_old_username(apps, editor)
        removed = [p["github_url"] for p in migration.REMOVED_PROJECTS]

        migration.restore_content(apps, editor)
        assert Project.objects.filter(github_url__in=removed).count() == 6
        restored = Project.objects.get(github_url__endswith="daily_diet_api")
        assert restored.tags_en == "Flask, SQLite, Pytest, 95% coverage"
        assert Project.objects.get(github_url__endswith="python-projects").image == ""
        apex = Project.objects.get(title="Apex Acelera | Reports")
        assert apex.github_url.endswith("/apex-reports")
        assert apex.image == "images/projects/apex-reports-overview.png"

        migration.apply_content(apps, editor)
        assert not Project.objects.filter(github_url__in=removed).exists()
        assert Project.objects.count() == 6
        apex.refresh_from_db()
        assert (apex.github_url, apex.image) == (
            "",
            "images/projects/apex-reports.webp",
        )

    def test_ecommerce_control_removal_is_reversible(self):
        migration = import_module("apps.core.migrations.0031_remove_ecommerce_control")
        editor = SimpleNamespace(connection=connection)
        apex_studio.remove_project(apps, editor)

        migration.restore_content(apps, editor)
        project = Project.objects.get(title="Ecommerce Control")
        assert project.order == 5
        assert project.image == "images/projects/ecommerce-control.webp"
        assert Project.objects.count() == 7

        migration.apply_content(apps, editor)
        assert not Project.objects.filter(title="Ecommerce Control").exists()
        assert Project.objects.count() == 6

    def test_ibeize_period_is_closed(self):
        experience = Experience.objects.get(company="iBeize")
        assert experience.period.startswith("Fev 2026 a Jul 2026")
        assert experience.period_en.startswith("Feb 2026 to Jul 2026")

    def test_current_role_comes_first(self):
        assert Experience.objects.first().company == "Apex Acelera"

    def test_current_role_matches_resume(self):
        experience = Experience.objects.get(company="Apex Acelera")
        assert experience.role == "Gestor de Tráfego Pago"
        with translation.override("en"):
            assert experience.role_i18n == "Paid Traffic Manager"

    def test_apex_paid_traffic_role_is_reversible(self):
        migration = import_module("apps.core.migrations.0055_apex_paid_traffic_role")
        editor = SimpleNamespace(connection=connection)

        migration.revert_role(apps, editor)
        experience = Experience.objects.get(company="Apex Acelera")
        assert (experience.role, experience.role_en) == (
            migration.OLD_ROLE,
            migration.OLD_ROLE_EN,
        )

        migration.apply_role(apps, editor)
        experience.refresh_from_db()
        assert (experience.role, experience.role_en) == (
            migration.NEW_ROLE,
            migration.NEW_ROLE_EN,
        )

    def test_apex_role_update_is_reversible(self):
        migration = import_module("apps.core.migrations.0033_apex_role_matches_resume")
        paid_traffic = import_module("apps.core.migrations.0055_apex_paid_traffic_role")
        editor = SimpleNamespace(connection=connection)

        # A 0055 trocou o cargo de novo: volta ao estado deixado pela 0033
        paid_traffic.revert_role(apps, editor)
        migration.revert_role(apps, editor)
        experience = Experience.objects.get(company="Apex Acelera")
        assert (experience.role, experience.role_en) == (
            migration.OLD_ROLE,
            migration.OLD_ROLE_EN,
        )

        migration.apply_role(apps, editor)
        experience.refresh_from_db()
        assert (experience.role, experience.role_en) == (
            migration.NEW_ROLE,
            migration.NEW_ROLE_EN,
        )

    def test_project_readmes_are_reversible(self):
        migration = import_module("apps.core.migrations.0035_seed_project_readmes")
        editor = SimpleNamespace(connection=connection)
        apex_studio.remove_project(apps, editor)
        github_username.restore_old_username(apps, editor)

        migration.clear_readmes(apps, editor)
        assert not any(p.context for p in Project.objects.all())

        migration.apply_readmes(apps, editor)
        assert all(p.context and p.solution for p in Project.objects.all())

    def test_solutions_and_studies_are_reversible(self):
        migration = import_module("apps.core.migrations.0043_solutions_and_studies")
        editor = SimpleNamespace(connection=connection)
        apex_studio.remove_project(apps, editor)
        github_username.restore_old_username(apps, editor)

        migration.restore_content(apps, editor)
        categories = dict(Project.objects.values_list("slug", "category"))
        assert categories == {
            "apex-reports": "empresarial",
            "atalho-prancheta": "tecnico",
            "ecommerce-ibeize": "empresarial",
            "portfolio-pessoal": "sites",
            "projetos-python": "tecnico",
            "ciencia-de-dados": "tecnico",
        }
        assert "PIX" in Project.objects.get(slug="projetos-python").solution

        # Projeto criado só pelo admin, ainda sem endereço
        extra = Project.objects.create(title="Só no admin", description="x.")
        Project.objects.filter(pk=extra.pk).update(slug="", category="sites")
        migration.apply_content(apps, editor)
        extra.refresh_from_db()
        assert (extra.slug, extra.category) == ("so-no-admin", "solucao")
        assert Project.objects.get(slug="projetos-python").solution == ""
        assert Project.objects.filter(category="estudo").count() == 2

    def test_studies_carousel_is_reversible(self):
        migration = import_module("apps.core.migrations.0048_studies_carousel")
        editor = SimpleNamespace(connection=connection)
        github_username.restore_old_username(apps, editor)
        projects = Project.objects.filter(category="estudo")
        applied = {p.slug: (p.studies, p.studies_en) for p in projects.all()}
        python = projects.get(slug="projetos-python")
        assert len(python.study_list) == 8
        assert len(projects.get(slug="ciencia-de-dados").study_list) == 7
        # Os textos que já existiam continuam os da 0043
        assert python.study_list[4]["title"] == "API de pagamento PIX"
        assert python.study_list[4]["tags"] == ["Flask", "WebSocket"]

        migration.restore_studies(apps, editor)
        python.refresh_from_db()
        assert [study["path"] for study in python.study_list][:2] == [
            "payment_api",
            "delivery_mongodb_api",
        ]
        assert not any(study["tags"] for study in python.study_list)

        migration.apply_studies(apps, editor)
        assert {p.slug: (p.studies, p.studies_en) for p in projects.all()} == applied

    def test_atalho_card_cites_current_test_count(self):
        migration = import_module("apps.core.migrations.0036_atalho_test_count")
        editor = SimpleNamespace(connection=connection)
        github_username.restore_old_username(apps, editor)
        project = Project.objects.get(github_url__endswith="atalho-prancheta")
        assert project.description.endswith("e 280 testes.")
        assert project.description_en.endswith("and 280 tests.")

        migration.revert_count(apps, editor)
        project.refresh_from_db()
        assert project.description_en.endswith("and 272 tests.")

        migration.apply_count(apps, editor)
        project.refresh_from_db()
        assert project.description.endswith("e 280 testes.")

    def test_apex_gallery_and_copy_are_reversible(self):
        migration = import_module(
            "apps.core.migrations.0038_apex_reports_gallery_and_copy"
        )
        editor = SimpleNamespace(connection=connection)
        project = Project.objects.get(title=migration.TITLE)

        migration.revert_copy(apps, editor)
        project.refresh_from_db()
        assert project.gallery_list == []
        assert project.tags == "Django, PostgreSQL, WeasyPrint"

        migration.apply_copy(apps, editor)
        project.refresh_from_db()
        assert len(project.gallery_list) == 2
        assert "Cobrança Meta" in project.solution

    def test_apex_roles_and_ai_copy_is_reversible(self):
        migration = import_module("apps.core.migrations.0045_apex_reports_roles_and_ai")
        editor = SimpleNamespace(connection=connection)
        # A 0050 trocou o texto do card: volta ao que a 0045 deixou
        positioning.restore_content(apps, editor)
        project = Project.objects.get(title=migration.TITLE)
        assert project.description == migration.NEW["description"]

        migration.revert_copy(apps, editor)
        project.refresh_from_db()
        assert project.description.endswith("quase 2 mil testes.")
        assert len(project.gallery_list) == 4
        assert project.highlight_list[2]["title"] == "IA com limite"
        assert "Redação com IA" in project.flow

        migration.apply_copy(apps, editor)
        project.refresh_from_db()
        assert len(project.gallery_list) == 5
        assert project.highlight_list[2]["title"] == "IA conferida pelo código"

    def test_apex_shorter_solution_is_reversible(self):
        migration = import_module("apps.core.migrations.0046_apex_shorter_solution")
        editor = SimpleNamespace(connection=connection)
        case_study.restore_page(apps, editor)
        project = Project.objects.get(title=migration.TITLE)
        assert len(project.solution_list) == 5
        with translation.override("en"):
            assert len(project.solution_list) == 5

        migration.revert_copy(apps, editor)
        project.refresh_from_db()
        assert len(project.solution_list) == 8

        migration.apply_copy(apps, editor)
        project.refresh_from_db()
        assert len(project.solution_list) == 5

    def test_atalho_prancheta_gallery_is_reversible(self):
        migration = import_module("apps.core.migrations.0047_atalho_prancheta_gallery")
        editor = SimpleNamespace(connection=connection)
        project = Project.objects.get(slug=migration.SLUG)
        screens = [screen["src"] for screen in project.gallery_list]
        assert len(screens) == 5
        assert all(finders.find(src) for src in screens)
        with translation.override("en"):
            assert [screen["src"] for screen in project.gallery_list] == screens
            assert "Dashboard" in project.gallery_list[0]["caption"]

        migration.clear_gallery(apps, editor)
        project.refresh_from_db()
        assert project.gallery_list == []

        migration.apply_gallery(apps, editor)
        project.refresh_from_db()
        assert len(project.gallery_list) == 5

    def test_ibeize_gallery_is_reversible(self):
        migration = import_module("apps.core.migrations.0040_ibeize_gallery")
        editor = SimpleNamespace(connection=connection)

        migration.clear_gallery(apps, editor)
        project = Project.objects.get(live_url=migration.LIVE_URL)
        assert project.gallery_list == []

        migration.apply_gallery(apps, editor)
        project.refresh_from_db()
        assert len(project.gallery_list) == 5

    def test_apex_demo_is_reversible(self):
        migration = import_module("apps.core.migrations.0039_apex_reports_demo")
        editor = SimpleNamespace(connection=connection)

        migration.revert_demo(apps, editor)
        project = Project.objects.get(title=migration.TITLE)
        assert project.live_url == ""
        assert len(project.gallery_list) == 2
        assert "demonstração" not in project.context

        migration.apply_demo(apps, editor)
        project.refresh_from_db()
        assert project.live_url == migration.DEMO_URL
        assert len(project.gallery_list) == 4

    def test_apex_case_study_is_reversible(self):
        editor = SimpleNamespace(connection=connection)
        project = Project.objects.get(slug=case_study.SLUG)
        applied = {field: getattr(project, field) for field in case_study.NEW}
        assert applied == case_study.NEW

        case_study.restore_page(apps, editor)
        project.refresh_from_db()
        assert project.live_url == "https://apexreports.davioliveira.tech/demo/"
        assert (
            project.description
            == positioning.PROJECTS["apex-reports"]["new"]["description"]
        )
        assert (project.status, project.status_en) == ("", "")
        assert len(project.gallery_list) == 5
        assert len(project.solution_list) == 5
        assert len(project.highlight_list) == 4
        assert len(project.flow_list) == 4
        assert project.code_note.startswith("Código privado: é uma ferramenta")
        assert project.context and project.problem and project.skills

        case_study.apply_case_study(apps, editor)
        project.refresh_from_db()
        assert {field: getattr(project, field) for field in case_study.NEW} == applied

    def test_current_role_period_is_open_and_remote(self):
        experience = Experience.objects.get(company="Apex Acelera")
        assert experience.period == "Ago 2026 até hoje · Remoto"
        assert experience.period_en == "Aug 2026 to present · Remote"

    def test_details_translated(self):
        with translation.override("en"):
            experience = Experience.objects.get(company="iBeize")
            assert experience.details_list[0].startswith("Results analysis")


@pytest.mark.django_db
class TestDataAndAiPositioning:
    """Conteúdo do posicionamento Engenharia de Dados e IA Aplicada (0050)."""

    @staticmethod
    def _snapshot():
        return {
            "skills": [
                (
                    c.name,
                    c.name_en,
                    c.icon,
                    [(s.name, s.name_en) for s in c.skills.all()],
                )
                for c in SkillCategory.objects.all()
            ],
            "experiences": list(
                Experience.objects.values_list(
                    "company", "role", "details", "details_en", "skills", "skills_en"
                )
            ),
            "projects": list(
                Project.objects.values_list(
                    "slug",
                    "title",
                    "title_en",
                    "description",
                    "description_en",
                    "tags",
                    "context",
                    "context_en",
                )
            ),
        }

    @pytest.mark.parametrize(
        "language,names",
        [
            (
                "pt-br",
                [
                    "Engenharia de Dados",
                    "SQL e Plataformas",
                    "IA Aplicada",
                    "Engenharia de Software",
                    "Infraestrutura",
                    "BI e Negócio",
                ],
            ),
            (
                "en",
                [
                    "Data Engineering",
                    "SQL and Platforms",
                    "Applied AI",
                    "Software Engineering",
                    "Infrastructure",
                    "BI and Business",
                ],
            ),
        ],
    )
    def test_skill_tracks_put_data_first(self, language, names):
        with translation.override(language):
            assert [c.name_i18n for c in SkillCategory.objects.all()] == names

    def test_python_and_go_are_listed(self):
        def skills(category):
            category = SkillCategory.objects.get(name=category)
            return [skill.name for skill in category.skills.all()]

        assert skills("Engenharia de Dados")[0] == "Python: pandas e NumPy"
        assert skills("Engenharia de Software")[:2] == [
            "Python: FastAPI, Django, DRF e Django Ninja",
            "Go: Gin e Fiber",
        ]

    @pytest.mark.parametrize(
        "term", ["React", "TypeScript", "JavaScript", "HTML", "CSS", "dbt", "PySpark"]
    )
    def test_skills_leave_out_frontend_and_unpublished_tools(self, term):
        for category in SkillCategory.objects.all():
            for skill in category.skills.all():
                assert term.lower() not in skill.name.lower()

    def test_data_work_comes_first_in_the_experience(self):
        apex = Experience.objects.get(company="Apex Acelera")
        starts = [
            "Pipelines de dados",
            "Consolidação de dados",
            "Estruturação e gestão",
        ]
        for detail, start in zip(apex.details_list, starts, strict=True):
            assert detail.startswith(start)
        assert apex.skills.startswith("Python, ETL, APIs, Dados, ")
        with translation.override("en"):
            assert apex.details_list[0].startswith("Python data pipelines")
            assert apex.skills_i18n.startswith("Python, ETL, APIs, Data, ")

    def test_dashboards_come_first_in_the_assistant_tags(self):
        hiper = Experience.objects.get(role="Assistente Administrativo")
        assert hiper.skills == (
            "Excel, Dashboards, Relatórios Gerenciais, NF-e, SysPDV"
        )
        assert hiper.skills_en == (
            "Excel, Dashboards, Management Reports, NF-e, SysPDV"
        )

    def test_data_collection_keeps_its_address(self):
        data, python = Project.objects.filter(category="estudo")
        assert (data.slug, data.title) == (
            "ciencia-de-dados",
            "Engenharia e Ciência de Dados",
        )
        assert python.slug == "projetos-python"
        assert "engenharia e ciência de dados" in data.context
        assert "data engineering and data science" in data.context_en

    def test_positioning_is_reversible(self):
        editor = SimpleNamespace(connection=connection)
        # A 0053 reescreveu o card do Apex Reports depois da 0050
        case_study.restore_page(apps, editor)
        applied = self._snapshot()

        positioning.restore_content(apps, editor)
        restored = self._snapshot()
        assert [name for name, *_ in restored["skills"]] == [
            "Python Backend",
            "Python para Dados",
            "Plataformas e SQL",
            "BI e Análise",
            "IA Aplicada",
            "Infraestrutura",
        ]
        # O nome é o da 0041, não o que a 0029 criou
        assert ("Ingestão de dados via APIs", "Data ingestion via APIs") in restored[
            "skills"
        ][1][3]
        apex = Experience.objects.get(company="Apex Acelera")
        assert apex.details_list[0].startswith("Estruturação e gestão de campanhas")
        assert apex.skills.startswith("Meta Ads, ")
        assert [slug for slug, *_ in restored["projects"]][-2:] == [
            "projetos-python",
            "ciencia-de-dados",
        ]
        assert restored["projects"][-1][1] == "Projetos de Ciência de Dados"
        assert "problemas reais de negócio" in restored["projects"][-1][6]
        hiper = Experience.objects.get(role="Assistente Administrativo")
        assert hiper.skills.startswith("NF-e, SysPDV, ")
        # Reordenar não muda nenhum texto da experiência
        for before, after in zip(restored["experiences"], applied["experiences"]):
            assert sorted(before[2].splitlines()) == sorted(after[2].splitlines())
            assert sorted(before[4].split(", ")) == sorted(after[4].split(", "))

        positioning.apply_content(apps, editor)
        assert self._snapshot() == applied

    def test_github_username_change_is_reversible(self):
        editor = SimpleNamespace(connection=connection)
        fields = ("github_url", "studies", "studies_en")

        def values():
            return list(Project.objects.values_list(*fields))

        applied = values()
        text = str(applied)
        # 4 repositórios e os 2 estudos com repositório próprio, em PT e EN
        assert text.count("github.com/davilimaoliveira7/") == 8
        assert "github.com/davioliveiraes" not in text

        github_username.restore_old_username(apps, editor)
        text = str(values())
        assert text.count("github.com/davioliveiraes/") == 8
        assert "davilimaoliveira7" not in text

        github_username.use_new_username(apps, editor)
        assert values() == applied
