"""Retours des usagers (J20) : POST /api/retour, nettoyage du commentaire, table, lecture, démo."""

import logging
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from agent_admin.agent.models import Answer
from agent_admin.agent.prompts import PROMPT_VERSION
from agent_admin.web.app import create_app
from agent_admin.web.limits import RateLimiter
from agent_admin.web.retours import (CATEGORIES, COLUMNS, COMMENT_ERROR, RETOUR_ERROR, RETOUR_LIMIT, SCHEMA_PATH,
                                     MemoryRetourStore, NeonRetourStore, Retour, clean_comment, fetch, main,
                                     summarize)

VOTE = {"type": "utile", "utile": True, "fiche": "F21089", "kind": "reponse", "aidant": False, "historique": False}
REPORT = {"type": "signalement", "categorie": "pas_clair", "commentaire": "La 2e étape est floue.",
          "fiche": "F1050", "kind": "reponse", "aidant": True, "historique": True}


def fake_agent(question, **kwargs) -> Answer:
    return Answer(kind="orientation", short_answer="", main_source="", orientation="Test.")


class BrokenStore:
    def save(self, retour):
        raise ConnectionError("postgresql://utilisateur:secret@hote/base commentaire : appelez-moi")


@pytest.fixture()
def store() -> MemoryRetourStore:
    return MemoryRetourStore()


@pytest.fixture()
def client(store) -> TestClient:
    return TestClient(create_app(answer_fn=fake_agent, retours=store, today=lambda: date(2026, 12, 8)))


# --- Route ------------------------------------------------------------------------------------

def test_vote_is_saved_with_server_fields(client, store):
    response = client.post("/api/retour", json=VOTE)
    assert response.status_code == 204 and response.content == b""
    saved = store.items[0]
    assert saved.type == "utile" and saved.utile is True and saved.fiche == "F21089"
    assert saved.jour == date(2026, 12, 8) and saved.prompt_version == PROMPT_VERSION and saved.commit


def test_report_is_saved_with_cleaned_comment(client, store):
    body = dict(REPORT, commentaire="appelez-moi au 06 12 34 56 78 ou toto@exemple.fr")
    assert client.post("/api/retour", json=body).status_code == 204
    saved = store.items[0]
    assert saved.categorie == "pas_clair" and saved.aidant is True and saved.historique is True
    assert saved.commentaire == "appelez-moi au [numéro] ou [e-mail]"


@pytest.mark.parametrize("change", [
    {"question": "Ma carte d'identité expire"},  # champ inconnu : jamais la question
    {"session": "00000000-0000-4000-8000-000000000000"},
    {"reponse": "texte"},
    {"categorie": "inconnue"},
    {"fiche": "F21089; DROP TABLE retours"},
    {"fiche": "21089"},
    {"kind": "clarification"},
    {"type": "autre"},
])
def test_invalid_report_is_refused_in_french(client, store, change):
    response = client.post("/api/retour", json=dict(REPORT, **change))
    assert response.status_code == 422
    assert response.json() == {"erreur": "Requête invalide : vérifiez les champs envoyés."}
    assert not store.items


def test_comment_over_300_characters_is_refused(client, store):
    response = client.post("/api/retour", json=dict(REPORT, commentaire="x" * 301))
    assert response.status_code == 422 and response.json() == {"erreur": COMMENT_ERROR}
    assert client.post("/api/retour", json=dict(REPORT, commentaire="x" * 300)).status_code == 204


@pytest.mark.parametrize("body", [
    {"type": "utile", "kind": "reponse"},  # vote sans oui ni non
    {"type": "utile", "utile": False, "categorie": "autre", "kind": "reponse"},
    {"type": "signalement", "kind": "reponse"},  # signalement sans problème choisi
    {"type": "signalement", "categorie": "autre", "utile": True, "kind": "reponse"},
])
def test_inconsistent_bodies_are_refused(client, store, body):
    assert client.post("/api/retour", json=body).status_code == 422 and not store.items


def test_twenty_feedbacks_per_day_and_per_ip(store):
    client = TestClient(create_app(answer_fn=fake_agent, retours=store,
                                   retour_limiter=RateLimiter(per_minute=100, per_day=20)))
    codes = [client.post("/api/retour", json=VOTE).status_code for _ in range(21)]
    assert codes == [204] * 20 + [429]
    assert client.post("/api/retour", json=VOTE).json() == {"erreur": RETOUR_LIMIT}
    assert len(store.items) == 20


