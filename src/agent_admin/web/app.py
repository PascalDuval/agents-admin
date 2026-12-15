"""API web de l'agent (module E, J16) : FastAPI, réponses en flux SSE, sessions en mémoire.

Lancement local : ``uv run uvicorn agent_admin.web.app:app --reload``

- ``GET /api/health`` (``?complet=1`` : vérifie aussi la base) ;
- ``POST /api/chat`` (flux SSE par défaut, ``?flux=0`` : JSON direct) ;
- ``DELETE /api/session/{id}``.

Rien n'est écrit sur disque ; les journaux ne contiennent ni question, ni réponse, ni commune, ni adresse IP.
La clé Mistral et ``DATABASE_URL`` ne quittent jamais le serveur.
"""

from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import os
import subprocess
import time
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from agent_admin import config, db
from agent_admin.agent.answer import answer_question
from agent_admin.agent.models import UNKNOWN_CHOICE, Answer, Tour
from agent_admin.agent.prompts import PROMPT_VERSION
from agent_admin.agent.render import LICENCE, MENTION_IA, render_speech
from agent_admin.tools.annuaire import LICENCE_ANNUAIRE
from agent_admin.web import sse
from agent_admin.maj.etat import read_state
from agent_admin.maj.report import maj_status, passage_status
from agent_admin.web.limits import BUDGET_MESSAGE, BudgetGuard, RateLimiter, client_ip
from agent_admin.web.retours import (COMMENT_ERROR, RETOUR_ERROR, RETOUR_LIMIT, NeonRetourStore, RetourRequest,
                                     RetourStore, build_retour)
from agent_admin.web.sessions import SessionStore

logger = logging.getLogger("agent_admin.web")

STATIC_DIR = Path(__file__).parent / "static"
SOURCE_REPORT = Path("data/processed/rapport_ingestion.json")
MAJ_ETAT = Path("data/maj/etat.json")  # écrit par la mise à jour quotidienne (J21)
DILA_DOWNLOAD_URL = "https://www.data.gouv.fr/api/1/datasets/r/0ed10f28-d197-4324-97b3-037f625095ac"
MAX_QUESTION_CHARS = 1000
MAX_CHOICES = 4
TOURS_MESSAGE = "Pour une nouvelle question, appuyez sur Nouvelle question."
QUESTION_ERROR = "La question doit contenir entre 1 et 1 000 caractères."
BODY_ERROR = "Le message est trop long (10 Ko au plus)."
# PWA (J17) : aucun script ni style en ligne, aucun domaine tiers ; liens externes seulement en navigation.
CONTENT_SECURITY_POLICY = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                           "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
# PWA (J19) : le service worker est toujours revalidé, pour que les mises à jour de l'appli arrivent.
NO_CACHE_PATHS = frozenset({"/sw.js"})


# J24 : emplacements à remplir dans les pages légales (hébergeur, contact…), interdits en production.
PLACEHOLDER = "[À COMPLÉTER"
PRODUCTION = "production"


def placeholders_left(static_dir: Path = STATIC_DIR) -> list[str]:
    """Pages HTML de l'appli qui contiennent encore un emplacement « [À COMPLÉTER : …] »."""
    if not static_dir.is_dir():
        return []
    return sorted(page.name for page in static_dir.glob("*.html")
                  if PLACEHOLDER in page.read_text(encoding="utf-8"))


def check_production_pages(environment: str | None, static_dir: Path = STATIC_DIR) -> None:
    """Refuse de démarrer en production (variable ``ENV=production``) si une page légale n'est pas remplie."""
    if (environment or "").strip().lower() != PRODUCTION:
        return
    pages = placeholders_left(static_dir)
    if pages:
        raise RuntimeError("Pages légales incomplètes (« [À COMPLÉTER » restant) : " + ", ".join(pages)
                           + ". Remplissez-les avant la mise en ligne.")


