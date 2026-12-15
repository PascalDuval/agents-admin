"""Pages légales (J24) : mentions légales, conditions, données personnelles, accessibilité."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent_admin import config
from agent_admin.agent.models import Answer
from agent_admin.web import limits
from agent_admin.web.app import (
    PLACEHOLDER,
    STATIC_DIR,
    check_production_pages,
    create_app,
    placeholders_left,
)
from agent_admin.web.retours import RETENTION_MONTHS
from agent_admin.web.sessions import SessionStore

LEGAL_PAGES = ("mentions-legales.html", "conditions.html", "donnees-personnelles.html", "accessibilite.html")
FOOTER_LINKS = tuple(f'href="{page}"' for page in LEGAL_PAGES)


def fake_agent(question, **kwargs) -> Answer:
    return Answer(kind="orientation", short_answer="", main_source="", orientation="Test.")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(answer_fn=fake_agent, environment=""))


def read(page: str) -> str:
    return (STATIC_DIR / page).read_text(encoding="utf-8")


def visible_text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


@pytest.mark.parametrize("page", LEGAL_PAGES)
def test_legal_page_is_served_with_the_common_elements(client, page):
    response = client.get("/" + page)
    html = response.text
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    assert '<html lang="fr">' in html
    assert len(re.findall(r"<h1\b", html)) == 1
    assert 'href="./"' in html and "Retour à l'accueil" in html
    assert "Vous parlez à une IA" in html
    assert "Service indépendant, non officiel" in html
    for link in FOOTER_LINKS:
        assert link in html, (page, link)


def test_home_page_footer_links_every_legal_page_and_says_independent(client):
    html = client.get("/").text
    footer = html.split('<footer class="pied">')[1]
    for link in FOOTER_LINKS:
        assert link in footer, link
    assert "Service indépendant, non officiel" in footer
    assert 'href="donnees-personnelles.html#voix"' in html  # près du micro


@pytest.mark.parametrize("page", ("index.html",) + LEGAL_PAGES)
def test_no_official_logo_or_name(page):
    html = read(page)
    assert "marianne" not in html.lower()
    assert "<img" not in html and "<svg" not in html  # aucun logo dans les pages
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    assert "gouv" not in title.lower() and "officiel" not in title.lower()
    assert '<p class="marque">Mes démarches</p>' in html or page == "index.html"


def test_mentions_give_the_exact_licence_source_and_models():
    html = read("mentions-legales.html")
    assert "Service-Public.gouv.fr / DILA" in html
    assert "Open Licence, version 2.0 (Etalab)" in html
    assert 'href="https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf"' in html
    from agent_admin.web.app import DILA_DOWNLOAD_URL

    assert DILA_DOWNLOAD_URL in html
    assert "data-fiches-du" in html and "data-fichier" in html and '<script src="app.js" defer></script>' in html
    assert "Annuaire de l'administration" in html
    for model in (config.MODEL_ANSWER, config.MODEL_SMALL, config.MODEL_EMBED):  # noms tirés de config.py
        assert model in html, model


def test_personal_data_table_matches_the_code():
    html = read("donnees-personnelles.html")
    text = visible_text(html)
    assert html.count('<th scope="col">') == 4 and html.count('<th scope="row">') >= 5
    assert "<caption>" in html
    assert f"{int(SessionStore().ttl // 60)} minutes au plus" in text
    limiter = limits.RateLimiter()
    assert f"{limiter.per_minute} questions par minute et {limiter.per_day} par jour" in text
    assert "jamais écrite dans un fichier" in text
    assert f"{RETENTION_MONTHS} mois" in text
    assert "30 jours au plus" in text and "Seulement sur votre téléphone" in text
    assert "sans question, réponse, commune ni IP" in text
    assert "Mistral AI" in text and 'id="voix"' in html
    assert "puis 30 jours pour détecter les abus" in text  # politique de confidentialité de Mistral, § 5
    assert 'href="https://www.cnil.fr/fr/plaintes"' in html


def test_conditions_cover_the_required_points():
    text = visible_text(read("conditions.html"))
    for words in ("appelez le 112", "conseil juridique", "vérifiez sur la fiche", "Responsabilité",
                  "10 questions par minute et 100 par jour", "gratuit pendant la période de test",
                  "droit français", "Version du", "12 mois"):
        assert words in text, words
    assert "Page provisoire" not in text


def test_accessibility_statement_does_not_claim_conformity():
    text = visible_text(read("accessibilite.html"))
    assert "non conforme" in text and "aucun audit complet" in text
    assert "partiellement conforme" not in text and "totalement conforme" not in text
    assert "Défenseur des droits" in text and "Libre réponse 71120" in text


def test_report_form_and_service_worker_link_the_legal_pages():
    js = read("app.js")
    assert 'href: "donnees-personnelles.html"' in js
    sw = read("sw.js")
    assert 'const CACHE = "mes-demarches-v2";' in sw
    for page in LEGAL_PAGES:
        assert f'"/{page}"' in sw, page


# --- Emplacements « [À COMPLÉTER : …] » interdits en production -------------------------------------------------

def test_placeholders_left_lists_pages_still_to_fill(tmp_path: Path):
    (tmp_path / "a.html").write_text("<p>[À COMPLÉTER : contact]</p>", encoding="utf-8")
    (tmp_path / "b.html").write_text("<p>Rempli</p>", encoding="utf-8")
    (tmp_path / "c.js").write_text(f"// {PLACEHOLDER} ignoré hors HTML", encoding="utf-8")
    assert placeholders_left(tmp_path) == ["a.html"]
    assert placeholders_left(tmp_path / "absent") == []


@pytest.mark.parametrize("environment", (None, "", "dev", "test"))
def test_placeholders_are_allowed_outside_production(tmp_path: Path, environment):
    (tmp_path / "a.html").write_text("[À COMPLÉTER : hébergeur]", encoding="utf-8")
    check_production_pages(environment, tmp_path)


@pytest.mark.parametrize("environment", ("production", " Production "))
def test_production_refuses_to_start_with_placeholders(tmp_path: Path, environment):
    (tmp_path / "mentions-legales.html").write_text("[À COMPLÉTER : hébergeur]", encoding="utf-8")
    with pytest.raises(RuntimeError, match="mentions-legales.html"):
        check_production_pages(environment, tmp_path)


def test_production_starts_when_every_page_is_filled(tmp_path: Path):
    (tmp_path / "mentions-legales.html").write_text("Hébergeur : Exemple", encoding="utf-8")
    check_production_pages("production", tmp_path)


def test_create_app_checks_the_environment_variable(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    if placeholders_left():  # J24 : les pages contiennent encore des emplacements à remplir au J25
        with pytest.raises(RuntimeError, match="Pages légales incomplètes"):
            create_app(answer_fn=fake_agent)
    else:
        create_app(answer_fn=fake_agent)
    create_app(answer_fn=fake_agent, environment="dev")  # valeur explicite prioritaire


# --- J25 : pages complétées (choix de Pascal, 15/12/2026) --------------------------------------------------------

def test_every_placeholder_is_filled_for_production():
    assert placeholders_left() == []
    create_app(answer_fn=fake_agent, environment="production")  # démarre


def test_mentions_name_the_publisher_and_the_host():
    text = visible_text(read("mentions-legales.html"))
    assert "Éditeur : Pascal Duval" in text and "Directeur de la publication : Pascal Duval" in text
    assert "Koyeb" in text and "RCS Nanterre 850 183 948" in text and "92100 Boulogne-Billancourt" in text
    assert "Francfort" in text


def test_personal_data_page_gives_the_legal_basis_and_the_host_logs():
    text = visible_text(read("donnees-personnelles.html"))
    assert "Intérêt légitime (article 6.1.f du RGPD)" in text
    assert "Non publiée par l'hébergeur" in text and "l'hébergeur la voit passer à chaque visite" in text
