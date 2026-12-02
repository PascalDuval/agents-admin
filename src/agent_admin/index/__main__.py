"""Ligne de commande du module index.

Usage :
    uv run python -m agent_admin.index init                # crée l'extension, les tables et les index
    uv run python -m agent_admin.index load-fiches         # charge data/processed/fiches.jsonl (sans morceaux)
    uv run python -m agent_admin.index build --dry-run     # découpage + coût estimé, sans API ni base
    uv run python -m agent_admin.index build --limit 50    # essai sur 50 fiches
    uv run python -m agent_admin.index build               # tout le corpus (incrémental)
    uv run python -m agent_admin.index stats               # fiches, morceaux, embeddings manquants
    uv run python -m agent_admin.index search "Mon voisin fait du bruit la nuit, que faire ?"
"""

import argparse
import sys
from pathlib import Path

from agent_admin import db
from agent_admin.config import ConfigError
from agent_admin.console import use_utf8_output
from agent_admin.index import build as build_mod
from agent_admin.index.chunking import estimate_tokens
from agent_admin.index.store import (
    DEFAULT_FICHES,
    chunk_stats,
    fiche_stats,
    init_schema,
    load_fiches,
    read_fiches,
    size_stats,
)
from agent_admin.llm import EmbeddingError


def print_type_table(rows: list[tuple[str, int, int, int]]) -> None:
    """Affiche (type, nombre, taille moyenne, taille max) en colonnes."""
    print(f"  {'type':<12}{'nombre':>8}{'moy. mots':>11}{'max mots':>10}")
    for chunk_type, count, avg, biggest in rows:
        print(f"  {chunk_type:<12}{count:>8}{avg:>11}{biggest:>10}")


def print_stats() -> None:
    """Affiche, depuis la base : fiches par type, morceaux par type, embeddings manquants, version de vector."""
    with db.connect() as conn:
        by_type, total, vector_version = fiche_stats(conn)
        chunks = chunk_stats(conn)
        sizes = size_stats(conn)
    print(f"Fiches : {total}")
    for fiche_type, count in by_type:
        print(f"  - {fiche_type} : {count}")
    print(f"Morceaux : {chunks['total']} (taille moyenne {chunks['avg_words']} mots)")
    print_type_table(chunks["by_type"])
    print(f"Morceaux sans embedding : {chunks['without_embedding']}")
    print(f"Fiches sans morceau résumé : {chunks['fiches_without_resume']}")
    print(f"Extension vector : {vector_version or 'non installée'}")
    print(f"Taille de la base : {sizes['base']:.1f} Mo (table chunks {sizes['chunks']:.1f} Mo, "
          f"dont index {sizes['chunks_index']:.1f} Mo ; table fiches {sizes['fiches']:.1f} Mo)")


def dry_run(path: Path, limit: int | None) -> None:
    """Découpe sans appeler l'API ni toucher la base ; affiche la répartition et le coût maximal."""
    fiches = list(read_fiches(path))[:limit] if limit else list(read_fiches(path))
    chunks = build_mod.chunk_all(fiches)
    tokens = sum(estimate_tokens(c.texte) for c in chunks)
    print(f"{len(fiches)} fiches -> {len(chunks)} morceaux")
    print_type_table(build_mod.summarize_chunks(chunks))
    print(f"Tokens estimés (tout revectoriser) : {tokens:,}".replace(",", " "))
    print(f"Coût estimé maximal : {build_mod.estimate_cost(tokens):.2f} $")


def print_report(report: build_mod.BuildReport) -> None:
    """Bilan de fin de build."""
    print("Bilan :")
    print(f"  fiches traitées      : {report.fiches}")
    print(f"  morceaux créés       : {report.created}")
    print(f"  morceaux modifiés    : {report.modified}")
    print(f"  morceaux inchangés   : {report.unchanged}")
    print(f"  morceaux supprimés   : {report.deleted}" + (f" (dont fiches disparues : {report.fiches_deleted})"
                                                          if report.fiches_deleted else ""))
    print(f"  morceaux vectorisés  : {report.embedded}")
    print(f"  tokens estimés       : {report.tokens:,}".replace(",", " "))
    print(f"  coût estimé          : {report.cost:.4f} $")


