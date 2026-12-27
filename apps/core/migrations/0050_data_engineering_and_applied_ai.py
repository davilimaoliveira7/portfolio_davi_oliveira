# Reposiciona o conteúdo para "Engenharia de Dados e IA Aplicada, para negócios":
# - Habilidades em seis trilhas, com dados primeiro e engenharia de software
#   (Python e Go) como base; Infraestrutura fica como está
# - Experiência: os textos não mudam, só a ordem das atividades e das tags
# - Projetos: novo texto do card do Apex Reports; a coleção de dados ganha nome,
#   textos e tags e passa à frente da coleção de Python (o slug é o mesmo)

from importlib import import_module

from django.db import migrations

resume = import_module("apps.core.migrations.0029_match_new_resume")
copy = import_module("apps.core.migrations.0041_software_data_ai_copy")

INFRASTRUCTURE = resume.NEW_CATEGORIES[-1]

NEW_CATEGORIES = [
    {
        "name": "Engenharia de Dados",
        "name_en": "Data Engineering",
        "icon": "fas fa-table",
        "order": 0,
        "skills": [
            ("Python: pandas e NumPy", "Python: pandas and NumPy", "fab fa-python"),
            ("Pipelines ETL/ELT", "ETL/ELT pipelines", "fas fa-random"),
            ("Apache Airflow", "", "fas fa-wind"),
            ("Ingestão de dados via APIs", "Data ingestion via APIs", "fas fa-cogs"),
            ("Modelagem dimensional", "Dimensional modeling", "fas fa-project-diagram"),
            ("Data warehouse", "", "fas fa-warehouse"),
            ("Qualidade de dados", "Data quality", "fas fa-check-double"),
        ],
    },
    {
        "name": "SQL e Plataformas",
        "name_en": "SQL and Platforms",
        "icon": "fas fa-database",
        "order": 1,
        "skills": [
            ("SQL avançado", "Advanced SQL", "fas fa-database"),
            ("PostgreSQL (PL/pgSQL, triggers)", "", "fas fa-database"),
            ("DuckDB", "", "fas fa-database"),
            ("MongoDB", "", "fas fa-database"),
            ("Databricks", "", "fas fa-cloud"),
        ],
    },
    {
        "name": "IA Aplicada",
        "name_en": "Applied AI",
        "icon": "fas fa-brain",
        "order": 2,
        "skills": [
            ("LLMs via API (Claude, OpenAI, Gemini)", "", "fas fa-robot"),
            ("RAG/pgvector", "", "fas fa-stream"),
            ("Agentes de IA", "AI agents", "fas fa-microchip"),
            ("Extração de documentos", "Document extraction", "fas fa-file-alt"),
            ("scikit-learn", "", "fas fa-microchip"),
        ],
    },
    {
        "name": "Engenharia de Software",
        "name_en": "Software Engineering",
        "icon": "fas fa-server",
        "order": 3,
        "skills": [
            (
                "Python: FastAPI, Django, DRF e Django Ninja",
                "Python: FastAPI, Django, DRF, and Django Ninja",
                "fab fa-python",
            ),
            ("Go: Gin e Fiber", "Go: Gin and Fiber", "fas fa-code"),
            ("REST/OpenAPI", "", "fas fa-file-code"),
            ("JWT/OAuth2", "", "fas fa-key"),
            ("ORMs e asyncio", "ORMs and asyncio", "fas fa-layer-group"),
            ("Redis/Celery", "", "fas fa-sync-alt"),
            ("Clean Architecture/SOLID", "", "fas fa-cubes"),
            ("Pytest/TDD", "", "fas fa-vial"),
        ],
    },
    {**INFRASTRUCTURE, "order": 4},
    {
        "name": "BI e Negócio",
        "name_en": "BI and Business",
        "icon": "fas fa-chart-line",
        "order": 5,
        "skills": [
            ("Power BI", "", "fas fa-chart-pie"),
            ("Excel", "", "fas fa-file-excel"),
            (
                "Dashboards e relatórios gerenciais",
                "Dashboards and management reports",
                "fas fa-chart-bar",
            ),
            (
                "KPIs, CAC, ROAS e funil de vendas",
                "KPIs, CAC, ROAS, and sales funnel",
                "fas fa-chart-line",
            ),
        ],
    },
]


def _old_skill(skill):
    # A 0041 trocou o nome de uma habilidade criada pela 0029
    if skill[0] == copy.SKILL["old"]["name"]:
        return (copy.SKILL["new"]["name"], copy.SKILL["new"]["name_en"], skill[2])
    return skill


# Estado deixado pelas migrações 0029 e 0041, para reverter
OLD_CATEGORIES = [
    {**category, "skills": [_old_skill(skill) for skill in category["skills"]]}
    for category in resume.NEW_CATEGORIES
]

