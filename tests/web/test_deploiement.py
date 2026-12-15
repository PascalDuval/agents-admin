"""Mise en ligne sur Koyeb (J25) : IP réelle derrière le proxy, état de la MAJ dans Neon, démarrage sans data/."""

from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from starlette.requests import Request

from agent_admin.maj import etat
from agent_admin.web import app as app_mod
from agent_admin.web.app import SourceMentions, file_name_for, update_status
from agent_admin.web.limits import RATE_MINUTE_MESSAGE, RateLimiter, client_ip
from agent_admin.web.retours import MemoryRetourStore

from .test_app import client


def ask(c, headers=None):
    return c.post("/api/chat?flux=0", json={"question": "Comment refaire ma carte ?"}, headers=headers or {})


def request(headers: list[tuple[str, str]] = (), host: str = "10.0.0.7") -> Request:
    raw = [(k.lower().encode(), v.encode()) for k, v in headers]
    return Request({"type": "http", "headers": raw, "client": (host, 1234)})


# --- client_ip ------------------------------------------------------------------------------------------------

def test_local_ignores_forwarded_headers():
    """En local, un X-Forwarded-For est forcément inventé par le client : ignoré."""
    assert client_ip(request([("X-Forwarded-For", "1.2.3.4")]), trust_proxy=False) == "10.0.0.7"
    assert client_ip(request(), trust_proxy=False) == "10.0.0.7"


def test_behind_koyeb_the_last_entry_added_by_the_proxy_is_used():
    assert client_ip(request([("X-Forwarded-For", "203.0.113.9")]), trust_proxy=True) == "203.0.113.9"
    # le client a inventé « 1.2.3.4, 5.6.7.8 » : Koyeb ajoute la vraie IP à la fin
    invented = request([("X-Forwarded-For", "1.2.3.4, 5.6.7.8, 203.0.113.9")])
    assert client_ip(invented, trust_proxy=True) == "203.0.113.9"


def test_several_forwarded_headers_are_read_in_order():
    two = request([("X-Forwarded-For", "1.2.3.4"), ("X-Forwarded-For", "203.0.113.9")])
    assert client_ip(two, trust_proxy=True) == "203.0.113.9"


def test_missing_or_empty_header_falls_back_to_the_connection():
    assert client_ip(request(), trust_proxy=True) == "10.0.0.7"
    assert client_ip(request([("X-Forwarded-For", " , ")]), trust_proxy=True) == "10.0.0.7"
    assert client_ip(Request({"type": "http", "headers": [], "client": None}), trust_proxy=False) == "inconnu"


