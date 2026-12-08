"""Mise à jour des fiches : télécharger, mettre la base à jour, vérifier la qualité, prévenir (J21).

Usage :
    uv run python -m agent_admin.maj                 # passage quotidien (≈ 0,01 $ : embeddings + recherche)
    uv run python -m agent_admin.maj --dry-run       # télécharge, compare, estime ; base inchangée, rien de payant
    uv run python -m agent_admin.maj --e2e           # + évaluation de bout en bout (≈ 0,25 $, le dimanche)
    uv run python -m agent_admin.maj --zip <chemin>  # archive locale (tests, rejouer un jour)
    uv run python -m agent_admin.maj --taille        # taille de la base et gain estimé de halfvec, sans rien changer

Code de sortie : 0 = OK ou rien de nouveau, 1 = erreur technique, 2 = alerte (qualité, coût ou taille).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from agent_admin import config
from agent_admin.console import use_utf8_output
from agent_admin.maj.pipeline import Options, Paths, Services, run
from agent_admin.maj.report import headline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m agent_admin.maj",
                                     description="Mise à jour quotidienne des fiches Service-Public (DILA).")
    parser.add_argument("--dry-run", action="store_true",
                        help="télécharger, comparer et estimer le coût, sans toucher à la base ni rien payer")
    parser.add_argument("--zip", type=Path, help="archive locale au lieu du téléchargement")
    parser.add_argument("--force", action="store_true",
                        help="passer outre le plafond de coût et retraiter une archive déjà traitée")
    parser.add_argument("--e2e", action="store_true", help="lancer aussi l'évaluation de bout en bout (≈ 0,25 $)")
    parser.add_argument("--sans-eval", action="store_true", help="ne pas contrôler la recherche après la mise à jour")
    parser.add_argument("--plafond", type=float, default=config.MAJ_PLAFOND_DOLLARS,
                        help=f"coût maximal des embeddings en dollars (défaut {config.MAJ_PLAFOND_DOLLARS:.2f})")
    parser.add_argument("--taille", action="store_true",
                        help="afficher la taille de la base et le gain estimé de halfvec, puis s'arrêter")
    return parser


def print_sizes() -> int:
    from agent_admin.maj.services import halfvec_estimate, sizes

    t, h = sizes(), halfvec_estimate()
    print(f"Base Neon : {t['base']:.1f} Mo sur 1 024 Mo (fiches {t['fiches']:.1f} Mo, morceaux {t['chunks']:.1f} Mo "
          f"dont index {t['chunks_index']:.1f} Mo, retours {t['retours']:.2f} Mo)")
    print(f"Vecteurs : {h['vecteurs']:.1f} Mo ; index HNSW : {h['index_hnsw']:.1f} Mo")
    print(f"Avec halfvec(1024) (estimation, sans migrer) : gain ≈ {h['gain']:.0f} Mo, base ≈ {h['apres']:.0f} Mo")
    return 0


def main(argv: list[str] | None = None, services: Services | None = None, paths: Paths | None = None) -> int:
    use_utf8_output()
    args = build_parser().parse_args(argv)
    if args.zip is not None and not args.zip.is_file():
        print(f"Archive introuvable : {args.zip}", file=sys.stderr)
        return 1
    if args.taille:
        return print_sizes()
    if services is None:
        from agent_admin.maj.services import real_services

        services = real_services()
    options = Options(zip_path=args.zip, dry_run=args.dry_run, force=args.force, e2e=args.e2e,
                      sans_eval=args.sans_eval, plafond=args.plafond)
    result = run(paths or Paths(), options, services)
    print()
    for path in result.rapports:
        print(f"Rapport : {path}")
    print(f"Coût réel : {result.cout_reel:.4f} $")
    print(headline(result))
    return result.code


if __name__ == "__main__":
    sys.exit(main())
