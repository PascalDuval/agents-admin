"""Tests de l'API web (J16) : TestClient FastAPI, agent simulé, aucun appel réseau."""

import logging
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from agent_admin.agent.models import Answer, ClarifyQuestion, Sourced, SourceInfo
from agent_admin.web import sse
from agent_admin.web.app import BODY_ERROR, QUESTION_ERROR, TOURS_MESSAGE, create_app
from agent_admin.web.limits import BUDGET_MESSAGE, RATE_MINUTE_MESSAGE, BudgetGuard, RateLimiter
from agent_admin.web.sessions import SessionStore

SECRET_QUESTION = "Ma question très personnelle sur mon divorce à Nantua"


def reponse(text="Faites la demande en mairie.") -> Answer:
    return Answer(kind="reponse", short_answer=text, main_source="F1",
                  steps=[Sourced("Prenez rendez-vous sur https://exemple.fr en mairie.", "F1")],
                  sources={"F1": SourceInfo("F1", "Carte d'identité", "https://sp/F1", date(2026, 1, 2))},
                  debug={"recherche": ("reformulation", []), "cout_modele_dollars": 0.004})


def clarification() -> Answer:
    return Answer(kind="clarification", short_answer="", main_source="F1",
                  questions=[ClarifyQuestion("De quel véhicule s'agit-il ?", ["Voiture", "Moto", "Je ne sais pas"])],
                  debug={"recherche": ("reformulation", [])})


class FakeAgent:
    """Agent simulé : renvoie les réponses du script dans l'ordre et garde la trace des appels."""

    def __init__(self, *script):
        self.script = list(script)
        self.calls = []

    def __call__(self, question, historique=(), aidant=False, commune=None, on_progress=None):
        self.calls.append({"question": question, "historique": list(historique), "aidant": aidant,
                           "commune": commune, "choices": [list(t.choices) for t in historique]})
        if on_progress:
            on_progress("redaction")
        step = self.script.pop(0) if self.script else reponse()
        if isinstance(step, Exception):
            raise step
        return step


def client(agent=None, **kwargs) -> TestClient:
    kwargs.setdefault("health_db", lambda: True)
    kwargs.setdefault("health_fiches", lambda: "08/12/2026")
    kwargs.setdefault("health_maj", lambda: "ok")
    return TestClient(create_app(answer_fn=agent or FakeAgent(), **kwargs))


def ask(c, question="Comment refaire ma carte d'identité ?", **body):
    return c.post("/api/chat?flux=0", json={"question": question, **body})


# --- Santé --------------------------------------------------------------------------------

def test_health_simple_and_complete():
    c = client()
    data = c.get("/api/health").json()
    assert data["statut"] == "ok" and data["modele"] and "base" not in data
    assert c.get("/api/health?complet=1").json()["base"] == "ok"

    def broken():
        raise RuntimeError("postgresql://utilisateur:motdepasse@hote/base")
    data = client(health_db=broken).get("/api/health?complet=1").json()
    assert data["base"] == "erreur" and "motdepasse" not in str(data)


def test_health_complete_gives_the_date_of_the_fiches_and_the_update_status():
    """J21 : date de l'archive en base et état de la mise à jour, sans détail technique."""
    data = client().get("/api/health?complet=1").json()
    assert data["fiches_du"] == "08/12/2026" and data["maj"] == "ok"
    assert "fiches_du" not in client().get("/api/health").json()

    def broken():
        raise RuntimeError("postgresql://utilisateur:motdepasse@hote/base")
    data = client(health_fiches=broken, health_maj=lambda: "alerte").get("/api/health?complet=1").json()
    assert data["fiches_du"] == "inconnu" and data["maj"] == "alerte" and "motdepasse" not in str(data)


# --- Chat sans flux et en flux -------------------------------------------------------------

def test_chat_without_stream_returns_answer_session_speech_and_mentions():
    data = ask(client()).json()
    assert data["kind"] == "reponse" and data["short_answer"] == "Faites la demande en mairie."
    assert re.fullmatch(r"[0-9a-f-]{36}", data["session"])
    assert "[" not in data["texte_a_lire"] and "http" not in data["texte_a_lire"]
    assert "Étape 1 : Prenez rendez-vous sur en mairie." in data["texte_a_lire"]
    assert data["mentions"]["donnees"] == "Service-Public.gouv.fr / DILA"
    assert data["mentions"]["url_telechargement"].startswith("https://www.data.gouv.fr/")
    assert "debug" not in data