def test_two_visitors_behind_the_proxy_have_separate_limits():
    c = client(limiter=RateLimiter(per_minute=2, per_day=100), trust_proxy=True)
    pc = {"X-Forwarded-For": "198.51.100.1"}
    assert ask(c, headers=pc).status_code == 200 and ask(c, headers=pc).status_code == 200
    assert ask(c, headers=pc).json()["erreur"] == RATE_MINUTE_MESSAGE
    assert ask(c, headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 200  # le téléphone en 4G


def test_an_invented_header_does_not_escape_the_limit():
    """Essai du § 7.5 : « X-Forwarded-For: 1.2.3.4 » envoyé par le PC ; le proxy ajoute la vraie IP du PC."""
    c = client(limiter=RateLimiter(per_minute=2, per_day=100), trust_proxy=True)
    for invented in ("1.2.3.4", "9.9.9.9"):
        ask(c, headers={"X-Forwarded-For": f"{invented}, 198.51.100.1"})
    assert ask(c, headers={"X-Forwarded-For": "5.5.5.5, 198.51.100.1"}).status_code == 429


def test_local_server_ignores_the_header_for_limits():
    c = client(limiter=RateLimiter(per_minute=1, per_day=100), trust_proxy=False)
    assert ask(c, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert ask(c, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429


def test_feedback_limit_uses_the_same_ip_rule():
    c = client(retours=MemoryRetourStore(), retour_limiter=RateLimiter(per_minute=10, per_day=1), trust_proxy=True)
    body = {"type": "utile", "utile": True, "fiche": "F1", "kind": "reponse"}
    assert c.post("/api/retour", json=body, headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 204
    assert c.post("/api/retour", json=body, headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 429
    assert c.post("/api/retour", json=body, headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 204


def test_trust_proxy_defaults_to_the_setting(monkeypatch):
    monkeypatch.setattr(app_mod.config, "TRUST_PROXY_HEADERS", True)
    c = client(limiter=RateLimiter(per_minute=1, per_day=100))
    assert ask(c, headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 200
    assert ask(c, headers={"X-Forwarded-For": "203.0.113.9"}).status_code == 200


# --- État de la mise à jour dans Neon (table maj_etat) -------------------------------------------------------

class FakeConn:
    """Connexion simulée : garde la ligne de maj_etat."""

    def __init__(self, table: bool = True) -> None:
        self.table, self.row, self.sql = table, None, []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if sql.startswith("INSERT"):
            self.row = params
            self.result = None
        elif "to_regclass" in sql:
            self.result = (self.table,)
        else:
            self.result = self.row
        return self

    def fetchone(self):
        return self.result

    def commit(self):
        pass


def test_state_is_saved_then_read_back():
    conn = FakeConn()
    etat.save_state(conn, datetime(2026, 12, 15, 7, 2, 3), "ok", "2026-12-15")
    assert "CREATE TABLE IF NOT EXISTS maj_etat" in conn.sql[0] and "ON CONFLICT" in conn.sql[1]
    assert etat.read_state(conn) == {"date": "2026-12-15T07:02:03", "statut": "ok", "date_archive": "2026-12-15"}


def test_missing_table_or_row_reads_as_nothing():
    assert etat.read_state(FakeConn(table=False)) is None
    assert etat.read_state(FakeConn()) is None


def test_health_reads_the_update_state_from_neon(tmp_path):
    today = date.today()
    recent = {"date": datetime.combine(today, datetime.min.time()).isoformat(), "statut": "ok"}
    assert update_status(lambda: recent, tmp_path / "absent.json") == "ok"
    assert update_status(lambda: {**recent, "statut": "alerte"}, tmp_path / "absent.json") == "alerte"
    old = {"date": (datetime.now() - timedelta(days=5)).isoformat(), "statut": "ok"}
    assert update_status(lambda: old, tmp_path / "absent.json") == "alerte"


def test_health_falls_back_to_the_local_file_then_unknown(tmp_path):
    local = tmp_path / "etat.json"
    local.write_text('{"dernier_passage": {"date": "%s", "statut": "ok"}}' % datetime.now().isoformat(),
                     encoding="utf-8")

    def broken():
        raise OSError("base injoignable")
    assert update_status(broken, local) == "ok"
    assert update_status(lambda: None, local) == "ok"
    assert update_status(broken, tmp_path / "absent.json") == "inconnu"


# --- Démarrage sans data/ (conteneur neuf) --------------------------------------------------------------------

def test_file_name_is_derived_from_the_date_of_the_fiches():
    assert file_name_for("14/12/2026") == ("fiches_particuliers_20261214.zip", "2026-12-14")
    assert file_name_for("inconnu") is None and file_name_for("") is None


def test_source_mentions_come_from_the_database_and_are_kept_one_hour():
    now, calls = [0.0], []
    mentions = SourceMentions(lambda: calls.append(1) or "14/12/2026", clock=lambda: now[0])
    value = mentions.get()
    assert value["fichier_source"] == "fiches_particuliers_20261214.zip" and value["date_source"] == "2026-12-14"
    now[0] = 1800
    mentions.get()
    assert len(calls) == 1
    now[0] = 3601
    mentions.get()
    assert len(calls) == 2


def test_source_mentions_retry_soon_when_the_database_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(app_mod, "SOURCE_REPORT", tmp_path / "absent.json")
    now, answers = [0.0], [None, "14/12/2026"]
    mentions = SourceMentions(lambda: answers.pop(0), clock=lambda: now[0])
    assert mentions.get()["fichier_source"] == ""  # ni base ni fichier : vide, mais la licence reste
    assert mentions.get()["donnees"] == "Service-Public.gouv.fr / DILA"
    now[0] = 61
    assert mentions.get()["fichier_source"] == "fiches_particuliers_20261214.zip"


def test_app_starts_and_answers_in_an_empty_folder(tmp_path, monkeypatch):
    """En ligne, ni data/processed ni data/maj : l'appli démarre, répond et cite le fichier source."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app_mod, "SOURCE_REPORT", tmp_path / "data/processed/rapport_ingestion.json")
    c = client(health_fiches=lambda: "14/12/2026")
    data = ask(c).json()
    assert data["mentions"]["fichier_source"] == "fiches_particuliers_20261214.zip"
    assert c.get("/api/health?complet=1").json()["fiches_du"] == "14/12/2026"
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("variable", ["MISTRAL_API_KEY", "DATABASE_URL"])
def test_health_never_shows_secrets(variable, monkeypatch):
    monkeypatch.setenv(variable, "secret-a-ne-pas-montrer")
    text = client().get("/api/health?complet=1").text
    assert "secret-a-ne-pas-montrer" not in text


# --- Image Docker (Koyeb) -------------------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]


def test_dockerfile_runs_one_worker_without_proxy_headers_nor_access_log():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim" in dockerfile and "uv sync --frozen --no-dev" in dockerfile
    assert "--workers 1" in dockerfile and "--no-proxy-headers" in dockerfile and "--no-access-log" in dockerfile
    assert "${PORT:-8000}" in dockerfile and "0.0.0.0" in dockerfile
    assert "USER app" in dockerfile and "ENV=production" in dockerfile
    assert "MISTRAL_API_KEY=" not in dockerfile and "DATABASE_URL=" not in dockerfile


def test_dockerignore_keeps_secrets_and_data_out_of_the_image():
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").split()
    for entry in (".env", "data/", "scratch/", ".venv/", ".git/", "evals/", "docs/", "tests/"):
        assert entry in ignored, entry


def test_short_commit_uses_the_koyeb_variable(monkeypatch):
    monkeypatch.setenv("KOYEB_GIT_SHA", "ac18568cd565650e96216c8d092a6c60f9ed09b")
    assert app_mod.short_commit() == "ac18568"
