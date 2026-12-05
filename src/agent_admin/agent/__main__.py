"""Ligne de commande de l'agent.

Usage :
    uv run python -m agent_admin.agent "Ma carte d'identité expire, comment la renouveler ?"
    uv run python -m agent_admin.agent "question" --json     # objet complet
    uv run python -m agent_admin.agent "question" --debug    # + fiches, contexte, durées, coût estimé
    uv run python -m agent_admin.agent --aidant "question"   # force le mode aidant
"""

from __future__ import annotations

import argparse
import sys

from agent_admin.agent.answer import answer_question
from agent_admin.agent.render import render_debug, render_json, render_text
from agent_admin.config import ConfigError
from agent_admin.console import use_utf8_output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m agent_admin.agent",
                                     description="Répond à une question sur une démarche administrative.")
    parser.add_argument("question", help="la question, entre guillemets")
    parser.add_argument("--json", action="store_true", help="afficher l'objet JSON complet")
    parser.add_argument("--debug", action="store_true", help="ajouter fiches, contexte, durées et coût")
    parser.add_argument("--aidant", action="store_true", help="forcer le mode aidant")
    return parser


def main(argv: list[str] | None = None) -> int:
    use_utf8_output()
    args = build_parser().parse_args(argv)
    question = args.question.strip()
    if not question:
        print("Erreur : la question est vide.", file=sys.stderr)
        return 1
    try:
        answer = answer_question(question, aidant=args.aidant)
    except ConfigError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return 1
    sys.stdout.write(render_json(answer) if args.json else render_text(answer))
    if args.debug:
        sys.stdout.write(render_debug(answer))
    return 0


if __name__ == "__main__":
    sys.exit(main())