def test_stream_events_in_order():
    response = client().post("/api/chat", json={"question": "Carte d'identité ?"})
    assert response.headers["content-type"].startswith("text/event-stream")
    events = sse.parse(response.text)
    assert [name for name, _ in events] == ["statut", "statut", "reponse", "fin"]
    assert events[0][1]["etape"] == "recherche" and events[1][1]["etape"] == "redaction"
    assert events[2][1]["kind"] == "reponse" and events[2][1]["session"]


def test_agent_error_gives_error_event_then_end():
    events = sse.parse(client(FakeAgent(RuntimeError("panne"))).post("/api/chat", json={"question": "Q ?"}).text)
    names = [name for name, _ in events]
    assert names[0] == "statut" and names[-2:] == ["erreur", "fin"] and "reponse" not in names
    assert "France Services" in events[-2][1]["message"]
    response = ask(client(FakeAgent(RuntimeError("panne"))))
    assert response.status_code == 503 and "France Services" in response.json()["erreur"]


# --- Validation -----------------------------------------------------------------------------

@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_question_length_is_checked(question):
    response = ask(client(), question)
    assert response.status_code == 422 and response.json()["erreur"] == QUESTION_ERROR


def test_body_too_large_is_refused():
    response = client().post("/api/chat?flux=0", json={"question": "Q ?", "commune": "x" * 20_000})
    assert response.status_code == 413 and response.json()["erreur"] == BODY_ERROR


# --- Sessions ------------------------------------------------------------------------------

def test_session_created_by_server_reused_and_unknown_replaced():
    agent = FakeAgent(reponse("Un."), reponse("Deux."), reponse("Trois."))
    c = client(agent)
    first = ask(c).json()["session"]
    assert ask(c, "Et ensuite ?", session=first).json()["session"] == first
    assert len(agent.calls[1]["historique"]) == 1  # le tour précédent est transmis à l'agent
    other = ask(c, "Autre ?", session="choisi-par-le-client").json()["session"]
    assert other not in (first, "choisi-par-le-client") and agent.calls[2]["historique"] == []


def test_session_expires_after_inactivity():
    now = [0.0]
    store = SessionStore(ttl_seconds=30 * 60, clock=lambda: now[0])
    c = client(FakeAgent(), store=store)
    session = ask(c).json()["session"]
    now[0] += 31 * 60
    assert ask(c, session=session).json()["session"] != session


def test_turn_limit_answers_without_calling_the_agent():
    agent = FakeAgent()
    c = client(agent, max_tours=2)
    session = ask(c).json()["session"]
    ask(c, session=session)
    data = ask(c, session=session).json()
    assert data["orientation"] == TOURS_MESSAGE and len(agent.calls) == 2


def test_delete_session_always_204():
    agent = FakeAgent()
    c = client(agent)
    session = ask(c).json()["session"]
    assert c.delete(f"/api/session/{session}").status_code == 204
    assert c.delete("/api/session/inconnue").status_code == 204
    assert ask(c, session=session).json()["session"] != session


def test_clarification_then_choice():
    agent = FakeAgent(clarification(), reponse("Pour une voiture d'occasion…"))
    c = client(agent)
    first = ask(c, "Comment faire ma carte grise ?").json()
    assert first["kind"] == "clarification" and first["questions"][0]["choices"][-1] == "Je ne sais pas"
    second = ask(c, "Voiture", session=first["session"], choix=["Voiture"]).json()
    assert second["short_answer"] == "Pour une voiture d'occasion…"
    assert agent.calls[1]["question"] == "Comment faire ma carte grise ?"  # question d'origine
    assert agent.calls[1]["choices"] == [["Voiture"]]
    assert "Choix : Voiture, Moto, ou Je ne sais pas." in first["texte_a_lire"]


# --- Protections ---------------------------------------------------------------------------

def test_rate_limit_gives_429(caplog):
    caplog.set_level(logging.INFO)
    c = client(limiter=RateLimiter(per_minute=10, per_day=100))
    assert all(ask(c).status_code == 200 for _ in range(10))
    response = ask(c)
    assert response.status_code == 429 and response.json()["erreur"] == RATE_MINUTE_MESSAGE
    assert "type=limite" in caplog.text and "http=429" in caplog.text


