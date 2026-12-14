"""Exécution de la recherche sur le jeu de questions et calcul des métriques."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from agent_admin.evals.dataset import DEFAULT_LOT, Question
from agent_admin.index.models import SearchResult
from agent_admin.index.reformulate import Reformulation

SearchFn = Callable[..., tuple[Reformulation, list[SearchResult]]]
RETRY_DELAYS = (1, 2)  # secondes d'attente entre les essais (3 essais au total)
RAPPEL_K = 20  # rang maximal regardé pour le rappel (le reclassement ne porte que sur ces fiches)


@dataclass
class QuestionResult:
    """Résultat de la recherche pour une question."""

    id: str
    question: str
    type: str
    theme: str
    comportement_attendu: str
    fiches_attendues: list[str]
    fiches_acceptables: list[str]
    rang_attendue: int | None = None  # rang (1 à k) de la 1re fiche attendue, None si absente
    rang_acceptable: int | None = None  # rang de la 1re fiche attendue ou acceptable
    rang_rappel: int | None = None  # rang de la 1re fiche attendue parmi les RAPPEL_K premières
    obtenues: list[dict[str, str]] = field(default_factory=list)  # [{"id", "titre"}]
    question_corrigee: str = ""
    requete_recherche: str = ""
    duree: float = 0.0
    erreur: str | None = None
    lot: str = DEFAULT_LOT  # J22 : score par lot (J7-J8 = Q001-Q050)

    @property
    def scored(self) -> bool:
        """Vrai si la question compte dans le score (à répondre, sans erreur)."""
        return self.comportement_attendu == "repondre" and self.erreur is None


def first_rank(obtained: Sequence[str], wanted: Sequence[str]) -> int | None:
    """Rang (à partir de 1) de la première fiche obtenue qui fait partie des fiches voulues."""
    wanted_set = set(wanted)
    for rank, fiche_id in enumerate(obtained, start=1):
        if fiche_id in wanted_set:
            return rank
    return None


def search_with_retry(search_fn: SearchFn, question: str, k: int,
                      sleep_fn: Callable[[float], None]) -> tuple[Reformulation, list[SearchResult]]:
    """Appelle la recherche ; en cas d'erreur, réessaie après 1 s puis 2 s (3 essais en tout)."""
    k = max(k, RAPPEL_K)
    for delay in RETRY_DELAYS:
        try:
            return search_fn(question, k=k)
        except Exception:
            sleep_fn(delay)
    return search_fn(question, k=k)


def evaluate_question(question: Question, search_fn: SearchFn, k: int,
                      sleep_fn: Callable[[float], None]) -> QuestionResult:
    """Lance la recherche pour une question et note les rangs obtenus."""
    result = QuestionResult(
        id=question.id, question=question.question, type=question.type, theme=question.theme,
        comportement_attendu=question.comportement_attendu,
        fiches_attendues=list(question.fiches_attendues), fiches_acceptables=list(question.fiches_acceptables),
        lot=question.lot,
    )
    start = time.perf_counter()
    try:
        reformulation, found = search_with_retry(search_fn, question.question, k, sleep_fn)
    except Exception as exc:  # noqa: BLE001 - on note l'erreur et on continue
        result.erreur = f"{type(exc).__name__}: {exc}"
        result.duree = time.perf_counter() - start
        return result
    result.duree = time.perf_counter() - start
    all_ids = [r.fiche_id for r in found]
    found = found[:k]
    ids = [r.fiche_id for r in found]
    result.obtenues = [{"id": r.fiche_id, "titre": r.titre} for r in found]
    result.question_corrigee = reformulation.question_corrigee
    result.requete_recherche = reformulation.requete_recherche
    result.rang_attendue = first_rank(ids, question.fiches_attendues)
    result.rang_acceptable = first_rank(ids, question.fiches_attendues + question.fiches_acceptables)
    result.rang_rappel = first_rank(all_ids[:RAPPEL_K], question.fiches_attendues)
    return result


def run_retrieval(questions: Sequence[Question], search_fn: SearchFn, k: int = 5,
                  sleep_fn: Callable[[float], None] = time.sleep,
                  on_result: Callable[[QuestionResult], None] | None = None) -> list[QuestionResult]:
    """Évalue toutes les questions (y compris hors périmètre, qui ne comptent pas dans le score)."""
    results = []
    for question in questions:
        result = evaluate_question(question, search_fn, k, sleep_fn)
        if on_result:
            on_result(result)
        results.append(result)
    return results


def group_metrics(results: Sequence[QuestionResult]) -> dict[str, Any]:
    """Métriques d'un groupe de résultats (questions « répondre » ; erreurs comptées à part)."""
    answerable = [r for r in results if r.comportement_attendu == "repondre"]
    scored = [r for r in answerable if r.erreur is None]
    n = len(scored)

    def percent(count: int) -> float:
        return round(100 * count / n, 1) if n else 0.0

    return {
        "n": n,
        "top5_attendue": percent(sum(r.rang_attendue is not None for r in scored)),
        "top5_acceptable": percent(sum(r.rang_acceptable is not None for r in scored)),
        "top1": percent(sum(r.rang_attendue == 1 for r in scored)),
        "rappel20": percent(sum(r.rang_rappel is not None for r in scored)),
        "mrr": sum(1 / r.rang_attendue for r in scored if r.rang_attendue) / n if n else 0.0,
        "erreurs": sum(r.erreur is not None for r in answerable),
        "duree_moyenne": round(sum(r.duree for r in scored) / n, 2) if n else 0.0,
    }


def compute_metrics(results: Sequence[QuestionResult]) -> dict[str, Any]:
    """Métriques globales, par lot, par type et par thème (hors périmètre exclu du score)."""
    answerable = [r for r in results if r.comportement_attendu == "repondre"]

    def by(key: str) -> dict[str, Any]:
        values = sorted({getattr(r, key) for r in answerable})
        return {v: group_metrics([r for r in answerable if getattr(r, key) == v]) for v in values}

    return {"global": group_metrics(answerable), "par_lot": by("lot"), "par_type": by("type"),
            "par_theme": by("theme")}
