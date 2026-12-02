"""Ligne de commande du module index.

Usage :
    uv run python -m agent_admin.index init          # crée l'extension, les tables et les index
    uv run python -m agent_admin.index load-fiches   # charge data/processed/fiches.jsonl
    uv run python -m agent_admin.index stats         # fiches par type + version de vector
"""

import argparse
import sys
from pathlib import Path

from agent_admin import db
from agent_admin.config import ConfigError
from agent_admin.console import use_utf8_output
from agent_admin.index.store import DEFAULT_FICHES, fiche_stats, init_schema, load_fiches


def print_stats() -> None:
    """Affiche, depuis la base, le nombre de fiches par type et la version de vector."""
    with db.connect() as conn:
        by_type, total, vector_version = fiche_stats(conn)
    print("Fiches par type :")
    for fiche_type, count in by_type:
        print(f"  - {fiche_type} : {count}")
    print(f"Total : {total}")
    print(f"Extension vector : {vector_version or 'non installée'}")


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée en ligne de commande."""
    use_utf8_output()
    parser = argparse.ArgumentParser(description="Index des fiches dans PostgreSQL + pgvector.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="créer le schéma (idempotent)")
    load = sub.add_parser("load-fiches", help="charger fiches.jsonl dans la table fiches")
    load.add_argument("--fichier", type=Path, default=DEFAULT_FICHES, help="fichier JSONL des fiches")
    sub.add_parser("stats", help="afficher les fiches par type et la version de vector")
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            with db.connect(with_vector=False) as conn:
                init_schema(conn)
            print(f"Schéma appliqué sur {db.masked_url()}")
        elif args.command == "load-fiches":
            if not args.fichier.is_file():
                print(f"Fichier introuvable : {args.fichier}", file=sys.stderr)
                return 1
            with db.connect() as conn:
                count = load_fiches(conn, args.fichier)
            print(f"{count} fiches chargées (insertion ou mise à jour) depuis {args.fichier}")
        elif args.command == "stats":
            print_stats()
    except ConfigError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