def add_cache_headers(path: str, response: Response) -> None:
    """`Cache-Control: no-cache` sur le service worker (vraie appli et démo)."""
    if path in NO_CACHE_PATHS:
        response.headers["Cache-Control"] = "no-cache"


# Sous Windows, le registre peut donner un mauvais type MIME (ex. text/plain pour .js) : on le fixe.
for _type, _extension in (("text/javascript", ".js"), ("text/css", ".css"),
                          ("application/manifest+json", ".webmanifest"), ("image/png", ".png")):
    mimetypes.add_type(_type, _extension)
# Coût estimé de la recherche (reformulation, reclassement, embedding), mêmes hypothèses que evals/report.py.
SEARCH_COST = ((600 + 2200) * config.PRICE_SMALL_IN + (80 + 50) * config.PRICE_SMALL_OUT
               + 40 * config.PRICE_EMBED) / 1_000_000

AnswerFn = Callable[..., Answer]


class ChatRequest(BaseModel):
    """Corps de ``POST /api/chat``."""

    question: str = Field(max_length=MAX_QUESTION_CHARS)
    session: str | None = Field(default=None, max_length=64)
    aidant: bool = False
    commune: str | None = Field(default=None, max_length=100)
    choix: list[str] | str | None = None

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(QUESTION_ERROR)
        return value

    @field_validator("choix")
    @classmethod
    def as_list(cls, value: list[str] | str | None) -> list[str] | None:
        if value is None:
            return None
        items = [value] if isinstance(value, str) else value
        return [item.strip()[:200] for item in items[:MAX_CHOICES]]


def short_commit() -> str:
    """Commit court du dépôt (« inconnu » hors dépôt git) ; lu une seule fois au démarrage.

    Sur Koyeb (J25), pas de git dans l'image : ``KOYEB_GIT_SHA`` (« The SHA of deployed Git commit », fourni pour
    un déploiement depuis GitHub).
    """
    if os.environ.get("KOYEB_GIT_SHA", "").strip():
        return os.environ["KOYEB_GIT_SHA"].strip()[:7]
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5,
                             cwd=Path(__file__).parent)
        return out.stdout.strip() or "inconnu"
    except (OSError, subprocess.SubprocessError):
        return "inconnu"


def source_mentions() -> dict[str, str]:
    """Mention obligatoire des données : DILA, URL de téléchargement, nom et date du fichier source."""
    mentions = {"donnees": LICENCE.removeprefix("Source : "), "url_telechargement": DILA_DOWNLOAD_URL,
                "fichier_source": "", "date_source": "", "ia": MENTION_IA}
    try:
        source = json.loads(SOURCE_REPORT.read_text(encoding="utf-8")).get("source", {})
        mentions["fichier_source"] = source.get("fichier", "")
        mentions["date_source"] = source.get("date_archive", "")
    except (OSError, ValueError):
        pass
    return mentions


def file_name_for(day: str) -> tuple[str, str] | None:
    """« JJ/MM/AAAA » -> (``fiches_particuliers_AAAAMMJJ.zip``, ``AAAA-MM-JJ``), comme les pages légales (J24)."""
    parts = day.split("/") if day else []
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    dd, mm, yyyy = parts
    return f"fiches_particuliers_{yyyy}{mm}{dd}.zip", f"{yyyy}-{mm}-{dd}"


class SourceMentions:
    """Mention des données pour chaque réponse ; nom et date du fichier lus dans Neon (J25), gardés 1 h.

    En ligne, ``data/processed/`` n'existe pas : la date de l'archive vient de la base (mise à jour chaque matin
    par ``maj`` sur le PC). Repli sur le rapport d'ingestion local si la base ne répond pas.
    """

    TTL_SECONDS = 3600

    def __init__(self, fiches_date: Callable[[], str | None], clock: Callable[[], float] = time.monotonic) -> None:
        self._fiches_date = fiches_date
        self._clock = clock
        self._value: dict[str, str] | None = None
        self._at = 0.0

    def get(self) -> dict[str, str]:
        if self._value is not None and self._clock() - self._at < self.TTL_SECONDS:
            return self._value
        value = source_mentions()
        try:
            found = file_name_for(self._fiches_date() or "")
        except Exception:  # noqa: BLE001 - base injoignable : on garde le rapport local (ou rien)
            found = None
        if found:
            value["fichier_source"], value["date_source"] = found
        # sans date de la base : nouvel essai dans une minute, pas dans une heure
        self._value, self._at = value, self._clock() - (0 if found else self.TTL_SECONDS - 60)
        return value


