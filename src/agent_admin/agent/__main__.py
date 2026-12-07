"""Ligne de commande de l'agent.

Usage :
    uv run python -m agent_admin.agent "Ma carte d'identité expire, comment la renouveler ?"
    uv run python -m agent_admin.agent "question" --json     # objet complet
    uv run python -m agent_admin.agent "question" --debug    # + fiches, contexte, durées, coût estimé
    uv run python -m agent_admin.agent --aidant "question"   # force le mode aidant
    uv run python -m agent_admin.agent --conversation        # conversation sur plusieurs tours (q pour quitter)
    uv run python -m agent_admin.agent --commune "Nantua" "Où refaire ma carte d'identité ?"  # guichets (J14)
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from agent_admin.agent.answer import answer_question
from agent_admin.agent.models import UNKNOWN_CHOICE, Answer, ClarifyQuestion, Tour
from agent_admin.agent.render import render_debug, render_json, render_text
from agent_admin.config import ConfigError
from agent_admin.console import use_utf8_output

QUIT = {"q", "quitter", "exit"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m agent_admin.agent",
                                     description="Répond à une question sur une démarche administrative.")
    parser.add_argument("question", nargs="?", default="", help="la question, entre guillemets")
    parser.add_argument("--json", action="store_true", help="afficher l'objet JSON complet")
    parser.add_argument("--debug", action="store_true", help="ajouter fiches, contexte, durées et coût")
    parser.add_argument("--aidant", action="store_true", help="forcer le mode aidant")
    parser.add_argument("--commune", help="commune ou code postal de l'usager (bloc « Où aller »)")
    parser.add_argument("--conversation", action="store_true",
                        help="conversation sur plusieurs tours (historique en mémoire seulement)")
    return parser


def pick_choice(question: ClarifyQuestion, reply: str) -> str:
    """Choix de l'usager : numéro de la liste ou texte libre ; vide ou inconnu → « Je ne sais pas »."""
    reply = reply.strip()
    if reply.isdigit() and 1 <= int(reply) <= len(question.choices):
        return question.choices[int(reply) - 1]
    for choice in question.choices:
        if reply and reply.lower() == choice.lower():
            return choice
    return reply or UNKNOWN_CHOICE


def run_conversation(input_fn: Callable[[str], str] = input,
                     answer_fn: Callable[..., Answer] = answer_question,
                     aidant: bool = False, debug: bool = False) -> int:
    """Boucle question → réponse ; l'historique reste en mémoire et disparaît à la fin."""
    historique: list[Tour] = []
    print("Posez votre question (q pour quitter).")
    while True:
        try:
            question = input_fn("\nVous : ").strip()
        except EOFError:
            return 0
        if question.lower() in QUIT:
            return 0
        if not question:
            continue
        historique = [t for t in historique if t.kind != "clarification"]  # nouvelle question
        answer = answer_fn(question, historique=historique, aidant=aidant)
        while True:
            sys.stdout.write("\n" + render_text(answer))
            if debug:
                sys.stdout.write(render_debug(answer))
            tour = Tour(question=question, answer=answer, search=answer.debug.get("recherche"))
            historique.append(tour)
            if answer.kind != "clarification":
                break
            for clarify in answer.questions:
                try:
                    reply = input_fn(f"Votre choix ({clarify.text}) : ")
                except EOFError:
                    return 0
                if reply.strip().lower() in QUIT:
                    return 0
                tour.choices.append(pick_choice(clarify, reply))
            answer = answer_fn(question, historique=historique, aidant=aidant)


def main(argv: list[str] | None = None) -> int:
    use_utf8_output()
    args = build_parser().parse_args(argv)
    try:
        if args.conversation:
            return run_conversation(aidant=args.aidant, debug=args.debug)
        question = args.question.strip()
        if not question:
            print("Erreur : la question est vide.", file=sys.stderr)
            return 1
        if args.commune:
            answer = answer_question(question, aidant=args.aidant, commune=args.commune)
        else:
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
