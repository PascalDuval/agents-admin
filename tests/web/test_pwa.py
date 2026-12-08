"""PWA (J17) : page d'accueil, fichiers statiques, poids, sécurité et exemples de réponses JSON."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent_admin.agent.models import Answer
from agent_admin.web.app import STATIC_DIR, create_app

FIXTURES = Path(__file__).parents[1] / "fixtures" / "web"


def fake_agent(question, **kwargs) -> Answer:
    return Answer(kind="orientation", short_answer="", main_source="", orientation="Test.")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(answer_fn=fake_agent))


def test_home_page_is_served_with_required_elements(client):
    response = client.get("/")
    html = response.text
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<html lang="fr">' in html
    assert "Vous parlez à une IA" in html and 'href="conditions.html"' in html
    assert 'id="question"' in html and '<label for="question"' in html and 'id="envoyer"' in html
    assert 'id="micro"' in html and "Appuyez pour parler" in html
    assert len(re.findall(r'class="tuile" data-theme=', html)) == 6
    assert 'role="switch"' in html and "J'aide quelqu'un" in html
    assert 'aria-live="polite"' in html


def test_checklist_screen_and_buttons_are_enabled_at_j18(client):
    html = client.get("/").text
    assert 'id="ecran-checklist"' in html and '<h1 id="titre-checklist" tabindex="-1">Ma checklist</h1>' in html
    for button_id in ("ouvrir-checklist", "partager", "partager-checklist", "telecharger-pdf", "retour-reponse"):
        tag = re.search(rf'<button[^>]*id="{button_id}"[^>]*>', html)
        assert tag and "disabled" not in tag.group(0), button_id
    assert "Enregistrer au format PDF" in html
    assert len(re.findall(r"<h1\b", html)) == 3  # un h1 par écran


def test_print_stylesheet_and_share_without_server():
    css = (STATIC_DIR / "app.css").read_text(encoding="utf-8")
    assert "@media print" in css and "☑" in css and "☐" in css
    js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert "navigator.share" in js and "window.print()" in js and "afterprint" in js
    assert "history.pushState" in js and "popstate" in js
    # Seules routes appelées : la question et la suppression de session ; le partage n'appelle aucun serveur.
    assert sorted(set(re.findall(r'"(/api/[a-z/]*)', js))) == ["/api/chat", "/api/session/"]
    assert "XMLHttpRequest" not in js and "sendBeacon" not in js


def test_content_security_policy_is_unchanged_at_j18(client):
    assert client.get("/").headers["content-security-policy"] == (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


@pytest.mark.parametrize("path, mime", [
    ("/app.js", "text/javascript"),
    ("/app.css", "text/css"),
    ("/conditions.html", "text/html"),
])
def test_static_files_have_the_right_mime_type(client, path, mime):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].split(";")[0] == mime


def test_conditions_page_has_the_ai_mention(client):
    html = client.get("/conditions.html").text
    assert '<html lang="fr">' in html and "Vous parlez à une IA" in html


def test_security_headers_on_the_page(client):
    headers = client.get("/").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "same-origin"
    csp = headers["content-security-policy"]
    assert "default-src 'self'" in csp and "script-src 'self'" in csp and "frame-ancestors 'none'" in csp


def test_page_weight_is_under_100_kb():
    total = sum(p.stat().st_size for p in STATIC_DIR.rglob("*") if p.is_file() and p.suffix in
                {".html", ".css", ".js", ".webmanifest"})
    assert total < 100 * 1024


def test_no_inline_script_or_style_and_no_innerhtml():
    """Compatibles avec la CSP ; le texte de l'API n'est jamais injecté comme HTML."""
    for page in STATIC_DIR.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), page.name
        assert "<style" not in html and " style=" not in html and not re.search(r"\son[a-z]+=", html), page.name
    js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"\.(innerHTML|outerHTML|insertAdjacentHTML)\b", js)
    assert "eval(" not in js and "document.write" not in js


def test_no_external_resource_is_loaded():
    for page in STATIC_DIR.glob("*.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r'<(script|link|img)[^>]+(src|href)="(https?:)?//', html), page.name


def test_client_side_timeout_and_no_local_storage_at_j17():
    js = (STATIC_DIR / "app.js").read_text(encoding="utf-8")
    assert "TIMEOUT_MS = 45000" in js
    assert "localStorage" not in js and "indexedDB" not in js  # historique local au J19


@pytest.mark.parametrize("name, kind", [
    ("reponse", "reponse"), ("clarification", "clarification"), ("reponse_apres_choix", "reponse"),
    ("ou_aller", "reponse"), ("urgence", "reponse"), ("orientation", "orientation"), ("budget", "orientation"),
])
def test_response_fixtures_have_the_api_format(name, kind):
    data = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    assert data["kind"] == kind
    for key in ("session", "texte_a_lire", "mentions", "sources", "steps", "questions", "ou_aller", "urgence"):
        assert key in data, key
    assert data["mentions"]["donnees"] == "Service-Public.gouv.fr / DILA"
    assert "debug" not in data


def test_fixtures_cover_the_special_cases():
    load = lambda name: json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))  # noqa: E731
    assert load("urgence")["urgence"].startswith("En cas de danger")
    assert load("ou_aller")["ou_aller"]["guichets"][0]["telephones"]
    assert load("clarification")["questions"][0]["choices"][-1] == "Je ne sais pas"
    assert load("orientation")["interlocuteurs"][0]["key"] == "france_services"


# --- Mode démonstration (réponses d'exemple, sans Mistral) ------------------------------------

@pytest.mark.parametrize("question, name", [
    ("Mon mari me frappe", "urgence"),
    ("Comment faire ma carte grise ?", "clarification"),
    ("Voiture", "reponse_apres_choix"),
    ("Où refaire ma carte d'identité ? J'habite à Nantua.", "ou_aller"),
    ("Ma carte d'identité expire", "reponse"),
])
def test_demo_picks_the_example_by_keywords(question, name):
    from agent_admin.web.demo import pick_example

    assert pick_example(question) == name


def test_demo_app_streams_an_example_without_mistral():
    from agent_admin.web import sse
    from agent_admin.web.demo import create_demo_app

    demo = TestClient(create_demo_app(delay=0))
    response = demo.post("/api/chat", json={"question": "Mon mari me frappe"})
    events = sse.parse(response.text)
    assert [name for name, _ in events] == ["statut", "statut", "reponse", "fin"]
    assert events[2][1]["urgence"].startswith("En cas de danger")
    assert demo.get("/").status_code == 200 and "content-security-policy" in demo.get("/").headers
