"""Ligne de commande du module evals.

Usage :
    uv run python -m agent_admin.evals check                      # valide le jeu (sans API ni base)
    uv run python -m agent_admin.evals retrieval --limit 3        # essai sur 3 questions
    uv run python -m agent_admin.evals retrieval --label "J9"     # tout le jeu (payant : ~0,01 €)
    uv run python -m agent_admin.evals retrieval --ids Q001,Q007  # quelques questions
    uv run python -m agent_admin.evals retrieval --repetitions 3 --label "J15"  # stabilité (3 passages, sans cache)
    uv run python -m agent_admin.evals report evals/rapports/<fichier>.json  # régénère le Markdown
    uv run python -m agent_admin.evals conversations --label "J13"  # conversations scriptées (payant)
    uv run python -m agent_admin.evals e2e --no-cache --label "J15"  # agent complet sur les 50 questions (payant)
"""

from __future__ import annotations

import argparse
import sys
from typing import Any
from dataclasses import asdict
from functools import partial
from pathlib import Path

from agent_admin.config import ConfigError
from agent_admin.console import use_utf8_output
from agent_admin.evals.dataset import (
    DEFAULT_FICHES,
    DEFAULT_QUESTIONS,
    DatasetError,
    check_dataset,
    load_fiche_titles,
    load_questions,
)
from agent_admin.evals.reformulation_cache import ReformulationCache
from agent_admin import config
from agent_admin.agent.answer import answer_question
from agent_admin.evals.answers import build_answers_run, run_answers, write_answers
from agent_admin.evals.e2e import build_e2e_run, run_e2e, write_e2e
from agent_admin.evals.conversations import (DEFAULT_CONVERSATIONS, build_conversations_run, load_conversations,
                                             run_conversations, write_conversations)
from agent_admin.evals.report import DEFAULT_REPORTS, build_run, git_commit, options_text, write_run, write_markdown
from agent_admin.evals.retrieval import QuestionResult, run_retrieval
from agent_admin.evals.stability import build_stability_run, write_stability
from agent_admin.index.reformulate import reformulate
from agent_admin.index.search import SearchOptions, search


def cmd_check(args: argparse.Namespace) -> int:
    """Valide le jeu de questions et affiche un résumé."""
    titles = load_fiche_titles(args.fiches)
    if not titles:
        print(f"Fichier des fiches introuvable ou vide : {args.fiches}", file=sys.stderr)
        return 1
    report = check_dataset(args.questions, titles)
    print(f"{report.count} questions dans {args.questions}")
    print("Par type : " + ", ".join(f"{k} {v}" for k, v in sorted(report.by_type.items())))
    print("Par thème : " + ", ".join(f"{k} {v}" for k, v in sorted(report.by_theme.items())))
    print("Par lot : " + ", ".join(f"{k} {v}" for k, v in sorted(report.by_lot.items())))
    for warning in report.warnings:
        print(f"  avertissement : {warning}")
    for error in report.errors:
        print(f"  ERREUR : {error}")
    if report.errors:
        print(f"{len(report.errors)} erreur(s) bloquante(s).")
        return 1
    print(f"Aucune erreur ({len(report.warnings)} avertissement(s)).")
    return 0


def print_progress(result: QuestionResult) -> None:
    """Une ligne par question pendant l'évaluation."""
    if result.erreur:
        status = f"ERREUR ({result.erreur})"
    elif result.comportement_attendu != "repondre":
        first = result.obtenues[0]["id"] if result.obtenues else "aucune"
        status = f"hors périmètre, 1re fiche {first}"
    elif result.rang_attendue:
        status = f"OK, rang {result.rang_attendue}"
    elif result.rang_acceptable:
        status = f"acceptable seulement, rang {result.rang_acceptable}"
    else:
        status = "ÉCHEC"
    print(f"  {result.id} : {status} ({result.duree:.1f} s)", flush=True)