APEX = {"company": "Apex Acelera"}
HIPER = {"company": "Hiper Morada Nova", "role": "Assistente Administrativo"}

# Nas duas experiências, a nova ordem das atividades é a inversa da atual
REORDERED = [APEX, HIPER]

# (experiência, tags antes e depois)
EXPERIENCE_TAGS = [
    (
        APEX,
        {
            "old": {
                "skills": "Meta Ads, Tráfego Pago, CAC, ROAS, Dados, Indicadores, "
                "Python, APIs, ETL",
                "skills_en": "Meta Ads, Paid Traffic, CAC, ROAS, Data, Indicators, "
                "Python, APIs, ETL",
            },
            "new": {
                "skills": "Python, ETL, APIs, Dados, Meta Ads, Tráfego Pago, CAC, ROAS, "
                "Indicadores",
                "skills_en": "Python, ETL, APIs, Data, Meta Ads, Paid Traffic, CAC, ROAS, "
                "Indicators",
            },
        },
    ),
    (
        HIPER,
        {
            "old": {
                "skills": "NF-e, SysPDV, Excel, Dashboards, Relatórios Gerenciais",
                "skills_en": "NF-e, SysPDV, Excel, Dashboards, Management Reports",
            },
            "new": {
                "skills": "Excel, Dashboards, Relatórios Gerenciais, NF-e, SysPDV",
                "skills_en": "Excel, Dashboards, Management Reports, NF-e, SysPDV",
            },
        },
    ),
]

# slug -> campos antes e depois
PROJECTS = {
    "apex-reports": {
        "old": {
            "description": "Relatórios PDF e mensagens ao cliente a partir do Meta "
            "Ads, em produção e com mais de 3 mil testes.",
            "description_en": "PDF reports and client messages from Meta Ads data, "
            "live in production with over 3,000 tests.",
        },
        "new": {
            "description": "Dados do Meta Ads conciliados e transformados em KPIs e "
            "relatórios, com IA conferida por código.",
            "description_en": "Meta Ads data reconciled and turned into KPIs and "
            "reports, with AI output checked by code.",
        },
    },
    "ciencia-de-dados": {
        "old": {
            "title": "Projetos de Ciência de Dados",
            "title_en": "Data Science Projects",
            "description": "Coleção de análises exploratórias e modelos de machine "
            "learning aplicados a problemas reais.",
            "description_en": "Collection of exploratory analyses and "
            "machine-learning models applied to real-world problems.",
            "tags": "Python, Pandas, Scikit-learn, Airflow, Jupyter",
            "context": "Repositório de estudos e casos práticos em ciência de "
            "dados, da estatística ao machine learning, com dados de problemas "
            "reais de negócio.",
            "context_en": "A repository of studies and hands-on cases in data "
            "science, from statistics to machine learning, using data from real "
            "business problems.",
            "order": 0,
        },
        "new": {
            "title": "Engenharia e Ciência de Dados",
            "title_en": "Data Engineering and Science",
            "description": "Pipeline com Airflow, data warehouse em PostgreSQL, SQL "
            "com DuckDB e machine learning.",
            "description_en": "Airflow pipeline, PostgreSQL data warehouse, SQL with "
            "DuckDB, and machine learning.",
            "tags": "Python, SQL, Airflow, PostgreSQL, DuckDB",
            "context": "Repositório de estudos e casos práticos em engenharia e "
            "ciência de dados, do pipeline e do data warehouse ao machine "
            "learning.",
            "context_en": "A repository of studies and hands-on cases in data "
            "engineering and data science, from pipelines and data warehousing to "
            "machine learning.",
            "order": 1,
        },
    },
    "projetos-python": {"old": {"order": 1}, "new": {"order": 0}},
}


def _invert_details(experiences):
    for lookup in REORDERED:
        for experience in experiences.filter(**lookup):
            for field in ("details", "details_en"):
                lines = getattr(experience, field).splitlines()
                setattr(experience, field, "\n".join(reversed(lines)))
            experience.save(update_fields=["details", "details_en"])


def _write(apps, schema_editor, categories, state):
    alias = schema_editor.connection.alias
    resume._write_categories(apps, alias, categories)

    experiences = apps.get_model("core", "Experience").objects.using(alias)
    _invert_details(experiences)
    for lookup, tags in EXPERIENCE_TAGS:
        experiences.filter(**lookup).update(**tags[state])

    projects = apps.get_model("core", "Project").objects.using(alias)
    for slug, fields in PROJECTS.items():
        projects.filter(slug=slug).update(**fields[state])


def apply_content(apps, schema_editor):
    _write(apps, schema_editor, NEW_CATEGORIES, "new")


def restore_content(apps, schema_editor):
    _write(apps, schema_editor, OLD_CATEGORIES, "old")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0049_fix_collection_tags"),
    ]

    operations = [
        migrations.RunPython(apply_content, restore_content),
    ]