def test_feedback_limit_is_separate_from_questions(store):
    client = TestClient(create_app(answer_fn=fake_agent, retours=store, limiter=RateLimiter(per_minute=1, per_day=1)))
    assert client.post("/api/chat?flux=0", json={"question": "Bonjour"}).status_code == 200
    assert client.post("/api/chat?flux=0", json={"question": "Bonjour"}).status_code == 429
    assert client.post("/api/retour", json=VOTE).status_code == 204


def test_database_error_gives_503_without_details_in_the_log(caplog):
    client = TestClient(create_app(answer_fn=fake_agent, retours=BrokenStore()))
    with caplog.at_level(logging.INFO, logger="agent_admin.web.app"):
        response = client.post("/api/retour", json=dict(REPORT, commentaire="Mon voisin Jean ne comprend pas"))
    assert response.status_code == 503 and response.json() == {"erreur": RETOUR_ERROR}
    text = caplog.text + response.text
    assert "ConnectionError" in caplog.text
    for secret in ("secret", "postgresql://", "appelez-moi", "Jean", "voisin"):
        assert secret not in text


def test_log_never_contains_the_comment_nor_the_ip(client, caplog):
    with caplog.at_level(logging.INFO, logger="agent_admin.web.app"):
        client.post("/api/retour", json=dict(REPORT, commentaire="Mon voisin Jean ne comprend pas"))
    assert "type=signalement" in caplog.text and "http=204" in caplog.text
    assert "Jean" not in caplog.text and "testclient" not in caplog.text


# --- Nettoyage du commentaire ------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("Écrivez-moi : jean.dupont+test@exemple.fr merci", "Écrivez-moi : [e-mail] merci"),
    ("appelez-moi au 06 12 34 56 78", "appelez-moi au [numéro]"),
    ("tél. 06.12.34.56.78 ou 0612345678", "tél. [numéro] ou [numéro]"),
    ("dossier 123-456-789", "dossier [numéro]"),
    # Revue J20 : plusieurs espaces ou « - » entourés d'espaces ne laissent plus passer le numéro
    ("06  12  34  56  78", "[numéro]"),
    ("06 - 12 - 34 - 56 - 78", "[numéro]"),
    ("le 08/12/2026", "le 08/12/2026"),
    ("numéro fiscal 1234 5678 9012 3", "numéro fiscal [numéro]"),
    ("voir https://exemple.com/page?id=4 et www.arnaque.fr", "voir [lien] et [lien]"),
    ("la fiche https://www.service-public.gouv.fr/particuliers/vosdroits/F21089 est fausse",
     "la fiche https://www.service-public.gouv.fr/particuliers/vosdroits/F21089 est fausse"),
    ("https://service-public.gouv.fr.arnaque.com/x", "[lien]"),
    ("Le délai de 15 jours et 2 étapes ne sont pas clairs (08/12/2026).",
     "Le délai de 15 jours et 2 étapes ne sont pas clairs (08/12/2026)."),
    ("  trop   d'espaces \n ici  ", "trop d'espaces ici"),
    ("   ", None),
    (None, None),
])
def test_clean_comment(text, expected):
    assert clean_comment(text) == expected


# --- Table et lecture ---------------------------------------------------------------------------

def test_table_has_no_column_for_personal_data():
    sql = SCHEMA_PATH.read_text(encoding="utf-8").lower()
    columns = set(re.findall(r"^\s+([a-z_]+)\s", sql, re.MULTILINE))
    assert columns == {"id", *COLUMNS}
    for forbidden in ("question", "reponse", "ip", "session", "user_agent", "commune", "heure"):
        assert forbidden not in columns


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows


class FakeConnection:
    """Fausse connexion psycopg : garde les requêtes, renvoie des lignes fixes."""

    def __init__(self, rows=()):
        self.rows = list(rows)
        self.sql: list[tuple[str, tuple]] = []
        self.commits = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=()):
        self.sql.append((sql, params))
        return FakeCursor(self.rows)

    def commit(self):
        self.commits += 1


def make(**kwargs) -> Retour:
    base = dict(jour=date(2026, 12, 8), type="utile", utile=True, categorie=None, commentaire=None, fiche="F21089",
                kind="reponse", aidant=False, historique=False, prompt_version="C8", commit="abc1234")
    return Retour(**{**base, **kwargs})