def cmd_retrieval(args: argparse.Namespace) -> int:
    """Évalue la recherche et écrit le rapport."""
    try:
        options = SearchOptions.from_names(args.options) if args.options is not None else SearchOptions()
    except ValueError as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    questions = load_questions(args.questions)
    if args.ids:
        wanted = {i.strip() for i in args.ids.split(",") if i.strip()}
        unknown = wanted - {q.id for q in questions}
        if unknown:
            print(f"Identifiants inconnus : {', '.join(sorted(unknown))}", file=sys.stderr)
            return 1
        questions = [q for q in questions if q.id in wanted]
    if args.limit:
        questions = questions[: args.limit]
    if args.repetitions > 1:
        return run_stability(args, questions, options)
    cache = ReformulationCache(args.cache_reformulation) if args.cache_reformulation and not args.no_cache else None
    reformulate_fn = cache.wrap(reformulate) if cache else reformulate
    search_fn = partial(search, options=options, reformulate_fn=reformulate_fn)
    print(f"Évaluation de {len(questions)} question(s), k = {args.k}, options : {options_text(asdict(options))}…")
    results = run_retrieval(questions, search_fn=search_fn, k=args.k, on_result=print_progress)
    if cache:
        cache.save()
    run = build_run(results, k=args.k, label=args.label, commit=git_commit(),
                    titles=load_fiche_titles(args.fiches), options=asdict(options),
                    cache_stats={"hits": cache.hits, "misses": cache.misses} if cache else None)
    json_path, md_path = write_run(run, args.out, reference=args.reference)
    g = run["metriques"]["global"]
    failures = sum(r.comportement_attendu == "repondre" and r.erreur is None and r.rang_attendue is None
                   for r in results)
    print()
    print(f"Score principal (top {args.k} attendue) : {g['top5_attendue']:.1f} % sur {g['n']} questions")
    print(f"Top {args.k} acceptable : {g['top5_acceptable']:.1f} % · top 1 : {g['top1']:.1f} % · "
          f"rappel@20 : {g['rappel20']:.1f} % · MRR : {g['mrr']:.3f}")
    for lot, m in run["metriques"]["par_lot"].items():
        print(f"  lot {lot} : {m['top5_attendue']:.1f} % en top {args.k} sur {m['n']} questions")
    print(f"Échecs : {failures} · erreurs : {g['erreurs']} · durée moyenne : {g['duree_moyenne']:.1f} s")
    print(f"Coût estimé : {run['meta']['cout_estime_dollars']:.4f} $")
    print(f"Rapport : {md_path}")
    print(f"Données : {json_path}")
    return 0


