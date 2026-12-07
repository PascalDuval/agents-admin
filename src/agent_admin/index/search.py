"""Recherche hybride : reformulation, recherche vectorielle + plein texte, fusion RRF, regroupement par fiche."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, fields
from typing import Any

import psycopg
from pgvector import Vector

from agent_admin import db, llm
from agent_admin.index.models import Chunk, SearchResult
from agent_admin.index.reformulate import Reformulation, reformulate
from agent_admin.index import rerank as rerank_mod

RRF_K = 60
CANDIDATES = 30  # morceaux retenus par chaque recherche
DEFAULT_K = 5  # fiches renvoyées
RERANK_POOL = 20  # fiches soumises au reclassement
MAX_EXTRACTS = 3  # extraits par fiche


@dataclass(frozen=True)
class SearchOptions:
    """Options de recherche activables ; les valeurs par défaut sont celles du déploiement."""

    rerank: bool = True
    titre_ideal: bool = False  # 2e recherche vectorielle sur le titre idéal (J12)
    question_brute: bool = False  # + recherches vectorielle et plein texte sur la question brute (J15)

    @classmethod
    def from_names(cls, names: str) -> SearchOptions:
        """Options actives d'une liste « rerank » ou « aucune » ; toute autre option lève ValueError."""
        wanted = {n.strip() for n in names.split(",") if n.strip()} - {"aucune"}
        known = {f.name for f in fields(cls)}
        unknown = wanted - known
        if unknown:
            raise ValueError(f"option inconnue : {', '.join(sorted(unknown))} "
                             f"(options connues : {', '.join(sorted(known))}, ou « aucune »)")
        return cls(**{name: name in wanted for name in known})


# --- Fonctions pures -------------------------------------------------------------------