def test_neon_store_creates_the_table_once_then_inserts():
    conn = FakeConnection()
    store = NeonRetourStore(connect=lambda: conn)
    store.save(make())
    store.save(make(utile=False))
    creates = [s for s, _ in conn.sql if "CREATE TABLE IF NOT EXISTS retours" in s]
    inserts = [(s, p) for s, p in conn.sql if s.startswith("INSERT INTO retours")]
    assert len(creates) == 1 and len(inserts) == 2 and conn.commits == 2
    assert inserts[0][1][COLUMNS.index("fiche")] == "F21089" and "%s" in inserts[0][0]


def test_fetch_filters_by_day():
    conn = FakeConnection([tuple(vars(make()).values())])
    retours = fetch(conn, date(2026, 12, 1))
    assert retours == [make()]
    assert conn.sql[-1][1] == (date(2026, 12, 1),) and "WHERE jour >= %s" in conn.sql[-1][0]


def test_summary_counts_votes_and_lists_reports():
    text = summarize([
        make(), make(), make(utile=False), make(fiche="F1050", utile=False),
        make(type="signalement", utile=None, categorie="pas_clair", commentaire="appelez-moi au [numéro]",
             fiche="F1050"),
    ])
    lines = text.splitlines()
    assert lines[0] == "Avis « Utile ? » : 4"
    assert re.search(r"^F21089\s+2\s+1$", text, re.MULTILINE) and re.search(r"^F1050\s+0\s+1$", text, re.MULTILINE)
    assert "Signalements : 1" in text
    assert re.search(r"08/12/2026\s+F1050\s+Pas clair\s+appelez-moi au \[numéro\]", text)


def test_cli_prints_the_summary_with_accents(capsys):
    conn = FakeConnection([tuple(vars(make(type="signalement", utile=None, categorie="pas_ma_demarche",
                                            commentaire="Ce n'est pas ça")).values())])
    assert main(["--depuis", "01/12/2026"], connect=lambda: conn) == 0
    out = capsys.readouterr().out
    assert CATEGORIES["pas_ma_demarche"] in out and "Ce n'est pas ça" in out


def test_cli_rejects_a_bad_date():
    with pytest.raises(SystemExit):
        main(["--depuis", "2026-12-01"], connect=lambda: FakeConnection())


def test_cli_database_error_is_simple(capsys):
    def broken():
        raise ConnectionError("postgresql://utilisateur:secret@hote/base")

    assert main([], connect=broken) == 1
    err = capsys.readouterr().err
    assert "Impossible de lire les retours" in err and "secret" not in err


# --- Démo ---------------------------------------------------------------------------------------

def test_demo_accepts_feedback_without_saving(capsys):
    from agent_admin.web.demo import create_demo_app

    demo = TestClient(create_demo_app(delay=0))
    assert demo.post("/api/retour", json=REPORT).status_code == 204
    assert demo.post("/api/retour", json=dict(REPORT, question="x")).status_code == 422
    assert "retour reçu (démo)" in capsys.readouterr().out


# --- J24 : durée de conservation de 12 mois -------------------------------------------------------

def test_retention_cutoff_is_twelve_months_before():
    from agent_admin.web.retours import RETENTION_MONTHS, retention_cutoff
    assert RETENTION_MONTHS == 12
    assert retention_cutoff(date(2026, 12, 14)) == date(2025, 12, 14)
    assert retention_cutoff(date(2027, 1, 31)) == date(2026, 1, 31)
    assert retention_cutoff(date(2028, 2, 29)) == date(2027, 2, 28)  # 29 février : dernier jour du mois
    assert retention_cutoff(date(2027, 3, 31), months=1) == date(2027, 2, 28)


class _PurgeConn:
    def __init__(self, exists=True, deleted=3):
        self.exists, self.deleted, self.sql = exists, deleted, []

    def execute(self, sql, params=None):
        self.sql.append((sql, params))
        conn = self

        class Cursor:
            rowcount = conn.deleted

            def fetchone(self):
                return (conn.exists,)
        return Cursor()


def test_purge_deletes_rows_older_than_the_cutoff():
    from agent_admin.web.retours import purge_old
    conn = _PurgeConn()
    assert purge_old(conn, date(2026, 12, 14)) == 3
    sql, params = conn.sql[-1]
    assert sql.startswith("DELETE FROM retours WHERE jour <") and params == (date(2025, 12, 14),)


def test_purge_does_nothing_without_table():
    from agent_admin.web.retours import purge_old
    conn = _PurgeConn(exists=False)
    assert purge_old(conn, date(2026, 12, 14)) == 0
    assert not any(sql.startswith("DELETE") for sql, _ in conn.sql)