def run_stability(args: argparse.Namespace, questions: list, options: SearchOptions) -> int:
    """Plusieurs passages sans cache de reformulation ; rapport *_stabilite (questions instables)."""
    search_fn = partial(search, options=options, reformulate_fn=reformulate)
    passes = []
    for number in range(1, args.repetitions + 1):
        print(f"Passage {number}/{args.repetitions} : {len(questions)} question(s), "
              f"options : {options_text(asdict(options))}…", flush=True)
        passes.append(run_retrieval(questions, search_fn=search_fn, k=args.k, on_result=print_progress))
    cost = sum(build_run(p, k=args.k, label="", commit="", titles={}, options=asdict(options))["meta"]
               ["cout_estime_dollars"] for p in passes)
    run = build_stability_run(passes, label=args.label, options=asdict(options), cost=cost)
    json_path, md_path = write_stability(run, args.out)
    print()
    print(f"Top {args.k} par passage : {' / '.join(f'{v:.1f} %' for v in run['top5_par_passage'])} "
          f"(moyenne {run['top5_moyen']:.1f} %)")
    print(f"Questions instables : {len(run['instables'])} {', '.join(run['instables'])}")
    print(f"Jamais trouvées : {len(run['jamais_trouvees'])} {', '.join(run['jamais_trouvees'])}")
    print(f"Coût estimé : {cost:.4f} $")
    print(f"Rapport : {md_path}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """Régénère le Markdown d'un rapport JSON existant."""
    if not args.json.exists():
        print(f"Fichier introuvable : {args.json}", file=sys.stderr)
        return 1
    print(f"Rapport : {write_markdown(args.json)}")
    return 0


def print_answer_progress(row: dict[str, Any]) -> None:
    if "erreur" in row:
        print(f"  {row['id']} : ERREUR ({row['erreur']})", flush=True)
        return
    json_ok = "–" if row["json_du_premier_coup"] is None else row["json_du_premier_coup"]
    print(f"  {row['id']} : {row['verdict_source']}, JSON 1er coup {json_ok} ({row['duree_s']} s)", flush=True)


def cmd_answers(args: argparse.Namespace) -> int:
    """Lance l'agent sur les questions indiquées et écrit le rapport des réponses."""
    questions = load_questions(args.questions)
    wanted = [i.strip() for i in args.ids.split(",") if i.strip()]
    by_id = {q.id: q for q in questions}
    unknown = [i for i in wanted if i not in by_id]
    if unknown:
        print(f"Identifiants inconnus : {', '.join(unknown)}", file=sys.stderr)
        return 1
    print(f"Réponses de l'agent sur {len(wanted)} question(s), modèle {args.model}…")
    answer_fn = partial(answer_question, model=args.model, reasoning_effort=args.reasoning_effort)
    rows = run_answers([by_id[i] for i in wanted], answer_fn=answer_fn, on_result=print_answer_progress)
    run = build_answers_run(rows, label=args.label, model=args.model, reasoning_effort=args.reasoning_effort)
    json_path, md_path = write_answers(run, args.out)
    s = run["resume"]
    print()
    print(f"JSON valide du premier coup : {s['json_du_premier_coup']}/{s['json_controles']} · "
          f"source attendue ou acceptable : {s['source_attendue_ou_acceptable']}/{s['n']} · "
          f"chiffres sans source : {s['chiffres_sans_source']}")
    print(f"Coût total estimé : {s['cout_total_dollars']:.4f} $ · durée moyenne : {s['duree_moyenne_s']:.1f} s")
    print(f"Rapport : {md_path}")
    print(f"Données : {json_path}")
    return 0


def cmd_conversations(args: argparse.Namespace) -> int:
    """Joue les conversations scriptées et écrit le rapport (question → clarification → choix → réponse)."""
    conversations = load_conversations(args.file)
    if args.ids:
        wanted = {i.strip() for i in args.ids.split(",")}
        conversations = [c for c in conversations if c.id in wanted]
    if not conversations:
        print(f"Aucune conversation trouvée dans {args.file}", file=sys.stderr)
        return 1
    print(f"{len(conversations)} conversation(s)…")

    def progress(row: dict[str, Any]) -> None:
        if "erreur" in row:
            print(f"  {row['id']} : ERREUR ({row['erreur']})", flush=True)
        else:
            print(f"  {row['id']} : {row['questions_posees']} question(s), puis {row['type_final']} "
                  f"({row['duree_s']} s)", flush=True)

    rows = run_conversations(conversations, answer_question, on_result=progress)
    run = build_conversations_run(rows, label=args.label)
    json_path, md_path = write_conversations(run, args.out)
    print(f"Coût total estimé : {run['resume']['cout_total_dollars']:.4f} $")
    print(f"Rapport : {md_path}")
    print(f"Données : {json_path}")
    return 0


def cmd_e2e(args: argparse.Namespace) -> int:
    """Agent complet sur les questions du jeu (sans cache de reformulation par défaut) ; rapport *_e2e."""
    questions = load_questions(args.questions)
    if args.ids:
        wanted = {i.strip() for i in args.ids.split(",")}
        questions = [q for q in questions if q.id in wanted]
    if args.limit:
        questions = questions[:args.limit]
    cache = None if args.no_cache or not args.cache_reformulation else ReformulationCache(args.cache_reformulation)
    answer_fn = answer_question
    if cache:
        answer_fn = partial(answer_question, search_fn=partial(search, reformulate_fn=cache.wrap(reformulate)))
    print(f"Bout en bout : {len(questions)} question(s) × {args.repetitions}, "
          f"{'avec' if cache else 'sans'} cache de reformulation…")

    def progress(row: dict[str, Any]) -> None:
        print(f"  {row['id']} (r{row['repetition']}) : {row['verdict']} "
              f"[{row.get('kind', '–')}, {row.get('source_principale') or '–'}] ({row['duree_s']} s)", flush=True)

    rows = run_e2e(questions, answer_fn, repetitions=args.repetitions, on_result=progress)
    if cache:
        cache.save()
    run = build_e2e_run(rows, label=args.label, repetitions=args.repetitions, cache=bool(cache))
    json_path, md_path = write_e2e(run, args.out)
    s = run["resume"]
    print(f"\nScore de bout en bout : {s['score_e2e']} % ({s['succes']}/{s['n']}) · à revoir : {s['a_revoir']} · "
          f"chiffres sans source : {s['chiffres_sans_source']}")
    print(f"Coût total estimé : {s['cout_total_dollars']:.4f} $ · durée moyenne : {s['duree_moyenne_s']} s")
    print(f"Rapport : {md_path}\nDonnées : {json_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m agent_admin.evals",
                                     description="Évaluation de la recherche sur le jeu de questions.")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_paths(p: argparse.ArgumentParser) -> None:
        p.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS, help="jeu de questions")
        p.add_argument("--fiches", type=Path, default=DEFAULT_FICHES, help="fiches normalisées")

    check = sub.add_parser("check", help="valider le jeu de questions (sans API ni base)")
    add_paths(check)
    check.set_defaults(func=cmd_check)

    retrieval = sub.add_parser("retrieval", help="évaluer la recherche (appelle Mistral : payant)")
    add_paths(retrieval)
    retrieval.add_argument("--k", type=int, default=5, help="nombre de fiches regardées (défaut 5)")
    retrieval.add_argument("--ids", help="identifiants séparés par des virgules, ex. Q001,Q007")
    retrieval.add_argument("--limit", type=int, help="seulement les N premières questions")
    retrieval.add_argument("--label", default="", help="texte libre noté dans le rapport")
    retrieval.add_argument("--out", type=Path, default=DEFAULT_REPORTS, help="dossier des rapports")
    retrieval.add_argument("--options", help="options actives séparées par des virgules (rerank), "
                                             "« aucune » pour les désactiver toutes ; défaut : valeurs du code")
    retrieval.add_argument("--cache-reformulation", type=Path,
                           help="fichier JSON des reformulations : relues si présentes, complétées sinon")
    retrieval.add_argument("--reference", type=Path, help="rapport JSON de référence pour la comparaison")
    retrieval.add_argument("--repetitions", type=int, default=1,
                           help="passages identiques (> 1 : rapport de stabilité, sans cache de reformulation)")
    retrieval.add_argument("--no-cache", action="store_true", help="ignorer le cache de reformulation")
    retrieval.set_defaults(func=cmd_retrieval)

    report = sub.add_parser("report", help="régénérer le Markdown d'un rapport JSON (sans API)")
    report.add_argument("json", type=Path, help="fichier *_retrieval.json")
    report.set_defaults(func=cmd_report)

    answers = sub.add_parser("answers", help="lancer l'agent sur des questions (appelle Mistral : payant)")
    add_paths(answers)
    answers.add_argument("--ids", required=True, help="identifiants séparés par des virgules, ex. Q001,Q026")
    answers.add_argument("--label", default="", help="texte libre noté dans le rapport")
    answers.add_argument("--out", type=Path, default=DEFAULT_REPORTS, help="dossier des rapports")
    answers.add_argument("--model", default=config.MODEL_ANSWER, help="modèle de réponse (défaut : config.MODEL_ANSWER)")
    answers.add_argument("--reasoning-effort", choices=["none", "low", "medium", "high"],
                         default=config.ANSWER_REASONING_EFFORT, help="réflexion du modèle, si le modèle l'accepte")
    answers.set_defaults(func=cmd_answers)

    conv = sub.add_parser("conversations", help="conversations scriptées avec clarification (appelle Mistral : payant)")
    conv.add_argument("--file", type=Path, default=DEFAULT_CONVERSATIONS, help="tableau Markdown des conversations")
    conv.add_argument("--ids", help="numéros séparés par des virgules")
    conv.add_argument("--label", default="", help="texte libre noté dans le rapport")
    conv.add_argument("--out", type=Path, default=DEFAULT_REPORTS, help="dossier des rapports")
    conv.set_defaults(func=cmd_conversations)

    e2e = sub.add_parser("e2e", help="agent complet sur les questions du jeu (appelle Mistral : payant)")
    add_paths(e2e)
    e2e.add_argument("--repetitions", type=int, default=1, help="passages complets (défaut 1)")
    e2e.add_argument("--no-cache", action="store_true", help="sans cache de reformulation (défaut)")
    e2e.add_argument("--cache-reformulation", type=Path, help="cache de reformulation (mesures comparables)")
    e2e.add_argument("--ids", help="identifiants séparés par des virgules")
    e2e.add_argument("--limit", type=int, help="seulement les N premières questions")
    e2e.add_argument("--label", default="", help="texte libre noté dans le rapport")
    e2e.add_argument("--out", type=Path, default=DEFAULT_REPORTS, help="dossier des rapports")
    e2e.set_defaults(func=cmd_e2e)
    return parser


def main(argv: list[str] | None = None) -> int:
    use_utf8_output()
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (DatasetError, ConfigError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