def rrf(rankings: Sequence[Sequence[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Fusion par rang réciproque : score = somme sur les listes de 1 / (k + rang), rang à partir de 1.

    Renvoie (identifiant, score) du meilleur au moins bon ; à égalité, ordre de première apparition.
    """
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    order = {item: i for i, item in enumerate(dict.fromkeys(i for r in rankings for i in r))}
    return sorted(scores.items(), key=lambda kv: (-kv[1], order[kv[0]]))


def group_by_fiche(ranked: Sequence[tuple[str, float]], fiche_of: dict[str, str], k: int = DEFAULT_K,
                   max_extracts: int = MAX_EXTRACTS) -> list[tuple[str, float, list[str]]]:
    """Regroupe les morceaux classés par fiche.

    Score d'une fiche = meilleur score de ses morceaux. Renvoie au plus ``k`` fiches,
    triées par score, chacune avec au plus ``max_extracts`` identifiants de morceaux
    (du plus pertinent au moins pertinent) : (fiche_id, score, [chunk_id…]).
    """
    groups: dict[str, tuple[float, list[str]]] = {}
    for chunk_id, score in sorted(ranked, key=lambda kv: -kv[1]):
        fiche_id = fiche_of[chunk_id]
        best, extracts = groups.setdefault(fiche_id, (score, []))
        if len(extracts) < max_extracts:
            extracts.append(chunk_id)
    ordered = sorted(groups.items(), key=lambda kv: -kv[1][0])[:k]
    return [(fiche_id, best, extracts) for fiche_id, (best, extracts) in ordered]


def or_query(keywords: str) -> str:
    """Requête websearch en « OU » : un morceau n'a pas besoin de contenir tous les mots-clés."""
    words = [w for w in keywords.replace('"', " ").split() if w.lower() != "or" and w != "-"]
    return " or ".join(words)


# --- Accès à la base -------------------------------------------------------------------

def vector_search(conn: psycopg.Connection, embedding: list[float], limit: int = CANDIDATES) -> list[str]:
    """Identifiants des morceaux les plus proches (distance cosinus, index HNSW)."""
    rows = conn.execute(
        "SELECT id FROM chunks WHERE embedding IS NOT NULL ORDER BY embedding <=> %s LIMIT %s",
        (Vector(embedding), limit),
    ).fetchall()
    return [row[0] for row in rows]


def fulltext_search(conn: psycopg.Connection, keywords: str, limit: int = CANDIDATES) -> list[str]:
    """Identifiants des morceaux les mieux classés en plein texte (ts_rank, dictionnaire français)."""
    query = or_query(keywords)
    if not query:
        return []
    rows = conn.execute(
        "SELECT id FROM chunks, websearch_to_tsquery('french', %s) AS q "
        "WHERE tsv @@ q ORDER BY ts_rank(tsv, q) DESC, id LIMIT %s",
        (query, limit),
    ).fetchall()
    return [row[0] for row in rows]


_CHUNK_COLUMNS = "id, fiche_id, ordre, type, chemin, texte, nb_mots, hash, services, refs"


def _chunk_from_row(r: Any) -> Chunk:
    return Chunk(id=r[0], fiche_id=r[1], ordre=r[2], type=r[3], chemin=r[4], texte=r[5], nb_mots=r[6],
                 hash=r[7], services=r[8] or [], references=r[9] or [])


def load_chunks(conn: psycopg.Connection, chunk_ids: Sequence[str]) -> dict[str, Chunk]:
    """Relit des morceaux par identifiant."""
    rows = conn.execute(f"SELECT {_CHUNK_COLUMNS} FROM chunks WHERE id = ANY(%s)", (list(chunk_ids),)).fetchall()
    return {r[0]: _chunk_from_row(r) for r in rows}


def load_fiche_chunks(conn: psycopg.Connection, fiche_id: str) -> list[Chunk]:
    """Tous les morceaux d'une fiche, dans l'ordre de la fiche."""
    rows = conn.execute(f"SELECT {_CHUNK_COLUMNS} FROM chunks WHERE fiche_id = %s ORDER BY ordre",
                        (fiche_id,)).fetchall()
    return [_chunk_from_row(r) for r in rows]


def load_descriptions(conn: psycopg.Connection, fiche_ids: Sequence[str]) -> dict[str, str]:
    """Description (chapô) des fiches indiquées."""
    rows = conn.execute("SELECT id, COALESCE(description, '') FROM fiches WHERE id = ANY(%s)",
                        (list(fiche_ids),)).fetchall()
    return {r[0]: r[1] for r in rows}


def load_fiche_types(conn: psycopg.Connection, fiche_ids: Sequence[str]) -> dict[str, str]:
    """Type DILA des fiches indiquées (« Fiche Comment faire si conditionné »…)."""
    rows = conn.execute("SELECT id, COALESCE(type, '') FROM fiches WHERE id = ANY(%s)",
                        (list(fiche_ids),)).fetchall()
    return {r[0]: r[1] for r in rows}


def load_fiches(conn: psycopg.Connection, fiche_ids: Sequence[str]) -> dict[str, tuple[str, str, Any]]:
    """(titre, url, date_maj) des fiches indiquées."""
    rows = conn.execute("SELECT id, titre, url, date_maj FROM fiches WHERE id = ANY(%s)",
                        (list(fiche_ids),)).fetchall()
    return {r[0]: (r[1], r[2], r[3]) for r in rows}


# --- Fonction publique -----------------------------------------------------------------

@dataclass
class Timings:
    """Durées (secondes) des étapes de la dernière recherche."""

    reformulation: float = 0.0
    recherches: float = 0.0
    total: float = 0.0
    details: dict[str, float] = field(default_factory=dict)


last_timings = Timings()


def search(question: str, k: int = DEFAULT_K,
           connect: Callable[[], psycopg.Connection] = db.connect,
           reformulate_fn: Callable[[str], Reformulation] = reformulate,
           embed_fn: Callable[[Sequence[str]], list[list[float]]] | None = None,
           options: SearchOptions = SearchOptions(),
           ) -> tuple[Reformulation, list[SearchResult]]:
    """Recherche les fiches les plus pertinentes pour une question.

    1. reformulation (Mistral Small) ; 2. embedding de la question corrigée (et du titre idéal si
    l'option ``titre_ideal`` est active) en parallèle de la recherche plein texte, puis une recherche
    vectorielle par texte ; 3. fusion RRF ;
    4. regroupement par fiche (``k`` fiches, 3 extraits au plus).
    Option ``question_brute`` : la question telle que posée s'ajoute aux listes fusionnées (une recherche
    vectorielle et une recherche plein texte), pour moins dépendre des mots choisis par la reformulation.
    """
    global last_timings
    embed = embed_fn or llm.embed_with_retry
    start = time.perf_counter()
    reformulation = reformulate_fn(question)
    after_reformulation = time.perf_counter()

    with connect() as conn, ThreadPoolExecutor(max_workers=1) as pool:
        texts = [reformulation.question_corrigee]
        if options.titre_ideal and reformulation.titre_ideal:
            texts.append(reformulation.titre_ideal)
        raw_question = question.strip()
        use_raw = options.question_brute and not reformulation.brute and bool(raw_question)
        if use_raw and raw_question != reformulation.question_corrigee:
            texts.append(raw_question)
        embedding_future = pool.submit(lambda: embed(texts))  # un seul appel pour tous les textes
        t0 = time.perf_counter()
        text_rankings = [fulltext_search(conn, reformulation.requete_recherche)]
        if use_raw:
            text_rankings.append(fulltext_search(conn, raw_question))
        t_fulltext = time.perf_counter() - t0
        embeddings = embedding_future.result()
        t_embed_wait = time.perf_counter() - t0
        t1 = time.perf_counter()
        vector_rankings = [vector_search(conn, embedding) for embedding in embeddings]
        t_vector = time.perf_counter() - t1

        ranked = rrf([*vector_rankings, *text_rankings])
        chunks = load_chunks(conn, [cid for cid, _ in ranked])
        groups = group_by_fiche([(c, s) for c, s in ranked if c in chunks],
                                {cid: ch.fiche_id for cid, ch in chunks.items()},
                                k=RERANK_POOL if options.rerank else k)
        fiches = load_fiches(conn, [fiche_id for fiche_id, _, _ in groups])

    results = [
        SearchResult(fiche_id=fiche_id, titre=fiches[fiche_id][0], url=fiches[fiche_id][1],
                     date_maj=fiches[fiche_id][2], score=score, extraits=[chunks[c] for c in extract_ids])
        for fiche_id, score, extract_ids in groups if fiche_id in fiches
    ]

    # Reclassement avec Mistral (optionnel, étape 3)
    if options.rerank and results:
        classement, aucune_pertinente = rerank_mod.rerank(reformulation, results)
        reformulation.aucune_pertinente = aucune_pertinente
        fiche_to_result = {r.fiche_id: r for r in results}
        reordered = [fiche_to_result[fid] for fid in classement if fid in fiche_to_result]
        remaining = [r for r in results if r.fiche_id not in classement]
        results = (reordered + remaining)[:k]

    end = time.perf_counter()
    last_timings = Timings(
        reformulation=after_reformulation - start, recherches=end - after_reformulation, total=end - start,
        details={"plein texte": t_fulltext, "embedding (attente)": t_embed_wait, "vectorielle": t_vector},
    )
    return reformulation, results
