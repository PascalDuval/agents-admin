#!/usr/bin/env python
from agent_admin.console import use_utf8_output
use_utf8_output()

from agent_admin.evals.dataset import load_questions, load_fiche_titles
from agent_admin.evals.retrieval import run_retrieval
from agent_admin.evals.report import build_run, git_commit, write_run
from agent_admin.index.search import search
from pathlib import Path

def search_step3(q, k=5):
    return search(q, k=k, multi_queries=True, enable_rerank=True)

qs = load_questions(Path("evals/questions.jsonl"))[:50]
print("Etape 2+3 (multi-requetes + rerank)...\n")
results = run_retrieval(qs, search_fn=search_step3, k=5)

run = build_run(results, k=5, label="J10 step 2+3: multi-queries + rerank", commit=git_commit(),
                titles=load_fiche_titles(Path("data/processed/fiches.jsonl")))
json_p, md_p = write_run(run, Path("evals/rapports"))

g = run["metriques"]["global"]
print(f"\nTop 5: {g['top5_attendue']:.1f}%")
print(f"Rapport: {md_p}")