def check_database() -> bool:
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return True


def archive_date_in_db() -> str | None:
    """Date de l'archive DILA chargée en base (JJ/MM/AAAA), ou None."""
    with db.connect(with_vector=False) as conn:
        day = conn.execute("SELECT max(date_archive) FROM fiches").fetchone()[0]
    return day.strftime("%d/%m/%Y") if day else None


def update_status(read_neon: Callable[[], dict[str, Any] | None] | None = None,
                  etat_path: Path = MAJ_ETAT) -> str:
    """État de la mise à jour quotidienne des fiches (J21) : ok, alerte ou inconnu.

    J25 : lu dans Neon (table ``maj_etat``, écrite par ``maj`` sur le PC) ; repli sur ``data/maj/etat.json`` si
    la table est absente ou la base injoignable (en ligne, le fichier n'existe pas : « inconnu »).
    """
    try:
        passage = (read_neon or read_maj_state_in_db)()
    except Exception:  # noqa: BLE001 - aucun détail technique dans /api/health
        passage = None
    if passage:
        return passage_status(passage, date.today())
    return maj_status(etat_path, date.today())


def read_maj_state_in_db() -> dict[str, Any] | None:
    with db.connect(with_vector=False) as conn:
        return read_state(conn)


def notice_answer(text: str) -> Answer:
    """Réponse fixe du code (limite de tours, budget), sans appel à Mistral."""
    return Answer(kind="orientation", short_answer="", main_source="", orientation=text)


def estimated_cost(answer: Answer) -> float:
    if not answer.debug:
        return 0.0
    return float(answer.debug.get("cout_modele_dollars", 0.0)) + (SEARCH_COST if "recherche" in answer.debug else 0)


