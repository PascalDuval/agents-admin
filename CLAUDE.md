# Agent administratif – Palier 1

Agent conversationnel qui répond aux questions des particuliers sur les démarches administratives françaises, en citant systématiquement une fiche officielle de Service-Public.gouv.fr. Public prioritaire : personnes peu à l'aise avec le numérique et leurs aidants.

## Règles non négociables

- Chaque affirmation factuelle (montant, délai, pièce, condition) vient d'une fiche récupérée par la recherche. Jamais de connaissance « de mémoire » du modèle.
- Si aucune fiche pertinente n'est trouvée, l'agent le dit et oriente (France Services, organisme concerné).
- Aucune donnée personnelle n'est stockée de façon persistante au palier 1.
- L'agent informe, il ne donne pas de conseil juridique personnalisé.
- Mention obligatoire des données : « Service-Public.gouv.fr / DILA », URL de téléchargement, nom et date du fichier source.

## Stack

- Python 3.12, gestion des dépendances avec `uv`
- PostgreSQL 16 + pgvector, lancé via `docker compose`
- LLM : API Anthropic (clé dans `.env`, variable `ANTHROPIC_API_KEY`, jamais commitée)
- API web : FastAPI (à partir de la semaine 4)
- Tests : pytest

## Structure du dépôt

```
src/agent_admin/
  ingestion/   # module A : flux XML DILA -> JSONL normalisé -> table fiches
  index/       # module B : découpage, embeddings, recherche hybride
  agent/       # module C : orchestration LLM, format de réponse, citations
  tools/       # module D : outil Annuaire de l'administration
  web/         # module E : API FastAPI + page web accessible
evals/         # module F : jeu de questions (questions.jsonl) + scripts d'évaluation
tests/         # tests unitaires pytest
data/          # données téléchargées (ignoré par git)
docs/          # notes de conception
```

## Conventions

- Code et noms de variables en anglais ; textes affichés à l'utilisateur et docstrings en français.
- Fonctions typées (type hints), petites fonctions testables.
- Chaque module a ses tests dans `tests/<module>/`.
- Ne jamais modifier `evals/questions.jsonl` sans qu'on le demande explicitement : c'est la référence d'évaluation.
- Avant de terminer une tâche : `uv run pytest` doit passer.

## Commandes

```
docker compose up -d          # démarrer Postgres + pgvector
uv sync                       # installer les dépendances
uv run pytest                 # lancer les tests
```

## Méthode de travail

Les specs de chaque module sont fournies séparément (fichiers `docs/spec-module-X.md`). Lire la spec en entier avant de coder, proposer un plan court, puis implémenter étape par étape avec les tests.
