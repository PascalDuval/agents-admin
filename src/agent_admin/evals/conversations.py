"""Conversations scriptées (J13) : question → clarification éventuelle → choix scripté → réponse finale.

Les questions viennent d'un tableau Markdown (``evals/questions_J13_clarification.md``), pas de
``questions.jsonl``. Colonnes : n°, question, comportement attendu, choix scripté (plusieurs choix séparés
par « ; », un par question de clarification ; variantes séparées par « / »). Le jugement conforme / non conforme reste à Pascal.
"""

from __future__ import annotations

import json
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_admin.agent.models import UNKNOWN_CHOICE, Answer, ClarifyQuestion, Tour
from agent_admin.agent.prompts import PROMPT_VERSION
from agent_admin.agent.render import render_text
from agent_admin.evals.answers import SEARCH_COST
from agent_admin.evals.report import free_base, git_commit

DEFAULT_CONVERSATIONS = Path("evals/questions_J13_clarification.md")
CONVERSATIONS_SUFFIX = "_conversations"


@dataclass(frozen=True)
class ScriptedConversation:
    """Une conversation à jouer : question, comportement attendu et choix de l'usager."""

    id: str
    question: str
    expected: str
    choices: list[str]


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).strip()


def load_conversations(path: Path) -> list[ScriptedConversation]:
    """Lit le premier tableau Markdown à 4 colonnes du fichier (ligne d'en-tête et séparateur ignorées)."""
    conversations: list[ScriptedConversation] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|") or len(cells) != 4 or set(cells[0]) <= set("-: "):
            continue
        if _plain(cells[0]) in {"n°", "no", "n"}:
            continue
        choices = [c.strip() for c in cells[3].split(";") if c.strip()]
        conversations.append(ScriptedConversation(id=cells[0], question=cells[1].strip("« »\""),
                                                  expected=cells[2], choices=choices))
    return conversations


def match_choice(question: ClarifyQuestion, scripted: str) -> str:
    """Choix proposé qui correspond au choix scripté (inclusion, sans accents) ; sinon « Je ne sais pas ».

    Le choix scripté peut donner des variantes séparées par « / » (« Voiture / Occasion »), essayées dans l'ordre.
    """
    if not question.choices:  # saisie libre (commune, J14) : l'usager écrit le texte scripté
        return scripted.strip() or UNKNOWN_CHOICE
    for wanted in (_plain(w) for w in scripted.split(" / ")):
        for choice in question.choices:
            if wanted and (wanted in _plain(choice) or _plain(choice) in wanted):
                return choice
    return UNKNOWN_CHOICE


def _cost(answer: Answer) -> float:
    return answer.debug.get("cout_modele_dollars", 0.0) + SEARCH_COST


def run_conversation(conversation: ScriptedConversation, answer_fn: Callable[..., Answer]) -> dict[str, Any]:
    """Joue une conversation ; au plus un tour de clarification (l'agent doit répondre au 2e tour)."""
    start = time.perf_counter()
    turns: list[dict[str, Any]] = []
    first = answer_fn(conversation.question)
    turns.append({"role": "agent", "kind": first.kind, "texte": render_text(first)})
    final, cost, questions = first, _cost(first), list(first.questions)
    if first.kind == "clarification":
        picked = [match_choice(q, conversation.choices[i] if i < len(conversation.choices) else "")
                  for i, q in enumerate(first.questions)]
        turns.append({"role": "usager", "choix": picked})
        tour = Tour(question=conversation.question, answer=first, choices=picked,
                    search=first.debug.get("recherche"))
        final = answer_fn(conversation.question, historique=[tour])
        cost += final.debug.get("cout_modele_dollars", 0.0)
        cost += SEARCH_COST if any(c != UNKNOWN_CHOICE for c in picked) else 0.0
        turns.append({"role": "agent", "kind": final.kind, "texte": render_text(final)})
    return {
        "id": conversation.id, "question": conversation.question, "attendu": conversation.expected,
        "questions_posees": len(questions), "questions": [q.text for q in questions],
        "type_final": final.kind, "source_principale": final.main_source if final.kind == "reponse" else "",
        "pistes": [f"{lead.title} [{lead.source}]" for lead in final.leads],
        "avertissements": first.warnings + (final.warnings if final is not first else []),
        "tours": turns, "duree_s": round(time.perf_counter() - start, 2), "cout_estime_dollars": round(cost, 6),
    }