def create_app(answer_fn: AnswerFn = answer_question, store: SessionStore | None = None,
               limiter: RateLimiter | None = None, budget: BudgetGuard | None = None,
               health_db: Callable[[], bool] = check_database, max_tours: int = config.SESSION_MAX_TOURS,
               cors_origins: list[str] | None = None, max_body: int = config.WEB_MAX_BODY_BYTES,
               retours: RetourStore | None = None, retour_limiter: RateLimiter | None = None,
               today: Callable[[], date] = date.today,
               health_fiches: Callable[[], str | None] = archive_date_in_db,
               health_maj: Callable[[], str] = update_status,
               environment: str | None = None, trust_proxy: bool | None = None) -> FastAPI:
    """Application FastAPI ; chaque dépendance est injectable (tests sans réseau).

    ``environment`` : valeur de la variable ``ENV`` par défaut ; ``production`` exige des pages légales remplies.
    ``trust_proxy`` : ``TRUST_PROXY_HEADERS`` par défaut ; vrai sur Koyeb (IP lue par ``client_ip``).
    """
    check_production_pages(os.environ.get("ENV") if environment is None else environment)
    trust_proxy = config.TRUST_PROXY_HEADERS if trust_proxy is None else trust_proxy
    app = FastAPI(title="Agent administratif", docs_url=None, redoc_url=None, openapi_url=None)
    # Le journal d'accès d'uvicorn écrit l'adresse IP du client : désactivé (spec J16, § 4).
    logging.getLogger("uvicorn.access").disabled = True
    if not logger.handlers:  # une ligne par requête sur la console, sans données personnelles
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    store = SessionStore() if store is None else store  # (un store vide est « faux » : pas de « or »)
    limiter = RateLimiter() if limiter is None else limiter
    budget = BudgetGuard() if budget is None else budget
    retours = NeonRetourStore() if retours is None else retours
    # Retours : compteur séparé des questions, 20 par jour et par IP (l'IP reste en mémoire seulement).
    retour_limiter = RateLimiter(per_minute=10, per_day=20) if retour_limiter is None else retour_limiter
    version = short_commit()
    mentions = SourceMentions(health_fiches)
    origins = config.WEB_CORS_ORIGINS if cors_origins is None else cors_origins
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "DELETE"],
                           allow_headers=["Content-Type"])

    @app.middleware("http")
    async def protect(request: Request, call_next: Callable[[Request], Any]) -> Response:
        """Taille du corps limitée, puis en-têtes de sécurité sur toutes les réponses."""
        if request.method in ("POST", "PUT", "PATCH"):
            declared = request.headers.get("content-length")
            if (declared and declared.isdigit() and int(declared) > max_body) or len(await request.body()) > max_body:
                response: Response = JSONResponse({"erreur": BODY_ERROR}, status_code=413)
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        add_cache_headers(request.url.path, response)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        fields = {str(part) for e in error.errors() for part in e.get("loc", ())}
        retour = request.url.path == "/api/retour"
        if "question" in fields and not retour:
            message = QUESTION_ERROR
        elif "commentaire" in fields and retour:
            message = COMMENT_ERROR
        else:
            message = "Requête invalide : vérifiez les champs envoyés."
        return JSONResponse({"erreur": message}, status_code=422)

    @app.get("/api/health")
    async def health(complet: int = 0) -> dict[str, str]:
        result = {"statut": "ok", "version": version, "modele": config.MODEL_ANSWER}
        if complet:
            try:
                ok = await run_in_threadpool(health_db)
            except Exception:  # noqa: BLE001 - l'erreur exacte (et l'URL) ne sort pas du serveur
                ok = False
            result["base"] = "ok" if ok else "erreur"
            try:
                result["fiches_du"] = (await run_in_threadpool(health_fiches)) or "inconnu"
            except Exception:  # noqa: BLE001 - même règle : aucun détail technique
                result["fiches_du"] = "inconnu"
            result["maj"] = await run_in_threadpool(health_maj)  # J25 : lu dans Neon
        return result

    @app.delete("/api/session/{session_id}", status_code=204)
    async def delete_session(session_id: str) -> Response:
        store.delete(session_id)
        return Response(status_code=204)

    def run_chat(body: ChatRequest, progress: Callable[[str], None]) -> tuple[dict[str, Any], Answer]:
        """Tour de conversation (dans un thread) : session, limites, agent, historique, objet de réponse."""
        session_id, history = store.open(body.session)
        pending = history[-1] if history and history[-1].kind == "clarification" else None
        if body.choix is not None and pending is not None:  # réponse à une clarification
            question = pending.question
            wanted = len(pending.answer.questions) or 1
            pending.choices = (list(body.choix) + [UNKNOWN_CHOICE] * wanted)[:wanted]
            historique = history
        else:  # nouvelle question : les clarifications en suspens sont abandonnées
            question = body.question
            historique = [t for t in history if t.kind != "clarification"]
        if len(history) >= max_tours:
            answer = notice_answer(TOURS_MESSAGE)
        elif budget.exceeded():
            answer = notice_answer(BUDGET_MESSAGE)
        else:
            answer = answer_fn(question, historique=historique, aidant=body.aidant, commune=body.commune,
                               on_progress=progress)
            budget.add(estimated_cost(answer))
            historique = [*historique, Tour(question=question, answer=answer,
                                            search=answer.debug.get("recherche"))]
            store.save(session_id, historique)
        payload = answer.to_dict()
        payload["session"] = session_id
        payload["texte_a_lire"] = render_speech(answer)
        payload["mentions"] = {**mentions.get(), **({"annuaire": LICENCE_ANNUAIRE}
                                             if answer.ou_aller and answer.ou_aller.guichets else {})}
        return payload, answer

    def log(request_id: str, start: float, answer: Answer | None, status: int) -> None:
        """Une ligne par requête : jamais la question, la réponse, la commune ni l'adresse IP."""
        kind = answer.kind if answer else ("limite" if status == 429 else "erreur")
        cited = sorted(answer.cited_ids() - {""}) if answer and answer.kind == "reponse" else []
        cost = estimated_cost(answer) if answer else 0.0
        logger.info("requete=%s duree=%.2fs type=%s fiches=%s cout=%.5f$ http=%d", request_id,
                    time.perf_counter() - start, kind, ",".join(cited) or "-", cost, status)

    @app.post("/api/chat", response_model=None)
    async def chat(body: ChatRequest, request: Request, flux: int = 1) -> Response:
        request_id, start = uuid.uuid4().hex[:8], time.perf_counter()
        refused = limiter.check(client_ip(request, trust_proxy))
        if refused:
            log(request_id, start, None, 429)
            return JSONResponse({"erreur": refused}, status_code=429)

        if not flux:
            try:
                payload, answer = await run_in_threadpool(run_chat, body, lambda step: None)
            except Exception as error:  # noqa: BLE001 - message pour l'usager, détail technique non exposé
                # Type d'erreur seulement : le message pourrait contenir le texte de la question.
                logger.error("requete=%s erreur de l'agent : %s", request_id, type(error).__name__)
                log(request_id, start, None, 503)
                return JSONResponse({"erreur": sse.ERROR_MESSAGE}, status_code=503)
            log(request_id, start, answer, 200)
            return JSONResponse(payload)

        async def events() -> AsyncIterator[str]:
            yield sse.event("statut", sse.SEARCH_STATUS)
            loop = asyncio.get_running_loop()
            steps: asyncio.Queue[str] = asyncio.Queue()
            task = asyncio.ensure_future(run_in_threadpool(
                run_chat, body, lambda step: loop.call_soon_threadsafe(steps.put_nowait, step)))
            writing_sent = False
            while not task.done():
                waiter = asyncio.ensure_future(steps.get())
                done, _ = await asyncio.wait({task, waiter}, return_when=asyncio.FIRST_COMPLETED)
                if waiter in done and waiter.result() == "redaction" and not writing_sent:
                    writing_sent = True
                    yield sse.event("statut", sse.WRITING_STATUS)
                elif waiter not in done:
                    waiter.cancel()
            try:
                payload, answer = task.result()
            except Exception as error:  # noqa: BLE001
                logger.error("requete=%s erreur de l'agent : %s", request_id, type(error).__name__)
                log(request_id, start, None, 200)
                yield sse.event("erreur", {"message": sse.ERROR_MESSAGE})
            else:
                if not writing_sent:
                    yield sse.event("statut", sse.WRITING_STATUS)
                log(request_id, start, answer, 200)
                yield sse.event("reponse", payload)
            yield sse.event("fin")

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/retour", status_code=204, response_model=None)
    async def retour(body: RetourRequest, request: Request) -> Response:
        """Avis « Utile ? » ou signalement : jamais la question, la réponse, l'IP ni la session."""
        request_id = uuid.uuid4().hex[:8]
        if retour_limiter.check(client_ip(request, trust_proxy)):
            logger.info("retour=%s type=%s http=429", request_id, body.type)
            return JSONResponse({"erreur": RETOUR_LIMIT}, status_code=429)
        record = build_retour(body, today=today(), prompt_version=PROMPT_VERSION, commit=version)
        try:
            await run_in_threadpool(retours.save, record)
        except Exception as error:  # noqa: BLE001 - type seulement : le message pourrait citer le commentaire
            logger.error("retour=%s erreur d'enregistrement : %s", request_id, type(error).__name__)
            return JSONResponse({"erreur": RETOUR_ERROR}, status_code=503)
        logger.info("retour=%s type=%s fiche=%s http=204", request_id, body.type, body.fiche or "-")
        return Response(status_code=204)

    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


app = create_app()