def test_rate_limit_per_day_and_sliding_minute():
    now = [0.0]
    limiter = RateLimiter(per_minute=2, per_day=3, clock=lambda: now[0])
    assert limiter.check("ip") is None and limiter.check("ip") is None and limiter.check("ip")
    now[0] += 61
    assert limiter.check("ip") is None and "demain" in limiter.check("ip")
    assert limiter.check("autre ip") is None


def test_budget_guard_stops_calling_the_agent():
    agent = FakeAgent()
    budget = BudgetGuard(limit=0.004)
    c = client(agent, budget=budget)
    ask(c)  # 0,004 $ (modèle) + recherche : limite franchie
    data = ask(c).json()
    assert data["orientation"] == BUDGET_MESSAGE and len(agent.calls) == 1 and budget.spent > 0.004


def test_budget_resets_at_midnight():
    day = [date(2026, 12, 7)]
    budget = BudgetGuard(limit=0.01, today=lambda: day[0])
    budget.add(0.02)
    assert budget.exceeded()
    day[0] = date(2026, 12, 8)
    assert not budget.exceeded()


def test_cors_refused_by_default_and_allowed_when_configured():
    response = client().post("/api/chat?flux=0", json={"question": "Q ?"}, headers={"Origin": "https://autre.fr"})
    assert "access-control-allow-origin" not in response.headers
    allowed = client(cors_origins=["http://localhost:5173"]).post(
        "/api/chat?flux=0", json={"question": "Q ?"}, headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_security_headers():
    response = client().get("/api/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "same-origin"


# --- Données personnelles ------------------------------------------------------------------

def test_nothing_written_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = client(FakeAgent(clarification(), reponse()))
    session = ask(c, SECRET_QUESTION).json()["session"]
    ask(c, "Voiture", session=session, choix=["Voiture"])
    c.delete(f"/api/session/{session}")
    assert list(tmp_path.rglob("*")) == []


def test_logs_never_contain_the_question_answer_or_commune(caplog):
    caplog.set_level(logging.DEBUG)
    c = client(FakeAgent(reponse("Réponse confidentielle"), RuntimeError(SECRET_QUESTION)))
    ask(c, SECRET_QUESTION, commune="Nantua")
    c.post("/api/chat", json={"question": SECRET_QUESTION})
    text = caplog.text
    assert "requete=" in text and "type=reponse" in text and "fiches=F1" in text
    for secret in ("divorce", "Nantua", "confidentielle", "testclient"):
        assert secret not in text, secret


def test_uvicorn_access_log_with_ip_is_disabled():
    client()
    assert logging.getLogger("uvicorn.access").disabled


def test_oldest_sessions_are_dropped_beyond_the_limit():
    now = [0.0]
    store = SessionStore(max_sessions=2, clock=lambda: now[0])
    first, _ = store.open(None)
    now[0] += 1
    second, _ = store.open(None)
    now[0] += 1
    third, _ = store.open(None)
    assert len(store) == 2 and store.open(second)[0] == second and store.open(third)[0] == third
    assert store.open(first)[0] != first  # la plus ancienne a été supprimée
    assert third


def test_speech_text_keeps_the_where_to_go_note_without_link():
    from agent_admin.agent.ou_aller import NOTE_TITRE_IDENTITE, OuAller
    from agent_admin.agent.render import render_speech
    from agent_admin.tools.annuaire import Guichet
    answer = reponse()
    answer.ou_aller = OuAller(pivot="mairie", note=NOTE_TITRE_IDENTITE, guichets=[Guichet(
        "1", "Mairie - Nantua", ["17 rue de l'Hôtel-de-Ville", "01130 Nantua"], "01130", "Nantua",
        telephones=["04 74 75 20 55"], url_annuaire="https://lannuaire.service-public.gouv.fr/x")])
    text = render_speech(answer)
    assert "Mairie - Nantua, 17 rue de l'Hôtel-de-Ville, 01130 Nantua. Téléphone : 04 74 75 20 55." in text
    assert "Toutes les mairies ne délivrent pas les cartes d'identité" in text and "http" not in text