def print_search(question: str, k: int) -> None:
    """Affiche la reformulation, puis les fiches trouvées et le chemin de leurs extraits."""
    from agent_admin.index import search as search_mod

    reformulation, results = search_mod.search(question, k=k)
    timings = search_mod.last_timings
    print(f"Question           : {question}")
    print(f"Question corrigée  : {reformulation.question_corrigee}")
    print(f"Requête mots-clés  : {reformulation.requete_recherche}")
    print(f"Pour un proche     : {'oui' if reformulation.pour_un_proche else 'non'}"
          + ("   (reformulation impossible : question brute utilisée)" if reformulation.brute else ""))
    print()
    if not results:
        print("Aucune fiche trouvée.")
    for rank, result in enumerate(results, start=1):
        print(f"{rank}. {result.fiche_id} – {result.titre}  (score {result.score:.4f}, mise à jour {result.date_maj})")
        for extract in result.extraits:
            print(f"     - [{extract.id}] {extract.chemin}")
    details = ", ".join(f"{name} {seconds:.2f} s" for name, seconds in timings.details.items())
    print()
    print(f"Temps : {timings.total:.2f} s (reformulation {timings.reformulation:.2f} s ; "
          f"recherches {timings.recherches:.2f} s : {details})")


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée en ligne de commande."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="Index des fiches dans PostgreSQL + pgvector.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="créer le schéma (idempotent)")
    load = sub.add_parser("load-fiches", help="charger fiches.jsonl dans la table fiches")
    load.add_argument("--fichier", type=Path, default=DEFAULT_FICHES, help="fichier JSONL des fiches")
    build = sub.add_parser("build", help="découper, vectoriser et charger les morceaux")
    build.add_argument("--fichier", type=Path, default=DEFAULT_FICHES, help="fichier JSONL des fiches")
    build.add_argument("--limit", type=int, default=None, help="ne traiter que les N premières fiches")
    build.add_argument("--batch", type=int, default=build_mod.DEFAULT_BATCH, help="textes par appel d'embedding")
    build.add_argument("--dry-run", action="store_true", help="découpage et coût estimé, sans API ni base")
    sub.add_parser("stats", help="fiches, morceaux par type, embeddings manquants, version de vector")
    search = sub.add_parser("search", help="rechercher les fiches pertinentes pour une question")
    search.add_argument("question", help="question en langage courant, entre guillemets")
    search.add_argument("-k", type=int, default=5, help="nombre de fiches renvoyées")
    args = parser.parse_args(argv)

    fichier = getattr(args, "fichier", None)
    if fichier is not None and not fichier.is_file():
        print(f"Fichier introuvable : {fichier}", file=sys.stderr)
        return 1
    try:
        if args.command == "init":
            with db.connect(with_vector=False) as conn:
                init_schema(conn)
            print(f"Schéma appliqué sur {db.masked_url()}")
        elif args.command == "load-fiches":
            with db.connect() as conn:
                count = load_fiches(conn, args.fichier)
            print(f"{count} fiches chargées (insertion ou mise à jour) depuis {args.fichier}")
        elif args.command == "build" and args.dry_run:
            dry_run(args.fichier, args.limit)
        elif args.command == "build":
            with db.connect() as conn:
                report = build_mod.run_build(conn, args.fichier, limit=args.limit, batch_size=args.batch)
            print_report(report)
        elif args.command == "stats":
            print_stats()
        elif args.command == "search":
            print_search(args.question, args.k)
    except (ConfigError, EmbeddingError, build_mod.BuildError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