def run_conversations(conversations: Sequence[ScriptedConversation], answer_fn: Callable[..., Answer],
                      on_result: Callable[[dict[str, Any]], None] | None = None) -> list[dict[str, Any]]:
    rows = []
    for conversation in conversations:
        try:
            row = run_conversation(conversation, answer_fn)
        except Exception as error:  # noqa: BLE001 - noté dans le rapport, le lot continue
            row = {"id": conversation.id, "question": conversation.question, "attendu": conversation.expected,
                   "erreur": f"{type(error).__name__}: {error}"}
        if on_result:
            on_result(row)
        rows.append(row)
    return rows


def build_conversations_run(rows: Sequence[dict[str, Any]], label: str, now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now()
    ok = [r for r in rows if "erreur" not in r]
    return {"meta": {"date": now.isoformat(timespec="seconds"), "label": label, "commit": git_commit(),
                     "prompt_version": PROMPT_VERSION},
            "resume": {"n": len(rows), "erreurs": len(rows) - len(ok),
                       "clarifications": sum(r["questions_posees"] > 0 for r in ok),
                       "plus_de_2_questions": sum(r["questions_posees"] > 2 for r in ok),
                       "cout_total_dollars": round(sum(r["cout_estime_dollars"] for r in ok), 6)},
            "resultats": list(rows)}


def render_conversations_md(run: dict[str, Any]) -> str:
    meta, s = run["meta"], run["resume"]
    lines = ["# Conversations de l'agent (clarification)", "",
             f"- Date : {meta['date']}", f"- Label : {meta['label'] or '–'}", f"- Commit : {meta['commit']}",
             f"- Prompt : {meta['prompt_version']}", "",
             f"- Conversations : {s['n']} · avec clarification : {s['clarifications']} · plus de 2 questions : "
             f"{s['plus_de_2_questions']} · erreurs : {s['erreurs']}",
             f"- Coût total estimé : {s['cout_total_dollars']:.4f} $", "",
             "| N° | Question | Questions posées | Type final | Source | Attendu |", "|---|---|---:|---|---|---|"]
    for r in run["resultats"]:
        if "erreur" in r:
            lines.append(f"| {r['id']} | {r['question']} | – | erreur | – | {r['attendu']} |")
            continue
        lines.append(f"| {r['id']} | {r['question']} | {r['questions_posees']} | {r['type_final']} | "
                     f"{r['source_principale'] or '–'} | {r['attendu']} |")
    lines += ["", "## Conversations", ""]
    for r in run["resultats"]:
        lines += [f"### {r['id']}", "", f"Attendu : {r['attendu']}", ""]
        if "erreur" in r:
            lines += [f"**Usager :** {r['question']}", "", f"Erreur : {r['erreur']}", ""]
            continue
        lines += [f"**Usager :** {r['question']}", ""]
        for turn in r["tours"]:
            if turn["role"] == "usager":
                lines += ["**Usager choisit :** " + " ; ".join(turn["choix"]), ""]
            else:
                lines += [f"**Agent ({turn['kind']}) :**", "", "```text", turn["texte"].rstrip(), "```", ""]
        if r["avertissements"]:
            lines += ["Avertissements : " + " ; ".join(r["avertissements"]), ""]
        lines += ["Conforme : ______", ""]
    return "\n".join(lines) + "\n"


def write_conversations(run: dict[str, Any], directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    when = datetime.fromisoformat(run["meta"]["date"])
    base = free_base(directory, when.strftime("%Y-%m-%d_%H%M") + CONVERSATIONS_SUFFIX)
    json_path, md_path = base.with_suffix(".json"), base.with_suffix(".md")
    json_path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
    md_path.write_text(render_conversations_md(run), encoding="utf-8")
    return json_path, md_path
