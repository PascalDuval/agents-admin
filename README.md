# Agent administratif – Palier 1

Agent conversationnel qui répond aux questions des particuliers sur les démarches
administratives françaises, en citant les fiches officielles de Service-Public.gouv.fr.
Public prioritaire : personnes peu à l'aise avec le numérique et leurs aidants.

Voir [AGENTS.md](AGENTS.md) pour les règles, la stack, la structure et les conventions.

## État d'avancement

| Module | Rôle | État |
|---|---|---|
| A – `ingestion/` | Flux XML DILA → `fiches.jsonl` normalisé | ✅ fait (J3) |
| B – `index/` | Découpage, embeddings `mistral-embed`, recherche hybride | 🟡 base Neon + table `fiches` (J4) ; découpage et embeddings (J5), recherche (J6) à faire |
| C – `agent/` | Orchestration Mistral, format de réponse, citations | à faire |
| D – `tools/` | Outil Annuaire de l'administration | à faire |
| E – `web/` | API FastAPI + PWA | à faire |
| F – `evals/` | Jeu de questions et évaluation | brouillon |

## Installation

Prérequis : Python 3.12 et [uv](https://docs.astral.sh/uv/).

```
uv sync                                  # installer les dépendances
cp .env.example .env                     # puis renseigner MISTRAL_API_KEY et DATABASE_URL
uv run python -m agent_admin.smoke       # vérifier la connexion à l'API Mistral
uv run pytest                            # lancer les tests (sans appel à l'API)
uv run pytest -m integration             # seulement les tests sur la vraie base
```

Les tests d'intégration (marqueur `integration`) utilisent la base de `DATABASE_URL` ;
ils sont ignorés si la variable est absente.

Derrière un antivirus ou un proxy qui inspecte le trafic HTTPS, ajouter `--system-certs`
aux commandes `uv` (ou définir `UV_SYSTEM_CERTS=1`).

## Données : ingestion des fiches (module A)

```
uv run python -m agent_admin.ingestion                 # traite data/raw/fiches_particuliers.download
uv run python -m agent_admin.ingestion --zip <chemin>  # traite une autre archive
uv run python -m agent_admin.ingestion --download      # télécharge d'abord la dernière archive
```

Sorties dans `data/processed/` (non versionné, régénérable) :

- `fiches.jsonl` : une fiche par ligne (métadonnées, liens, corps en arbre de sections) ;
- `ressources.json` : services en ligne et formulaires, pour résoudre les liens ;
- `rapport_ingestion.json` : source, comptes par type, erreurs.

Relancer sans `--download` retraite la même archive locale. Pour obtenir les fiches
récentes, utiliser `--download` : les fiches changent en continu (environ 6 % modifiées
chaque mois).

## Base de données (module B)

PostgreSQL hébergé sur [Neon](https://neon.tech) (région UE, Francfort), avec l'extension
`vector` (pgvector). La chaîne de connexion est dans `.env` (`DATABASE_URL`) et n'est
jamais affichée en entier.

```
uv run python -m agent_admin.index init         # créer l'extension, les tables et les index (relançable)
uv run python -m agent_admin.index load-fiches  # charger data/processed/fiches.jsonl (insertion ou mise à jour par id)
uv run python -m agent_admin.index stats        # fiches par type + version de l'extension vector
```

État au 02/12/2026 : 2 910 fiches en base (1 497 fiches d'information, 1 376
questions-réponses, 22 « Comment faire si », 15 fiches avec liens externes),
extension `vector` 0.8.7. Schéma : [index/schema.sql](src/agent_admin/index/schema.sql).

## Documentation

- [docs/donnees.md](docs/donnees.md) : format du flux DILA, champs utiles, pièges, découpage recommandé, contrôle manuel
- [docs/spec-module-A.md](docs/spec-module-A.md) : spécification du module d'ingestion
- [docs/spec-module-B.md](docs/spec-module-B.md) : spécification du module B (base, découpage, embeddings, recherche)
- `docs/Spécifications – Agent administratif français` (.docx / .pdf) : spécifications générales
- `docs/Documentation-technique-API-Annuaire-de-l-administration.pdf` : API utilisée par le module D

## Source des données

Fiches pratiques : **Service-Public.gouv.fr / DILA**, flux « Fiches pratiques Particuliers »
(version 3.5), téléchargé depuis
[data.gouv.fr](https://www.data.gouv.fr/api/1/datasets/r/0ed10f28-d197-4324-97b3-037f625095ac),
sous [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence).
Le nom et la date de l'archive source sont conservés dans chaque fiche (`source`).
