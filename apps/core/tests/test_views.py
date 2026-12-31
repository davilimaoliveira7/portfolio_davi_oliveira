import json
import mimetypes
import re
from email.header import decode_header, make_header
from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.staticfiles import finders
from django.test import Client
from django.urls import reverse
from django.utils.translation import override

import pytest

from apps.core.models import Contact, Project
from apps.core.views import STUDIES_PER_COLLECTION

EMAIL = "davi.lima.oliveiraa7@gmail.com"
PROFILES = (
    "https://github.com/davilimaoliveira7",
    "https://www.linkedin.com/in/davilimaoliveira7/",
    "https://instagram.com/davi.lima.oliveira7",
)


@pytest.mark.django_db
class TestHomePage:
    """O hub pessoal (link-in-bio) em "/". O portfólio completo mora em /curriculo."""

    def test_home_returns_200(self, client: Client):
        response = client.get(reverse("core:home"))
        assert response.status_code == 200

    def test_home_uses_hub_template(self, client: Client):
        response = client.get(reverse("core:home"))
        templates = [t.name for t in response.templates]
        assert "core/home.html" in templates
        assert "base.html" in templates

    def test_home_links_to_curriculo(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        assert f'href="{reverse("core:curriculo")}"' in html

    def test_home_first_button_is_the_resume(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        button = html.split('class="hub-button primary"', 1)[1].split("</a>", 1)[0]
        assert f'href="{reverse("core:curriculo")}"' in button
        assert "Portfólio &amp; currículo" in button

    def test_home_buttons_point_to_real_destinations(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        buttons = html.split('<nav class="hub-buttons"', 1)[1].split("</nav>", 1)[0]
        curriculo = reverse("core:curriculo")
        for href in (f"{curriculo}#projetos", f"{curriculo}#contatos"):
            assert f'href="{href}"' in buttons
        # PDF oficial, com o mesmo nome de download do resto do site
        assert (
            'href="/static/docs/davi-oliveira.pdf" download="davi-oliveira.pdf"'
            in buttons
        )

    def test_home_buttons_come_right_after_the_short_intro(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        main = html.split('id="main-content"', 1)[1]
        # Nada entre a apresentação e os botões: no máximo foto, nome e 2 linhas
        intro = main.split('<nav class="hub-buttons"', 1)[0]
        assert intro.count("<p") == 2
        assert "hub-explore" not in html and "discipline-strip" not in html

    def test_home_social_buttons_open_in_new_tab(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        social = html.split('<nav class="hub-social"', 1)[1].split("</nav>", 1)[0]
        for name in ("LinkedIn", "GitHub", "Instagram"):
            assert name in social
        assert social.count('target="_blank" rel="noopener"') == 3

    @pytest.mark.parametrize("url_name", ["core:home", "core:curriculo"])
    def test_personal_youtube_channel_is_not_linked(self, client, url_name):
        html = client.get(reverse(url_name)).content.decode()
        assert "youtube" not in html.lower()

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    @pytest.mark.parametrize("url_name", ["core:home", "core:curriculo"])
    def test_contacts_use_the_new_addresses(self, client, url_name, language):
        with override(language):
            html = client.get(reverse(url_name)).content.decode()
        same_as = re.search(r'"sameAs": (\[.*?\])', html, re.S)[1]
        assert json.loads(same_as) == list(PROFILES)
        footer = html.split('<footer class="footer">', 1)[1].split("</footer>", 1)[0]
        for url in PROFILES:
            assert f'href="{url}"' in footer
        assert "davioliveiraes" not in html

    def test_contact_section_uses_the_new_addresses(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        section = html.split('id="contatos"', 1)[1].split("</section>", 1)[0]
        for url in PROFILES:
            assert f'href="{url}"' in section
        # Link, texto visível e botão de copiar mostram o mesmo e-mail
        assert f'href="mailto:{EMAIL}">{EMAIL}</a>' in section
        assert f'data-email="{EMAIL}"' in section

    def test_terminal_and_search_use_the_new_addresses(self, settings):
        script = settings.STATICFILES_DIRS[0] / "js" / "main.js"
        code = script.read_text(encoding="utf-8")
        for url in PROFILES:
            assert url.removeprefix("https://").removeprefix("www.").rstrip("/") in code
        assert "davioliveiraes" not in code and "youtube" not in code.lower()

    def test_home_does_not_mention_current_job(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        main = html.split('id="main-content"', 1)[1].split("</main>", 1)[0]
        assert "Apex" not in main
        assert "tráfego pago" not in html

    def test_home_has_no_location_line(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        main = html.split('id="main-content"', 1)[1].split("</main>", 1)[0]
        assert "Morada Nova" not in main
        assert "hub-location" not in html

    def test_home_has_legacy_hash_redirect_script(self, client: Client):
        html = client.get(reverse("core:home")).content.decode()
        for section in (
            "projetos",
            "habilidades",
            "experiencia",
            "formacao",
            "contatos",
        ):
            assert f"'{section}'" in html
        assert reverse("core:curriculo") in html

    @pytest.mark.parametrize("language,path", [("pt-br", "/"), ("en", "/en/")])
    def test_head_has_canonical_and_hreflang(self, client, language, path, settings):
        with override(language):
            html = client.get(reverse("core:home")).content.decode()
        host = settings.SITE_URL
        assert f'<link rel="canonical" href="{host}{path}">' in html
        assert f'<meta property="og:url" content="{host}{path}">' in html
        assert f'<link rel="alternate" hreflang="pt-br" href="{host}/">' in html
        assert f'<link rel="alternate" hreflang="en" href="{host}/en/">' in html
        assert f'<link rel="alternate" hreflang="x-default" href="{host}/">' in html

    def test_home_shares_header_with_search_menu_and_resume(self, client: Client):
        # O hub usa o mesmo cabeçalho do currículo: busca, tema, menu móvel
        # e o PDF oficial no menu.
        html = client.get(reverse("core:home")).content.decode()
        for element_id in ('id="siteNav"', 'id="paletteTrigger"', 'id="themeToggle"'):
            assert element_id in html
        assert 'aria-controls="mobile-nav"' in html
        assert (
            'href="/static/docs/davi-oliveira.pdf" download="davi-oliveira.pdf"' in html
        )

    def test_home_palette_lists_real_projects(self, client: Client):
        response = client.get(reverse("core:home"))
        projects = response.context["palette_projects"]
        assert projects
        assert all(p["url"].startswith("/projetos/") for p in projects)
        assert '<script id="palette-projects" type="application/json">' in (
            response.content.decode()
        )


def project_card(html, project):
    """HTML do card de um projeto na página do currículo."""
    card = html.split(f'id="projeto-{project.pk}"', 1)[1]
    return card.split("</article>", 1)[0]


@pytest.mark.django_db
class TestCurriculoPage:
    """A one-page renderiza todas as seções em uma única resposta, em /curriculo."""

    def test_curriculo_returns_200(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        assert response.status_code == 200

    @pytest.mark.parametrize(
        "language, pdf",
        [("pt-br", "davi-oliveira.pdf"), ("en", "en/davi-oliveira.pdf")],
    )
    def test_resume_download_follows_the_language(self, client, language, pdf):
        with override(language):
            html = client.get(reverse("core:curriculo")).content.decode()
        download = f'href="/static/docs/{pdf}" download="davi-oliveira.pdf"'
        # Botão do topo e menu móvel (que a busca ⌘K também usa)
        assert f'<a {download} id="cvButton"' in html
        assert f"<a {download} data-resume-pdf" in html

    def test_curriculo_uses_one_page_template(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        templates = [t.name for t in response.templates]
        assert "core/curriculo.html" in templates
        assert "base.html" in templates

    def test_curriculo_context_has_all_sections(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        for key in ("experiences", "categories", "projects", "certifications", "form"):
            assert key in response.context

    def test_curriculo_contains_section_anchors(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        for anchor in (
            'id="inicio"',
            'id="experiencia"',
            'id="habilidades"',
            'id="projetos"',
            'id="formacao"',
            'id="contatos"',
        ):
            assert anchor in html

    def test_curriculo_renders_seeded_content(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        assert "Atalho Prancheta" in html
        assert "iBeize" in html
        assert "Ecommerce Control" not in html

    def test_hero_tech_matches_approved_design(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        tech = html.split('class="hero-tech"', 1)[1].split("</p>", 1)[0]
        names = re.findall(r"[A-Za-z]+", re.sub(r"<[^>]*>", " ", tech.split(">", 1)[1]))
        assert names == ["Python", "SQL", "PostgreSQL", "Airflow", "Go"]

    def test_closed_apex_card_has_no_links(self, client: Client):
        project = Project.objects.get(slug="apex-reports")
        html = client.get(reverse("core:curriculo")).content.decode()
        card = project_card(html, project)
        assert "github.com/davilimaoliveira7/apex-reports" not in html
        # Repositório privado e sistema fora do ar: nenhum botão, nem vazio
        assert "apexreports.davioliveira.tech" not in html
        assert "project-links" not in card
        assert "Ver demonstração" not in card
        assert "usado em produção" not in card
        assert "Em produção até dez/2026, com 3 mil+ testes." in card

    def test_card_without_links_shows_no_buttons(self, client: Client):
        project = Project.objects.get(slug="apex-reports")
        Project.objects.filter(pk=project.pk).update(live_url="")
        html = client.get(reverse("core:curriculo")).content.decode()
        assert "project-links" not in project_card(html, project)

    def test_demo_link_is_labelled_in_both_languages(self, client: Client):
        project = Project.objects.get(slug="atalho-prancheta")
        Project.objects.filter(pk=project.pk).update(
            live_url="https://exemplo.com/demo/"
        )
        html = client.get(reverse("core:curriculo")).content.decode()
        assert "Ver demonstração" in project_card(html, project)
        with override("en"):
            html = client.get(reverse("core:curriculo")).content.decode()
        assert "View demo" in project_card(html, project)

    def test_projects_are_split_into_solutions_and_studies(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        html = response.content.decode()
        section = html.split('id="projetos"', 1)[1].split("</section>", 1)[0]
        solutions, studies = section.split("studies-heading", 1)
        for project in response.context["projects"]:
            block = solutions if project.category == "solucao" else studies
            assert f'id="projeto-{project.pk}"' in block, project.title
        assert "5 projetos" in solutions
        assert '<article class="project"' not in studies
        # Sem filtros nem modal: os blocos já separam e o card abre a página
        assert "data-filter" not in html
        assert "<template" not in html
        assert "project-dialog" not in html

    @pytest.mark.parametrize("empty", ["estudo", "solucao"])
    def test_block_without_projects_is_hidden(self, client: Client, empty):
        Project.objects.filter(category=empty).delete()
        html = client.get(reverse("core:curriculo")).content.decode()
        assert ("studies-heading" in html) == (empty != "estudo")
        assert ("projects-track" in html) == (empty != "solucao")

    def test_cards_link_to_the_project_page(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        html = response.content.decode()
        for project in response.context["solutions"]:
            card = project_card(html, project)
            url = f"/projetos/{project.slug}/"
            assert f'<a class="project-title" href="{url}">' in card
            # A imagem repete o destino: fica fora do Tab e do leitor de tela
            assert f'href="{url}" tabindex="-1" aria-hidden="true"' in card
            assert "project-sheet" not in card

    def test_solutions_studies_and_courses_are_carousels(self, client):
        html = client.get(reverse("core:curriculo")).content.decode()
        # Três trilhos roláveis e focáveis, cada um com as próprias setas ao
        # lado do título. Experiência é linha do tempo; o resto fica em grade
        carousels = html.split('<div class="carousel" data-carousel')[1:]
        expected = [
            ("projects-track", "Soluções"),
            ("studies-track", "Estudos"),
            ("certs-track", "Cursos & certificações"),
        ]
        assert len(carousels) == html.count("carousel-track") == len(expected)
        for carousel, (track, label) in zip(carousels, expected):
            tag = re.search(r'<div class="carousel-track [^>]*>', carousel)[0]
            assert f'class="carousel-track {track}"' in tag
            assert 'tabindex="0"' in tag and 'role="region"' in tag
            assert 'aria-roledescription="carrossel"' in tag
            assert f'aria-label="{label}"' in tag
            heading = carousel.split(tag, 1)[0]
            assert heading.count('aria-label="Anterior"') == 1
            assert heading.count('aria-label="Próximo"') == 1
            assert carousel.count('class="carousel-progress"') == 1
            assert carousel.startswith(">")
        # Os três funcionam do mesmo jeito: nenhum fixa a página
        assert "data-carousel-pin" not in html
        assert "carousel-stage" not in html
        assert 'class="timeline" data-timeline' in html
        assert 'class="skills-grid"' in html
        assert 'class="education-grid"' in html

    def test_study_cards_alternate_between_collections(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        html = response.content.decode()
        cards = response.context["study_cards"]
        data, python = response.context["collections"]
        assert data.slug == "ciencia-de-dados"
        assert len(cards) == html.count('<article class="study">')
        assert len(cards) == 2 * STUDIES_PER_COLLECTION == 8
        assert [card["collection"] for card in cards] == [
            data.title,
            python.title,
        ] * STUDIES_PER_COLLECTION
        assert [card["path"] for card in cards[::2]] == [
            study["path"] for study in data.study_list[:STUDIES_PER_COLLECTION]
        ]
        first, second = html.split('<article class="study">', 3)[1:3]
        assert "Pipeline ETL com Airflow" in first
        assert "<li>Airflow</li>" in first
        assert "<img" not in first
        assert (
            'href="https://github.com/davilimaoliveira7/banking_system_api"' in second
        )
        assert "<li>SQLite</li>" in second
        # Abaixo do trilho, os links das duas coleções
        links = html.split('class="study-collections"', 1)[1].split("</ul>", 1)[0]
        for project in (python, data):
            assert f'<li id="projeto-{project.pk}">' in links
            assert f'href="/projetos/{project.slug}/"' in links

    def test_uneven_collections_keep_every_study(self, client: Client):
        Project.objects.filter(slug="projetos-python").update(studies="a | Só um")
        cards = client.get(reverse("core:curriculo")).context["study_cards"]
        assert len(cards) == 1 + STUDIES_PER_COLLECTION
        assert cards[1]["title"] == "Só um"

    def test_collections_without_studies_keep_their_links(self, client: Client):
        Project.objects.filter(category="estudo").update(studies="", studies_en="")
        html = client.get(reverse("core:curriculo")).content.decode()
        assert "studies-track" not in html
        assert 'class="study-collections"' in html

    def test_every_experience_is_listed_in_full(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        html = response.content.decode()
        experiences = list(response.context["experiences"])
        assert html.count('<article class="experience">') == len(experiences)
        # Nada de atividades escondidas em rolagem interna do card
        assert "exp-details-scroll" not in html
        for experience in experiences:
            assert experience.company in html
            for detail in experience.details_list:
                assert detail.split()[-1] in html
        assert html.count('class="current-label"') == sum(
            e.is_current for e in experiences
        )

    def test_certification_totals_come_from_records(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        certifications = response.context["certifications"]
        hours = sum(cert.hours or 0 for cert in certifications)
        assert response.context["certification_hours"] == hours
        html = response.content.decode()
        assert f"{len(certifications)} certificações · {hours}h" in html
        assert html.count('<article class="cert">') == len(certifications)

    def test_skill_categories_are_all_visible(self, client: Client):
        response = client.get(reverse("core:curriculo"))
        html = response.content.decode()
        categories = list(response.context["categories"])
        assert html.count('<article class="skill">') == len(categories)

    def test_ui_strings_are_translated_json(self, client: Client):
        with override("en"):
            html = client.get(reverse("core:curriculo")).content.decode()
        payload = html.split('<script id="pf-i18n" type="application/json">', 1)[1]
        strings = json.loads(payload.split("</script>", 1)[0])
        assert strings["noResults"] == "No results. Try another term."
        assert strings["switchLanguage"] == "Mudar para Português"

    @pytest.mark.parametrize(
        "language,path", [("pt-br", "/curriculo/"), ("en", "/en/curriculo/")]
    )
    def test_head_has_canonical_and_hreflang(self, client, language, path, settings):
        # A query string (?sent=1) não pode vazar para a URL canônica
        with override(language):
            html = client.get(reverse("core:curriculo") + "?sent=1").content.decode()
        host = settings.SITE_URL
        assert f'<link rel="canonical" href="{host}{path}">' in html
        assert f'<meta property="og:url" content="{host}{path}">' in html
        assert (
            f'<link rel="alternate" hreflang="pt-br" href="{host}/curriculo/">' in html
        )
        assert (
            f'<link rel="alternate" hreflang="en" href="{host}/en/curriculo/">' in html
        )
        assert (
            f'<link rel="alternate" hreflang="x-default" href="{host}/curriculo/">'
            in html
        )

    def test_hero_preserves_identity_and_actions(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        hero = html.split('<section id="inicio"', 1)[1].split("</section>", 1)[0]

        assert 'aria-labelledby="hero-title"' in hero
        assert 'id="hero-title"' in hero
        # Fotografia aprovada, com dimensões para não deslocar o layout
        assert "images/profile-editorial.webp" in hero
        assert 'width="1086" height="1448"' in hero
        assert 'alt="Retrato de Davi Oliveira"' in hero
        assert 'href="#projetos"' in hero
        assert 'id="cvButton"' in hero
        assert 'class="hero-tech"' in hero
        assert "hero-circuit" not in hero

    @pytest.mark.parametrize(
        "language,title",
        [
            ("pt-br", "Dados.<br>IA aplicada.<br><em>Para negócios.</em>"),
            ("en", "Data.<br>Applied AI.<br><em>For business.</em>"),
        ],
    )
    def test_hero_keeps_translated_content(self, client, language, title):
        with override(language):
            html = client.get(reverse("core:curriculo")).content.decode()
        hero = html.split('<section id="inicio"', 1)[1].split("</section>", 1)[0]
        assert title in hero

    @pytest.mark.parametrize(
        "language,areas,job",
        [
            (
                "pt-br",
                ["Engenharia de Dados", "IA Aplicada", "Engenharia de Software"],
                "Engenheiro de Dados",
            ),
            (
                "en",
                ["Data Engineering", "Applied AI", "Software Engineering"],
                "Data Engineer",
            ),
        ],
    )
    def test_positioning_is_data_and_ai_first(self, client, language, areas, job):
        with override(language):
            html = client.get(reverse("core:curriculo")).content.decode()
        strip = html.split('class="discipline-strip"', 1)[1].split("</ul>", 1)[0]
        assert re.findall(r"<li>(.*?)</li>", strip) == areas
        assert f'"jobTitle": "{job}"' in html
        # Título da aba e do compartilhamento seguem o mesmo posicionamento
        title = re.search(r"<title>(.*?)</title>", html)[1]
        og_title = re.search(r'property="og:title" content="(.*?)"', html)[1]
        assert areas[0] in title and areas[1] in title
        assert areas[0] in og_title and areas[1] in og_title

    @pytest.mark.parametrize(
        ("language", "openings"),
        [
            (
                "pt-br",
                [
                    "Técnico em Informática e bacharel em Engenharia de Software, atuo",
                    "Estou em transição de carreira para a engenharia de dados",
                ],
            ),
            (
                "en",
                [
                    "With a technical degree in Computing and a bachelor",
                    "I am transitioning my career into data engineering",
                ],
            ),
        ],
    )
    def test_about_has_two_paragraphs(self, client, language, openings):
        with override(language):
            html = client.get(reverse("core:curriculo")).content.decode()
        about = html.split('class="about-note"', 1)[1].split("</section>", 1)[0]
        paragraphs = re.findall(r"<p>(.*?)</p>", about, re.S)
        assert len(paragraphs) == 2
        for paragraph, opening in zip(paragraphs, openings, strict=True):
            assert paragraph.startswith(opening)

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_about_does_not_mention_current_job(self, client, language):
        with override(language):
            html = client.get(reverse("core:curriculo")).content.decode()
        about = html.split('class="about-note"', 1)[1].split("</section>", 1)[0]
        assert "Apex" not in about
        # A empresa continua no histórico de experiência
        experience = html.split('id="experiencia"', 1)[1].split("</section>", 1)[0]
        assert "Apex Acelera" in experience

    def test_english_page_translates_interface_and_content(self, client: Client):
        with override("en"):
            html = client.get(reverse("core:curriculo")).content.decode()
        assert "Solutions" in html and "Practice repositories" in html
        assert "Courses & certifications" in html
        assert "Data Engineering and Science" in html
        assert "Baixar currículo" not in html


def project_page(client, slug, language="pt-br"):
    with override(language):
        url = reverse("core:projeto", args=[slug])
    response = client.get(url)
    assert response.status_code == 200
    return response.content.decode()


@pytest.mark.django_db
class TestProjectPage:
    """Cada projeto tem a sua página, em /projetos/<slug>/."""

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_every_project_has_a_page(self, client: Client, language):
        for project in Project.objects.all():
            html = project_page(client, project.slug, language)
            with override(language):
                title, description = project.title_i18n, project.description_i18n
            assert f"<title>{title} - Davi Oliveira</title>" in html
            assert f'<meta name="description" content="{description}">' in html
            assert html.count("<h1") == 1
            assert f"/static/{project.image}" in html

    def test_unknown_project_returns_404(self, client: Client):
        assert client.get("/projetos/nao-existe/").status_code == 404

    def test_head_points_to_the_page_in_both_languages(self, client, settings):
        host = settings.SITE_URL
        path = "projetos/apex-reports/"
        for language, prefix in (("pt-br", "/"), ("en", "/en/")):
            html = project_page(client, "apex-reports", language)
            assert f'<link rel="canonical" href="{host}{prefix}{path}">' in html
            assert f'hreflang="pt-br" href="{host}/{path}"' in html
            assert f'hreflang="en" href="{host}/en/{path}"' in html
            cover = f"{host}/static/images/projects/apex-reports.webp"
            assert f'<meta property="og:image" content="{cover}">' in html
            assert "banner_site.png" not in html

    def test_language_switch_stays_on_the_project(self, client: Client):
        html = project_page(client, "atalho-prancheta")
        form = html.split('id="langForm"', 1)[1].split("</form>", 1)[0]
        assert 'value="/en/projetos/atalho-prancheta/"' in form

    def test_gallery_works_without_js(self, client: Client):
        html = project_page(client, "atalho-prancheta")
        assert html.count("data-gallery-thumb") == 5
        assert html.count('aria-current="true"') == 1
        assert "Tela 5 de 5: Página inicial" in html
        # A miniatura é um link para a imagem; o JS só troca a tela grande
        thumb = html.split('class="gallery-thumb"', 1)[1].split(">", 1)[0]
        assert 'href="/static/images/projects/atalho-prancheta-painel.webp"' in thumb

    def test_gallery_image_enlarges_on_the_page(self, client: Client):
        html = project_page(client, "atalho-prancheta")
        dialog = html.split("data-lightbox ", 1)[1].split("</dialog>", 1)[0]
        assert dialog.count("data-lightbox-step") == 2
        assert "1 / 5" in dialog
        assert 'aria-label="Fechar"' in dialog
        assert 'aria-label="Ampliar imagem"' in html
        english = project_page(client, "atalho-prancheta", "en")
        assert 'aria-label="Enlarge image"' in english
        # Uma tela só: amplia, mas sem setas
        Project.objects.filter(slug="atalho-prancheta").update(
            gallery="images/projects/atalho-prancheta-inicio.webp | Início",
            gallery_en="",
        )
        html = project_page(client, "atalho-prancheta")
        assert "data-lightbox " in html and "data-lightbox-step" not in html

    def test_webp_is_served_as_an_image(self):
        # Sem o tipo, o navegador baixa o arquivo em vez de mostrar
        assert mimetypes.guess_type("tela.webp")[0] == "image/webp"

    def test_project_without_gallery_shows_the_cover(self, client: Client):
        Project.objects.filter(slug="atalho-prancheta").update(gallery="")
        html = project_page(client, "atalho-prancheta")
        assert '<div class="project-figure">' in html
        assert "project-gallery" not in html
        assert "Ver código no GitHub" in html

    def test_studies_list_links_to_the_repository_folders(self, client: Client):
        html = project_page(client, "ciencia-de-dados")
        repo = "https://github.com/davilimaoliveira7/data_science_projects"
        assert f'href="{repo}/tree/HEAD/rfm_customer_segmentation"' in html
        studies = html.split('<ul class="study-list">', 1)[1].split("</ul>", 1)[0]
        assert studies.count("<li>") == 7
        # Em Estudos, a lista ocupa o lugar de Problema e Solução
        assert ">Problema</h2>" not in html
        assert ">Solução</h2>" not in html

    def test_empty_blocks_are_hidden(self, client: Client):
        Project.objects.filter(slug="atalho-prancheta").update(problem="", skills="")
        html = project_page(client, "atalho-prancheta")
        assert ">Contexto</h2>" in html
        assert ">Problema</h2>" not in html
        assert "sheet-skills" not in html

    def test_page_in_english(self, client: Client):
        html = project_page(client, "atalho-prancheta", "en")
        for label in ("Context", "Problem", "Solution", "Skills"):
            assert f'<h2 class="eyebrow">{label}</h2>' in html
        assert "The short code never changes" in html
        assert "O código curto nunca muda" not in html

    def test_next_project_goes_through_all_and_returns(self, client: Client):
        slug, seen = "apex-reports", []
        for _ in range(Project.objects.count()):
            seen.append(slug)
            html = project_page(client, slug)
            slug = re.search(r'class="project-next" href="/projetos/([^/]+)/"', html)[1]
        assert slug == "apex-reports"
        assert len(set(seen)) == len(seen)

    def test_single_project_has_no_next(self, client: Client):
        Project.objects.exclude(slug="apex-reports").delete()
        assert "project-next" not in project_page(client, "apex-reports")

    def test_admin_content_is_escaped(self, client: Client):
        Project.objects.filter(slug="atalho-prancheta").update(
            flow="<script>x</script> | <b>y</b>",
            code_note="<i>z</i>",
            status="<u>w</u>",
        )
        html = project_page(client, "atalho-prancheta")
        assert '<ol class="project-flow">' in html and "project-status" in html
        for raw in ("<script>x", "<b>y", "<i>z", "<u>w"):
            assert raw not in html

    def test_status_badge_only_shows_when_filled(self, client: Client):
        assert "project-status" not in project_page(client, "atalho-prancheta")
        hero = project_page(client, "apex-reports").split("</header>", 2)[1]
        assert '<span class="current-label project-status">Projeto concluído' in hero


def article(html):
    # O estudo de caso tem <article> por análise: vale o último fechamento
    return html.split('<article class="project-page"', 1)[1].rsplit("</article>", 1)[0]


@pytest.mark.django_db
class TestApexCaseStudy:
    """Apex Reports saiu do ar em 29/12/2026: a página é um estudo de caso."""

    IMAGES = "/static/images/projects/apex-reports-"
    SECTIONS = {
        "pt-br": [
            "Resumo",
            "Problema",
            "Solução",
            "As cinco análises",
            "Relatórios em PDF",
            "IA nos relatórios em PDF",
            "Arquitetura",
            "Infraestrutura",
            "Gestão",
            "Decisões técnicas e aprendizados",
        ],
        "en": [
            "Summary",
            "Problem",
            "Solution",
            "The five analyses",
            "PDF reports",
            "AI in the PDF reports",
            "Architecture",
            "Infrastructure",
            "Administration",
            "Technical decisions and lessons",
        ],
    }

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_sections_come_in_order(self, client: Client, language):
        html = article(project_page(client, "apex-reports", language))
        assert re.findall(r'<h2 class="eyebrow">([^<]+)</h2>', html) == (
            self.SECTIONS[language]
        )
        # O estudo ocupa o lugar da galeria e da ficha genérica
        assert "data-gallery" not in html and "sheet-list" not in html

    def test_hero_tells_the_project_is_over(self, client: Client):
        html = project_page(client, "apex-reports")
        hero = html.split('class="project-hero"', 1)[1].split("</header>", 1)[0]
        assert "Projeto concluído" in hero
        assert "O código é privado." in hero
        # Nada que sugira uso pela agência inteira
        assert "ferramenta interna" not in html
        # Sem site nem repositório públicos: nenhum botão no topo
        assert "hero-actions" not in hero and '<a class="button' not in hero
        assert "Ver código no GitHub" not in html
        assert "github.com/davilimaoliveira7/apex-reports" not in html
        english = project_page(client, "apex-reports", "en")
        assert "Completed project" in english
        assert "The source code is private." in english
        assert "internal tool" not in english

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_page_has_no_link_to_the_closed_system(self, client: Client, language):
        html = project_page(client, "apex-reports", language)
        assert "apexreports" not in html
        assert "Ver demonstração" not in html and "View demo" not in html
        # Os únicos links para fora do site são os do rodapé
        outside = set(re.findall(r'href="(https?://[^"]+)"', article(html)))
        assert outside == set()

    def test_summary_states_role_period_and_status(self, client: Client):
        html = article(project_page(client, "apex-reports"))
        facts = html.split('<dl class="case-facts">', 1)[1].split("</dl>", 1)[0]
        assert re.findall(r"<dt>([^<]+)</dt>", facts) == [
            "O que é",
            "Para quem",
            "Meu papel",
            "Período",
            "Situação",
            "Tecnologias",
        ]
        assert "Responsável pelo projeto inteiro" in facts
        assert "Julho a dezembro de 2026." in facts
        assert "saiu do ar em 29/12/2026" in facts
        assert facts.count("<li>") == 13
        # A data de saída do ar aparece uma vez só, aqui
        assert html.count("29/12/2026") == 1
        english = article(project_page(client, "apex-reports", "en"))
        assert "July to December 2026." in english
        assert english.count("December 29, 2026") == 1

    @pytest.mark.parametrize(
        "language,words",
        [
            ("pt-br", ("equipe", "time ", "sozinho", "gestores usavam", "usuários")),
            ("en", ("team", "alone", "managers used", "users")),
        ],
    )
    def test_text_does_not_claim_a_team_used_it(self, client, language, words):
        text = re.sub(
            r"<[^>]+>", " ", article(project_page(client, "apex-reports", language))
        )
        for word in words:
            assert word not in text.lower(), word

    def test_five_analyses_each_ask_a_question(self, client: Client):
        html = article(project_page(client, "apex-reports"))
        block = html.split('<div class="case-analyses">', 1)[1].split("</section>", 1)[
            0
        ]
        assert re.findall(r"<h3>([^<]+)</h3>", block) == [
            "Geral",
            "Desempenho",
            "Verba",
            "Rastreamento",
            "Leitura Rápida",
        ]
        questions = re.findall(r'<p class="case-question">([^<]+)</p>', block)
        assert len(questions) == 5 and all(q.endswith("?") for q in questions)
        assert block.count("data-zoom") == 5
        # Regra que não pôde ser confirmada: fora do texto
        assert "importação" not in block

    def test_ai_and_pdf_copy_match_the_system(self, client: Client):
        html = article(project_page(client, "apex-reports"))
        # A Leitura Rápida gera texto: só quatro análises geram PDF
        assert "Quatro análises geram PDF" in html
        assert "de 2 a 20 campanhas da mesma conta" in html
        assert "Cada análise gera" not in html
        ai = html.split("IA nos relatórios em PDF</h2>", 1)[1].split("</section>", 1)[0]
        assert ai.count("<li>") == 4
        assert "Texto recusado gera uma nova tentativa" in ai
        assert "o relatório mantém o texto que já tinha" in ai
        assert "A Leitura Rápida é diferente" in ai
        assert "<dt>Nos relatórios, o número sai do código, nunca da IA</dt>" in html

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_every_image_is_described_sized_and_lazy(self, client, language):
        html = article(project_page(client, "apex-reports", language))
        figures = re.findall(r'<figure class="case-shot">(.*?)</figure>', html, re.S)
        names = [re.search(r"apex-reports-([\w-]+)\.webp", f)[1] for f in figures]
        assert names == [
            "analise-geral",
            "analise-desempenho",
            "analise-verba",
            "analise-rastreamento",
            "leitura-rapida",
            "pdf-geral",
            "pdf-desempenho",
            "pdf-verba",
            "pdf-rastreamento",
            "pdf-cobranca",
            "painel-gestores",
            "creditos-de-ia",
        ]
        for figure in figures:
            image = re.search(r"<img [^>]+>", figure)[0]
            alt = re.search(r'alt="([^"]*)"', image)[1]
            caption = re.search(r"<figcaption[^>]*>([^<]*)</figcaption>", figure)[1]
            assert len(alt) > 40 and caption.strip(), image
            assert 'loading="lazy"' in image
            assert re.search(r'width="\d+" height="\d+"', image), image
            # O link abre a imagem sem JS e amplia na página com JS
            link = re.search(r"<a [^>]+>", figure)[0]
            assert "data-zoom" in link and "data-width" in link
            src = re.search(r'href="/static/([^"]+)"', link)[1]
            assert finders.find(src), src
        # Uma só imagem ampliada para a página, com setas
        dialog = html.split("data-zoom-lightbox", 1)[1].split("</dialog>", 1)[0]
        assert dialog.count("data-lightbox-step") == 2
        # A tela inicial saiu: repetia a capa do vídeo
        assert len(figures) == 12 and "apex-reports-inicio" not in html

    def test_management_copy_describes_what_the_system_allowed(self, client):
        html = article(project_page(client, "apex-reports"))
        assert "o Gestor podia usar as análises com o próprio saldo" in html
        assert "o Gestor usava" not in html
        english = article(project_page(client, "apex-reports", "en"))
        assert "a Manager could run the analyses using their own balance" in english
        assert "the report keeps the text it already had" in english

    def test_captions_are_translated(self, client: Client):
        english = article(project_page(client, "apex-reports", "en"))
        assert "Overview: figures read from the spreadsheet" in english
        assert "Análise Geral" not in english and "Resumo" not in english
        assert "Budget (excerpt)" in english

    def test_budget_pdf_is_cropped_above_the_technical_note(self):
        from PIL import Image

        with Image.open(
            finders.find("images/projects/apex-reports-pdf-verba.webp")
        ) as image:
            assert image.size == (910, 774)

    def test_video_is_light_silent_and_pausable(self, client: Client):
        html = article(project_page(client, "apex-reports"))
        video = re.search(r"<video [^>]+>", html)[0]
        # Sem autoplay no HTML: quem decide é o main.js, que respeita
        # prefers-reduced-motion; sem JS ficam os controles do navegador
        assert "autoplay" not in video
        for attribute in ("muted", "loop", "playsinline", "controls"):
            assert f" {attribute}" in video
        assert 'preload="none"' in video and "aria-label=" in video
        assert 'width="1000" height="626"' in video
        assert f'poster="{self.IMAGES}demo-capa.webp"' in video
        sources = re.findall(r'<source src="/static/([^"]+)" type="([^"]+)">', html)
        assert [kind for _, kind in sources] == ["video/webm", "video/mp4"]
        for src, _ in sources:
            file = finders.find(src)
            assert file and 0 < len(open(file, "rb").read()) < 1_000_000, src
        assert ".gif" not in html
        assert "data-video-toggle" in html and 'data-pause="Pausar vídeo"' in html

    @pytest.mark.parametrize(
        "language,notice",
        [("pt-br", "loja e números fictícios"), ("en", "fictional store")],
    )
    def test_fictional_data_notice_appears_once(self, client, language, notice):
        html = article(project_page(client, "apex-reports", language))
        assert html.count(notice) == 1
        assert html.count('class="case-notice"') == 1

    def test_architecture_is_html_not_an_image(self, client: Client):
        html = article(project_page(client, "apex-reports"))
        diagram = html.split('<ol class="arch"', 1)[1].split("</ol>", 1)[0]
        assert "<img" not in diagram
        assert re.findall(r'<span class="arch-node">([^<]+)</span>', diagram) == [
            "Gestor",
            "Nginx",
            "Gunicorn e Django",
            "Leitura do arquivo e cálculo",
            "Ficha de dados",
            "OpenAI",
            "Conferência",
            "Revisão",
            "PDF",
        ]
        assert "PostgreSQL" in diagram and "opcional" in diagram
        aside = html.split('class="arch-aside"', 1)[1].split("</p>", 1)[0]
        assert "Timer do systemd" in aside and "Custo oficial da OpenAI" in aside

    def test_other_projects_keep_the_gallery_and_sheet(self, client: Client):
        html = project_page(client, "atalho-prancheta")
        assert "data-gallery" in html and "project-sheet" in html
        assert "case-video" not in html and "data-zoom-lightbox" not in html


@pytest.mark.django_db
class TestApexStudioCaseStudy:
    """Apex Studio: estudo de caso com vídeo vertical e clipes dos recursos."""

    IMAGES = "/static/images/projects/apex-studio"
    SECTIONS = {
        "pt-br": [
            "Resumo",
            "Finalidade",
            "Problema",
            "Solução",
            "Recursos visuais",
            "Funcionalidades",
            "Como funciona e infraestrutura",
            "Tecnologias",
            "Padrão de entrega",
            "Decisões técnicas e aprendizados",
        ],
        "en": [
            "Summary",
            "Purpose",
            "Problem",
            "Solution",
            "Visual features",
            "Features",
            "How it works and infrastructure",
            "Technologies",
            "Delivery standard",
            "Technical decisions and lessons",
        ],
    }
    CLIPS = ["legenda", "transicao", "entrada-saida", "motion"]

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_sections_come_in_order(self, client: Client, language):
        html = article(project_page(client, "apex-studio", language))
        assert re.findall(r'<h2 class="eyebrow">([^<]+)</h2>', html) == (
            self.SECTIONS[language]
        )
        assert "data-gallery" not in html and "sheet-list" not in html

    def test_hero_has_the_badge_and_no_buttons(self, client: Client):
        html = project_page(client, "apex-studio")
        hero = html.split('class="project-hero"', 1)[1].split("</header>", 1)[0]
        assert "Projeto concluído" in hero and "O código é privado." in hero
        assert "Do bruto ao arquivo pronto. 239 testes." in hero
        assert "hero-actions" not in hero and '<a class="button' not in hero
        english = project_page(client, "apex-studio", "en")
        assert "Completed project" in english
        assert "The source code is private." in english
        assert "From raw footage to the finished file. 239 tests." in english

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_only_github_link_is_the_heditor_credit(self, client: Client, language):
        html = article(project_page(client, "apex-studio", language))
        assert re.findall(r'href="(https://github\.com/[^"]*)"', html) == [
            "https://github.com/pycodebr/heditor"
        ]
        assert "Ver demonstração" not in html and "View demo" not in html
        assert "Ver código no GitHub" not in html and "View code" not in html

    def test_card_has_the_cover_and_no_links(self, client: Client):
        project = Project.objects.get(slug="apex-studio")
        with override("pt-br"):
            html = client.get(reverse("core:curriculo")).content.decode()
        card = project_card(html, project)
        assert f"{self.IMAGES}.webp" in card
        assert '<a class="project-title" href="/projetos/apex-studio/">' in card
        assert "github.com" not in card and "project-links" not in card

    def test_head_sitemap_and_next_project(self, client: Client, settings):
        host = settings.SITE_URL
        path = "projetos/apex-studio/"
        for language, prefix in (("pt-br", "/"), ("en", "/en/")):
            html = project_page(client, "apex-studio", language)
            assert f'<link rel="canonical" href="{host}{prefix}{path}">' in html
            assert f'hreflang="en" href="{host}/en/{path}"' in html
            assert (
                f'<meta property="og:image" content="{host}{self.IMAGES}.webp">' in html
            )
        assert '<meta name="description" content="Motor de edição de vídeo' in (
            project_page(client, "apex-studio")
        )
        xml = client.get("/sitemap.xml").content.decode()
        assert f"<loc>{host}/{path}</loc>" in xml
        assert f"<loc>{host}/en/{path}</loc>" in xml
        # O mais recente abre a volta: leva ao Apex Reports, e o último volta a ele
        html = project_page(client, "apex-studio")
        assert 'class="project-next" href="/projetos/apex-reports/"' in html
        last = Project.objects.filter(category="estudo").last()
        html = project_page(client, last.slug)
        assert 'class="project-next" href="/projetos/apex-studio/"' in html

    def test_summary_sits_beside_the_video(self, client: Client):
        html = article(project_page(client, "apex-studio"))
        opening = html.split('<div class="case-open">', 1)[1]
        opening = opening.split('<div class="project-sheet">', 1)[0]
        assert opening.index("<video") < opening.index('<dl class="case-facts">')
        for fact in (
            "Motor de edição, usado pelo terminal",
            "Usado na Apex Acelera.",
            "Responsável pelo projeto inteiro, do produto ao código.",
            "Novembro a dezembro de 2026.",
            "<dd>Concluído.</dd>",
        ):
            assert fact in opening, fact
        english = article(project_page(client, "apex-studio", "en"))
        assert "Responsible for the whole project, from product to code." in english
        assert "November to December 2026." in english

    @pytest.mark.parametrize(
        "language, titles",
        [("pt-br", ["Resumo", "Finalidade"]), ("en", ["Summary", "Purpose"])],
    )
    def test_purpose_fills_the_column_beside_the_video(self, client, language, titles):
        # Finalidade fica na coluna do Resumo; a ficha abaixo começa em Problema
        html = article(project_page(client, "apex-studio", language))
        opening = html.split('<div class="case-open">', 1)[1]
        opening, sheet = opening.split('<div class="project-sheet">', 1)
        side = opening.split('<div class="case-side">', 1)[1]
        assert "<video" not in side
        assert re.findall(r'<h2 class="eyebrow">([^<]+)</h2>', side) == titles
        assert side.index('class="case-summary"') < side.index('class="case-purpose"')
        assert opening.count("</section>") == 2
        first = re.search(r'<h2 class="eyebrow">([^<]+)</h2>', sheet).group(1)
        assert first == self.SECTIONS[language][2]

    def test_main_video_is_vertical_silent_and_pausable(self, client: Client):
        html = article(project_page(client, "apex-studio"))
        opening = html.split('<div class="case-open">', 1)[1]
        opening = opening.split("</figure>", 1)[0]
        assert '<figure class="case-video is-vertical" data-video>' in html
        video = re.search(r"<video [^>]+>", opening)[0]
        # Sem autoplay no HTML: quem decide é o main.js, que respeita
        # prefers-reduced-motion; sem JS ficam os controles do navegador
        assert "autoplay" not in html
        for attribute in ("muted", "loop", "playsinline", "controls"):
            assert f" {attribute}" in video
        assert 'preload="none"' in video and "aria-label=" in video
        # Proporção do arquivo (9:16): o quadro não corta nem estica
        assert 'width="720" height="1280"' in video
        assert f'poster="{self.IMAGES}-demo-capa.webp"' in video
        sources = re.findall(r'<source src="/static/([^"]+)" type="([^"]+)">', opening)
        assert [kind for _, kind in sources] == ["video/webm", "video/mp4"]
        for src, _ in sources:
            file = finders.find(src)
            assert file and 0 < len(open(file, "rb").read()) < 1_500_000, src
        assert 'data-pause="Pausar vídeo"' in opening
        assert "em 21 segundos. A cafeteria é fictícia." in opening
        english = article(project_page(client, "apex-studio", "en"))
        assert "in 21 seconds. The coffee shop is fictional." in english

    @pytest.mark.parametrize(
        "language,titles,pause",
        [
            (
                "pt-br",
                [
                    "Legenda por palavra",
                    "Transição de cena",
                    "Entrada e saída",
                    "Motion em camadas",
                ],
                "Pausar clipe",
            ),
            (
                "en",
                [
                    "Word-by-word captions",
                    "Scene transition",
                    "Entrances and exits",
                    "Layered motion",
                ],
                "Pause clip",
            ),
        ],
    )
    def test_each_feature_has_a_lazy_clip(self, client, language, titles, pause):
        html = article(project_page(client, "apex-studio", language))
        clips = re.findall(r'<li class="case-clip">(.*?)</li>', html, re.S)
        assert len(clips) == 4
        for clip, name, title in zip(clips, self.CLIPS, titles, strict=True):
            video = re.search(r"<video [^>]+>", clip)[0]
            for attribute in ("muted", "loop", "playsinline", "controls"):
                assert f" {attribute}" in video
            # Só é baixado quando o main.js manda tocar, perto da área visível
            assert 'preload="none"' in video and "autoplay" not in video
            assert 'width="540" height="960"' in video
            assert f'poster="{self.IMAGES}-{name}.webp"' in video
            assert re.search(r'aria-label="[^"]{30,}"', video)
            assert f'<source src="{self.IMAGES}-{name}.mp4" type="video/mp4">' in clip
            for extension in ("mp4", "webp"):
                file = finders.find(f"images/projects/apex-studio-{name}.{extension}")
                assert file and 0 < len(open(file, "rb").read()) < 500_000
            # Cada botão de pausa leva o nome do seu clipe
            assert f'data-pause="{pause}: {title}"' in clip
            assert f"<h3>{title}</h3>" in clip

    def test_engine_has_eight_blocks_and_two_extras(self, client: Client):
        html = article(project_page(client, "apex-studio"))
        blocks = html.split('<ol class="case-blocks">', 1)[1].split("</ol>", 1)[0]
        assert re.findall(r"<h3>([^<]+)</h3>", blocks) == [
            "Entrada",
            "Transcrição",
            "Corte",
            "Imagem",
            "Texto",
            "Motion e som",
            "Saídas",
            "Conferência",
        ]
        # O HDR é convertido pela cor, e a regra da fala vale para as etiquetas
        assert "para a cor sair como o esperado" in blocks
        assert "recusa" not in blocks
        assert "As etiquetas mostram só o que a pessoa fala." in blocks
        # Os dois itens extras vêm depois da lista, num grupo separado dela
        extras = html.split('<ol class="case-blocks">', 1)[1].split("</ol>", 1)[1]
        extras = extras.split("</dl>", 1)[0]
        assert '<dl class="project-highlights case-two case-extras">' in extras
        assert re.findall(r"<dt>([^<]+)</dt>", extras) == [
            "Cadastro de clientes",
            "Montagem do pedido (apex prompt)",
        ]
        english = article(project_page(client, "apex-studio", "en"))
        blocks = english.split('<ol class="case-blocks">', 1)[1].split("</ol>", 1)[0]
        assert re.findall(r"<h3>([^<]+)</h3>", blocks)[-1] == "Checks"
        assert "so the colours come out as expected" in blocks
        assert "Tags only show what the person says." in blocks

    def test_heditor_gets_the_credit(self, client: Client):
        html = article(project_page(client, "apex-studio"))
        credit = html.split("<dt>Base: heditor</dt>", 1)[1].split("</div>", 1)[0]
        assert "um projeto de código aberto da PycodeBR, com licença MIT" in credit
        assert (
            '(<a class="case-link" href="https://github.com/pycodebr/heditor" '
            'target="_blank" rel="noopener">pycodebr/heditor</a>)' in credit
        )
        assert "<dt>O que eu construí por cima</dt>" in html
        english = article(project_page(client, "apex-studio", "en"))
        assert "an open source project by PycodeBR, under the MIT licence" in english
        assert "<dt>What I built on top</dt>" in english

    def test_flow_diagram_is_html_not_an_image(self, client: Client):
        html = article(project_page(client, "apex-studio"))
        diagram = html.split('<ol class="arch"', 1)[1].split("</ol>", 1)[0]
        assert "<img" not in diagram
        assert re.findall(r'<span class="arch-node">([^<]+)</span>', diagram) == [
            "Bruto",
            "Pedido",
            "Agente",
            "Render",
            "Conferência",
            "Entrega",
        ]
        for chip in (
            "apex prompt",
            "Claude Code ou Codex",
            "heditor",
            "apex verificar",
        ):
            assert f'<span class="arch-chip">{chip}</span>' in diagram
        aside = html.split('class="arch-aside"', 1)[1].split("</p>", 1)[0]
        assert "Google Drive, envio manual" in aside
        english = article(project_page(client, "apex-studio", "en"))
        diagram = english.split('<ol class="arch"', 1)[1].split("</ol>", 1)[0]
        assert re.findall(r'<span class="arch-node">([^<]+)</span>', diagram) == [
            "Raw footage",
            "Request",
            "Agent",
            "Render",
            "Check",
            "Delivery",
        ]

    @pytest.mark.parametrize(
        "language,caption",
        [
            ("pt-br", "Área segura: os textos ficam entre as duas linhas."),
            ("en", "Safe area: text stays between the two lines."),
        ],
    )
    def test_delivery_standard_shows_the_safe_area(self, client, language, caption):
        html = article(project_page(client, "apex-studio", language))
        figures = re.findall(r'<figure class="case-shot">(.*?)</figure>', html, re.S)
        assert len(figures) == 1
        figure = figures[0]
        src = f"{self.IMAGES}-area-segura.webp"
        assert f'<img src="{src}" width="720" height="1280" loading="lazy"' in figure
        assert re.search(r' alt="[^"]{40,}"', figure)
        assert f'data-caption="{caption}"' in figure
        from PIL import Image

        with Image.open(
            finders.find("images/projects/apex-studio-area-segura.webp")
        ) as im:
            assert im.size == (720, 1280)
        # A imagem amplia na mesma caixa do Apex Reports
        assert html.count("data-zoom-lightbox") == 1
        standard = html.split('<div class="case-safe">', 1)[1].split("</section>", 1)[0]
        for value in ("1080×1920", "4:5", "H.264, 30 fps, SDR BT.709.", "−14 LUFS"):
            assert value in standard, value
        assert "285" in standard and "1248" in standard

    @pytest.mark.parametrize("language", ["pt-br", "en"])
    def test_page_exposes_no_client_path_or_fake_number(self, client, language):
        text = re.sub(
            r"<[^>]+>", " ", article(project_page(client, "apex-studio", language))
        ).lower()
        # Nada de caminho pessoal, pasta interna ou cliente além da Apex Acelera
        for private in ("~/", "/home/", ".venv", ".heditor", "clientes/", "c:\\"):
            assert private not in text, private
        # O total de testes aparece no topo e em Qualidade, e só ali
        assert text.count("239") == 2
        assert "sozinho" not in text and "depoimento" not in text


@pytest.mark.django_db
class TestFavicon:
    @pytest.mark.parametrize("url_name", ["core:home", "core:curriculo"])
    def test_pages_link_the_brand_icon(self, client: Client, url_name):
        html = client.get(reverse(url_name)).content.decode()
        # Os ícones levam versão no endereço (?v=): navegadores guardam favicon
        # por muito tempo e não veriam uma troca de cor sem ela
        icons = re.findall(
            r'<link rel="(?:icon|apple-touch-icon)" href="([^"]+)"', html
        )
        assert [href.split("?")[0] for href in icons] == [
            "/static/images/favicon-32.png",
            "/static/images/favicon.svg",
            "/static/images/apple-touch-icon.png",
        ]
        assert all("?v=" in href for href in icons)
        assert 'type="image/svg+xml"' in html

    def test_favicon_dot_uses_the_brand_blue(self, settings):
        favicon = settings.STATICFILES_DIRS[0] / "images" / "favicon.svg"
        svg = favicon.read_text(encoding="utf-8")
        assert 'fill="#33adcc"' in svg
        assert "#d32e34" not in svg

    @pytest.mark.parametrize("url_name", ["core:home", "core:curriculo"])
    def test_header_brand_shows_the_icon(self, client: Client, url_name):
        html = client.get(reverse(url_name)).content.decode()
        header = html.split('<header class="header">', 1)[1].split("</header>", 1)[0]
        brand = header.split('class="brand"', 1)[1].split("</a>", 1)[0]
        assert '<svg class="brand-icon"' in brand
        assert 'aria-hidden="true"' in brand
        assert 'aria-label="Davi Oliveira — Hub"' in brand

    @pytest.mark.parametrize("url_name", ["core:home", "core:curriculo"])
    def test_footer_brand_shows_the_icon(self, client: Client, url_name):
        html = client.get(reverse(url_name)).content.decode()
        footer = html.split('<footer class="footer">', 1)[1].split("</footer>", 1)[0]
        brand = footer.split('class="brand"', 1)[1].split("</a>", 1)[0]
        assert '<svg class="brand-icon"' in brand
        assert f'href="{reverse("core:home")}"' in footer

    def test_icon_files_exist(self, settings):
        static_dir = settings.STATICFILES_DIRS[0] / "images"
        for name in ("favicon.svg", "favicon-32.png", "apple-touch-icon.png"):
            assert (static_dir / name).is_file()


@pytest.mark.django_db
class TestSeoEndpoints:
    def test_robots_txt_blocks_admin_and_points_to_sitemap(
        self, client: Client, settings
    ):
        response = client.get("/robots.txt")
        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/plain")
        body = response.content.decode()
        assert "Disallow: /admin/" in body
        assert f"Sitemap: {settings.SITE_URL}/sitemap.xml" in body

    def test_sitemap_lists_home_in_both_languages(self, client: Client, settings):
        response = client.get("/sitemap.xml")
        assert response.status_code == 200
        xml = response.content.decode()
        assert f"<loc>{settings.SITE_URL}/</loc>" in xml
        assert f"<loc>{settings.SITE_URL}/en/</loc>" in xml
        assert 'hreflang="en"' in xml

    def test_sitemap_lists_curriculo_in_both_languages(self, client: Client, settings):
        response = client.get("/sitemap.xml")
        xml = response.content.decode()
        assert f"<loc>{settings.SITE_URL}/curriculo/</loc>" in xml
        assert f"<loc>{settings.SITE_URL}/en/curriculo/</loc>" in xml

    def test_sitemap_lists_every_project_in_both_languages(
        self, client: Client, settings
    ):
        xml = client.get("/sitemap.xml").content.decode()
        for slug in Project.objects.values_list("slug", flat=True):
            assert f"<loc>{settings.SITE_URL}/projetos/{slug}/</loc>" in xml
            assert f"<loc>{settings.SITE_URL}/en/projetos/{slug}/</loc>" in xml

    def test_sitemap_domain_follows_site_url_setting(self, client: Client, settings):
        settings.SITE_URL = "https://example.com"
        xml = client.get("/sitemap.xml").content.decode()
        assert "<loc>https://example.com/</loc>" in xml
        assert "testserver" not in xml

    def test_json_ld_person_uses_site_url(self, client: Client, settings):
        html = client.get(reverse("core:curriculo")).content.decode()
        assert '"@type": "Person"' in html
        assert f'"url": "{settings.SITE_URL}/"' in html


@pytest.mark.django_db
class TestLegacyRedirects:
    """As URLs do site multipágina viram 301 para as âncoras da one-page."""

    @pytest.mark.parametrize(
        "url_name,anchor",
        [
            ("core:sobre", "#inicio"),
            ("core:competencias", "#habilidades"),
            ("core:projetos", "#projetos"),
            ("core:experiencias", "#experiencia"),
            ("core:formacao", "#formacao"),
            ("core:contato", "#contatos"),
        ],
    )
    def test_legacy_page_redirects_permanently(self, client: Client, url_name, anchor):
        response = client.get(reverse(url_name))
        assert response.status_code == 301
        assert response.url == reverse("core:curriculo") + anchor


VALID_CONTACT = {
    "name": "João Silva",
    "email": "joao@email.com",
    "message": "Mensagem de teste",
}


@pytest.mark.django_db
class TestContatoView:
    """Formulário de contato: POST em /contato/, renderizado na one-page."""

    def test_post_valid_saves_contact(self, client: Client):
        response = client.post(reverse("core:contato"), VALID_CONTACT)
        assert response.status_code == 302
        assert Contact.objects.count() == 1
        contact = Contact.objects.first()
        assert contact.name == "João Silva"
        assert contact.email == "joao@email.com"

    def test_post_valid_sends_email(self, client: Client, mailoutbox, settings):
        settings.CONTACT_EMAIL = "dono@email.com"
        client.post(reverse("core:contato"), VALID_CONTACT)
        assert len(mailoutbox) == 1
        email = mailoutbox[0]
        assert "João Silva" in email.subject
        assert email.to == ["dono@email.com"]
        # Responder a notificação vai direto para quem escreveu
        assert email.reply_to == ["joao@email.com"]

    def test_smtp_failure_still_saves_and_redirects(self, client: Client):
        with patch(
            "apps.core.views.EmailMessage.send", side_effect=SMTPException("down")
        ):
            response = client.post(reverse("core:contato"), VALID_CONTACT)
        assert response.status_code == 302
        assert response.url == reverse("core:curriculo") + "?sent=1#contatos"
        assert Contact.objects.count() == 1

    def test_post_valid_redirects_to_contact_section(self, client: Client):
        response = client.post(reverse("core:contato"), VALID_CONTACT)
        assert response.status_code == 302
        assert response.url == reverse("core:curriculo") + "?sent=1#contatos"

    def test_email_sender_shows_the_portfolio_name(self, client, mailoutbox):
        client.post(reverse("core:contato"), VALID_CONTACT)
        # O cabeçalho sai codificado por causa do acento: decodifica como o Gmail
        sender = str(make_header(decode_header(mailoutbox[0].message()["From"])))
        assert sender.startswith("Portfólio Davi Oliveira <")

    def test_honeypot_discards_spam_silently(self, client: Client, mailoutbox):
        data = {**VALID_CONTACT, "website": "https://spam.example"}
        response = client.post(reverse("core:contato"), data)
        # O bot vê o mesmo sucesso, mas nada é salvo nem enviado
        assert response.status_code == 302
        assert response.url == reverse("core:curriculo") + "?sent=1#contatos"
        assert Contact.objects.count() == 0
        assert mailoutbox == []

    def test_honeypot_field_is_hidden_from_visitors(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        assert '<div class="hp-field" aria-hidden="true">' in html
        assert 'name="website" tabindex="-1" autocomplete="off"' in html

    def test_sent_flag_shows_confirmation(self, client: Client):
        html = client.get(reverse("core:curriculo") + "?sent=1").content.decode()
        assert "form-success" in html

    def test_post_invalid_does_not_save(self, client: Client):
        data = {"name": "", "email": "invalido", "message": ""}
        client.post(reverse("core:contato"), data)
        assert Contact.objects.count() == 0

    def test_post_invalid_rerenders_home_with_errors(self, client: Client):
        data = {"name": "", "email": "invalido", "message": ""}
        response = client.post(reverse("core:contato"), data)
        assert response.status_code == 200
        assert "core/curriculo.html" in [t.name for t in response.templates]
        assert response.context["form"].errors

    def test_invalid_fields_are_marked_and_keep_submitted_values(self, client):
        data = {"name": "Ana", "email": "invalido", "message": ""}
        html = client.post(reverse("core:contato"), data).content.decode()
        # Erro ligado ao campo para leitores de tela, valor digitado preservado
        assert 'aria-invalid="true" aria-describedby="email-error"' in html
        assert 'id="email-error"' in html
        assert 'id="message-error"' in html
        assert 'value="Ana"' in html
        assert 'value="invalido"' in html
        assert "form-success" not in html

    def test_form_posts_to_backend_not_mailto(self, client: Client):
        html = client.get(reverse("core:curriculo")).content.decode()
        form = html.split('id="contact-form"', 1)[0].rsplit("<form", 1)[1]
        assert f'action="{reverse("core:contato")}"' in form
        assert 'method="post"' in form
        assert "csrfmiddlewaretoken" in html


@pytest.mark.django_db
class TestLanguageSwitch:
    def test_switch_keeps_page_and_anchor(self, client: Client):
        response = client.post(
            reverse("set_language"),
            {"language": "en", "next": "/curriculo/#projetos"},
        )
        assert response.status_code == 302
        assert response.url == "/en/curriculo/#projetos"

    def test_switch_back_to_portuguese(self, client: Client):
        # O formulário da página em inglês já envia o caminho em português
        response = client.post(
            reverse("set_language"),
            {"language": "pt-br", "next": "/curriculo/#experiencia"},
        )
        assert response.url == "/curriculo/#experiencia"

    @pytest.mark.parametrize(
        "language,next_path,target",
        [("pt-br", "/en/curriculo/", "en"), ("en", "/curriculo/", "pt-br")],
    )
    def test_header_form_targets_the_other_language(
        self, client, language, next_path, target
    ):
        with override(language):
            html = client.get(reverse("core:curriculo")).content.decode()
        form = html.split('id="langForm"', 1)[1].split("</form>", 1)[0]
        assert f'name="next" type="hidden" value="{next_path}"' in form
        assert f'name="language" type="hidden" value="{target}"' in form


@pytest.mark.django_db
class TestNotFoundPage:
    """Endereço inexistente: a página 404 tem a cara do site e leva aos projetos."""

    @pytest.mark.parametrize(
        "path, title, projects",
        [
            ("/nao-existe/", "Página não encontrada", "/curriculo/#projetos"),
            ("/projetos/nao-existe/", "Página não encontrada", "/curriculo/#projetos"),
            ("/en/nope/", "Page not found", "/en/curriculo/#projetos"),
        ],
    )
    def test_uses_the_site_layout(self, client: Client, path, title, projects):
        # O override devolve o idioma: a visita em inglês o deixaria ativo
        with override("pt-br"):
            response = client.get(path)
        html = response.content.decode()
        assert response.status_code == 404
        assert "404.html" in [t.name for t in response.templates]
        assert f">{title}</h1>" in html
        assert f'class="button solid" href="{projects}"' in html
        assert 'id="paletteTrigger"' in html

    def test_lists_the_solutions(self, client: Client):
        html = client.get("/nao-existe/").content.decode()
        main = html.split('id="main-content"', 1)[1].split("</main>", 1)[0]
        assert 'href="/projetos/apex-reports/"' in main
        assert "/projetos/ciencia-de-dados/" not in main

    def test_is_not_indexed_and_language_switch_goes_home(self, client: Client):
        html = client.get("/nao-existe/").content.decode()
        assert '<meta name="robots" content="noindex">' in html
        assert 'rel="canonical"' not in html and "hreflang" not in html
        assert '<input name="next" type="hidden" value="/en/">' in html
