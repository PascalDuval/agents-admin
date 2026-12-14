"""Mode démonstration (J17) : la PWA servie avec des réponses d'exemple, sans Mistral ni base de données.

    uv run python -m agent_admin.web.demo            # http://127.0.0.1:8000

La réponse est choisie par mots-clés dans la question (voir ``EXAMPLES``) parmi les exemples JSON de
``tests/fixtures/web/`` ; même flux SSE que la vraie API (statuts, réponse, fin), avec un court délai.
Sert à développer et à vérifier l'affichage gratuitement ; jamais exposé en production.
"""

from __future__ import annotations

import asyncio
import json
import sys
import unicodedata
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from agent_admin.web import sse
from agent_admin.web.app import CONTENT_SECURITY_POLICY, STATIC_DIR, add_cache_headers, source_mentions
from agent_admin.web.retours import RetourRequest

FIXTURES_DIR = Path(__file__).parents[3] / "tests" / "fixtures" / "web"
DEMO_SESSION = "00000000-0000-4000-8000-000000000000"
# (mots-clés, exemple) : le premier qui correspond gagne ; « reponse » sinon.
EXAMPLES: list[tuple[tuple[str, ...], str]] = [
    (("frappe", "violence", "danger"), "urgence"),
    (("voiture",), "reponse_apres_choix"),
    (("carte grise",), "clarification"),
    (("nantua", "ou refaire", "ou aller"), "ou_aller"),
    (("budget",), "budget"),
    (("hors sujet", "recette", "meteo"), "orientation"),
]


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


def pick_example(question: str) -> str:
    """Nom de l'exemple à renvoyer pour une question (mots-clés sans accents)."""
    text = _plain(question)
    for keywords, name in EXAMPLES:
        if any(keyword in text for keyword in keywords):
            return name
    return "reponse"


def load_example(name: str, fixtures_dir: Path = FIXTURES_DIR) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((fixtures_dir / f"{name}.json").read_text(encoding="utf-8"))
    data["session"] = DEMO_SESSION
    return data


def create_demo_app(fixtures_dir: Path = FIXTURES_DIR, delay: float = 0.6) -> FastAPI:
    """Application de démonstration : mêmes chemins que la vraie API, réponses d'exemple."""
    app = FastAPI(title="Agent administratif (démo)", docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        add_cache_headers(request.url.path, response)
        return response

    @app.get("/api/health")
    async def health(complet: int = 0) -> dict[str, str]:
        result = {"statut": "ok", "version": "demo", "modele": "aucun (exemples)"}
        if complet:  # date des fiches lue dans le rapport d'ingestion local (pas de base en démo)
            iso = source_mentions()["date_source"]
            result["fiches_du"] = "/".join(reversed(iso.split("-"))) if iso else "inconnu"
        return result

    @app.delete("/api/session/{session_id}", status_code=204)
    async def delete_session(session_id: str) -> Response:
        return Response(status_code=204)

    @app.post("/api/retour", status_code=204, response_model=None)
    async def retour(body: RetourRequest) -> Response:
        """Avis accepté (même validation que la vraie API) mais jamais enregistré."""
        print(f"retour reçu (démo) : type={body.type}, non enregistré", flush=True)
        return Response(status_code=204)

    @app.post("/api/chat", response_model=None)
    async def chat(request: Request, flux: int = 1) -> Response:
        body = await request.json()
        payload = load_example(pick_example(str(body.get("question", ""))), fixtures_dir)
        if not flux:
            return JSONResponse(payload)

        async def events() -> AsyncIterator[str]:
            yield sse.event("statut", sse.SEARCH_STATUS)
            await asyncio.sleep(delay)
            yield sse.event("statut", sse.WRITING_STATUS)
            await asyncio.sleep(delay)
            yield sse.event("reponse", payload)
            yield sse.event("fin")

        return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
    return app


def main(argv: list[str] | None = None) -> int:
    from agent_admin.console import use_utf8_output

    use_utf8_output()
    import uvicorn

    args = sys.argv[1:] if argv is None else argv
    port = int(args[0]) if args else 8000
    print(f"Démo (réponses d'exemple, sans Mistral) : http://127.0.0.1:{port}")
    uvicorn.run(create_demo_app(), host="127.0.0.1", port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
