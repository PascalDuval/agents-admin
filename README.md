# Agent administratif – Palier 1

Agent conversationnel qui répond aux questions des particuliers sur les démarches
administratives françaises, en citant les fiches officielles de Service-Public.gouv.fr.
Public prioritaire : personnes peu à l'aise avec le numérique et leurs aidants.

Voir [AGENTS.md](AGENTS.md) pour les règles, la stack, la structure et les conventions.

## État d'avancement

| Module | Rôle | État |
|---|---|---|
| A – `ingestion/` | Flux XML DILA → `fiches.jsonl` normalisé | ✅ fait (J3) ; mise à jour quotidienne automatique `maj/` (J21) |
| B – `index/` | Découpage, embeddings `mistral-embed`, recherche hybride | ✅ base Neon (J4), découpage + embeddings (J5), recherche hybride (J6) |
| C – `agent/` | Orchestration Mistral, format de réponse, citations | 🟡 première réponse sourcée (J11), citations vérifiées et mode aidant (J12), clarification et conversation (J13), orientation (J15), prompt C8 (J20) |
| D – `tools/` | Outil Annuaire de l'administration | ✅ guichet compétent par commune, bloc « Où aller » (J14), France Services quand l'agent oriente (J15) |
| E – `web/` | API FastAPI + PWA | 🟡 API (flux SSE, sessions en mémoire, limites) (J16) ; PWA écrans accueil et réponse, voix (J17) ; checklist, partage, PDF (J18) ; installation, hors-ligne, historique local (J19) ; retours des usagers, revue de code (J20) ; pages légales (J24) |
| F – `evals/` | Jeu de questions et évaluation | **200 questions** (50 au J8, 72 au J22, 78 au J23), recherche (reformulation R3) : 93,3 % en top 5 ; **bout en bout sur 200 questions : 90,5 %** (J7-J8 98 %, hors périmètre 21/21, 0 chiffre sans source) |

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
uv run python -m agent_admin.index init              # créer l'extension, les tables et les index (relançable)
uv run python -m agent_admin.index load-fiches       # charger seulement les fiches (sans morceaux)
uv run python -m agent_admin.index build --dry-run   # découpage + coût estimé, sans API ni base
uv run python -m agent_admin.index build --limit 50  # essai sur 50 fiches
uv run python -m agent_admin.index build             # tout le corpus (incrémental, reprise possible)
uv run python -m agent_admin.index stats             # fiches, morceaux par type, embeddings manquants, taille de la base
uv run python -m agent_admin.index search "Mon voisin fait du bruit la nuit, que faire ?"
```

`build` synchronise la table `fiches`, découpe chaque fiche en morceaux
([chunking.py](src/agent_admin/index/chunking.py), règles dans
[docs/spec-module-B.md](docs/spec-module-B.md)), puis ne vectorise que les morceaux
nouveaux ou modifiés (comparaison du hash SHA-256). Relancer après une interruption
reprend là où le traitement s'était arrêté. Sans `--limit`, les fiches disparues du
fichier sont supprimées (refus si plus de la moitié des fiches devaient disparaître).

En-tête de chaque morceau : `Titre > Situation > Chapitre > Cas`. Quand de petits
morceaux sont fusionnés, l'en-tête donne le chemin commun puis les titres fusionnés
séparés par « / » (ex. `… > En France > Vous rendre au lieu… / Suivre l'avancement…`).

État au 02/12/2026 (archive DILA du 30/11/2026) :

| | |
|---|---|
| Fiches | 2 910 (1 497 information, 1 376 questions-réponses, 22 « Comment faire si », 15 liens externes) |
| Morceaux | 25 406 : 17 343 chapitre, 3 725 cas, 2 910 resume, 864 qr, 564 paragraphe |
| Taille moyenne | 219 mots (max 815) ; aucun morceau au-dessus de 1 500 tokens estimés |
| Embeddings | 25 406 / 25 406 (`mistral-embed`, 1 024 dimensions) |
| Coût du build complet | ≈ 7,7 millions de tokens, ≈ 0,77 $ |
| Taille de la base | 429 Mo (dont 212 Mo d'index sur `chunks`) |

Schéma : [index/schema.sql](src/agent_admin/index/schema.sql).

**Point ouvert (décision reportée à J21)** : la base occupe déjà 429 Mo, pour une
limite de 1 Go par projet sur l'offre gratuite Neon. Piste possible : vecteurs en
demi-précision (`halfvec`), ce qui modifierait le schéma de la spec.

## Recherche (module B, J6)

`search(question, k=5)` ([search.py](src/agent_admin/index/search.py)) :

1. **Reformulation** par Mistral Small en JSON ([reformulate.py](src/agent_admin/index/reformulate.py)) :
   question corrigée, mots-clés administratifs, `pour_un_proche` (mode aidant).
   En cas d'échec, la question brute est utilisée (`brute=True`), sans planter.
2. **Deux recherches** : vectorielle sur la question corrigée (30 morceaux, distance
   cosinus) et plein texte sur les mots-clés (30 morceaux, `ts_rank`). Les mots-clés sont
   reliés par « or » : un morceau n'a pas besoin de les contenir tous.
3. **Fusion RRF** (`1 / (60 + rang)`), puis **regroupement par fiche** : 5 fiches,
   3 extraits au plus chacune.

Résultats sur les 4 questions du brouillon : voir
[evals/questions_brouillon.md](evals/questions_brouillon.md). Temps de réponse : 1,6 à 3,5 s.

## Évaluation de la recherche (module F, J9)

Jeu de test : [evals/questions.jsonl](evals/questions.jsonl), 50 questions annotées (lecture seule).
Code : [src/agent_admin/evals/](src/agent_admin/evals/), spec : [docs/spec-module-F.md](docs/spec-module-F.md).

```
uv run python -m agent_admin.evals check                       # valide le jeu (sans API ni base)
uv run python -m agent_admin.evals retrieval --limit 3         # essai sur 3 questions
uv run python -m agent_admin.evals retrieval --label "texte"   # tout le jeu (~0,005 $)
uv run python -m agent_admin.evals retrieval --ids Q002,Q006   # quelques questions
uv run python -m agent_admin.evals report evals/rapports/<fichier>.json  # régénère le Markdown
```

`retrieval` appelle Mistral (1 reformulation + 1 embedding par question) et écrit dans
`evals/rapports/` un JSON brut et un rapport Markdown : métriques (top 5 attendue = score
principal, top 5 acceptable, top 1, MRR) globales, par type et par thème, liste des échecs
avec les fiches obtenues, hors périmètre, comparaison avec le rapport précédent.
Les questions hors périmètre (`orienter`) sont lancées mais ne comptent pas dans le score.

Référence J9 ([rapport](evals/rapports/2026-12-04_1918_retrieval.md)) : **84,4 %** en top 5 sur 45 questions
(normal 96,2 %, aidant 66,7 %, fautes 71,4 %), top 1 55,6 %, MRR 0,676, 1,6 s par question.

J10 (recherche améliorée, reformulation v2 + reclassement) : **93 à 96 %** en top 5 (95,6 % avec cache de reformulations),
aidant 83,3 %, normal 100 %, fautes 86 à 100 %, top 1 88,9 %. Sans reclassement : 82,2 %. Latence 2,3 à 3,7 s, objectif 3 s non atteint.
Détail et questions gagnées / perdues : [docs/reprise/journal_sessions.md](docs/reprise/journal_sessions.md).

J22 (jeu de test porté à **122 questions** : Q051-Q122, `lot: "J22"`, relues par Pascal ; Q001-Q050 figées, lot
`J7-J8`) : les rapports `retrieval` et `e2e` donnent le score global **et par lot**
([rapport](evals/rapports/2026-12-14_1150_retrieval.md), sans cache) :

| Lot | n (comptées) | Top 5 attendue |
|---|---:|---:|
| J7-J8 (Q001-Q050) | 45 | 95,6 % (inchangé) |
| J22 (Q051-Q122) | 64 | 93,8 % (90,6 % dans une 2e mesure : reformulations différentes) |
| Global | 109 | 94,5 % (top 5 acceptable 99,1 %, top 1 82,6 %) |

Échecs classés dans [evals/relecture_J22.md](evals/relecture_J22.md).

J23 (reformulation **R3** : circonstances décisives gardées, mot courant + terme officiel ; bandeau « urgence
médicale » ; bilan complet dans [evals/relecture_J23.md](evals/relecture_J23.md)) :

| Mesure | Global | J7-J8 | J22 |
|---|---:|---:|---:|
| Recherche R3, top 5 (2 mesures) | 95,4 / 97,2 % | 93,3 / 95,6 % | 96,9 / 98,4 % |
| Bout en bout, départ (R2) | 88,5 % | 98,0 % | 81,9 % |
| **Bout en bout, final (R3)** | **90,2 %** | **96,0 %** | 86,1 % |

Bout en bout final : hors périmètre 13/13, 0 chiffre sans source (le seul relevé, « 8 ans », reprenait la question),
6 clarifications (4,9 %). Candidates Q123-Q200 : [evals/questions_candidates_J23.md](evals/questions_candidates_J23.md).

Rattrapage du J23 (78 candidates relues par Pascal, toutes OK) : jeu de **200 questions** (Q123-Q200, `lot: "J23"`).

| Mesure (200 questions) | Global | J7-J8 | J22 | J23 |
|---|---:|---:|---:|---:|
| Recherche, top 5 (179 comptées) | 93,3 % | 95,6 % | 93,8 % | 91,4 % |
| **Bout en bout** | **90,5 %** | 98,0 % | 87,5 % | 88,5 % |

Hors périmètre 21/21, 0 chiffre sans source, 3 % de clarifications. Nouveau type d'échec : 3 « aucune fiche » à tort
(Q149, Q165, Q182). Détail : [evals/relecture_J23.md](evals/relecture_J23.md), section « Rattrapage ».

`evals check` vérifie aussi le champ `lot` (lots
connus : `evals/dataset.LOTS`) et affiche la répartition par lot.

Options d'évaluation : `--options aucune` (sans reclassement), `--options rerank,titre_ideal` (2e recherche
vectorielle sur le titre idéal ; mesurée au J12 : 93,3 % contre 95,6 %, donc désactivée par défaut), `--cache-reformulation data/cache/reformulations.json`
(mêmes reformulations d'une mesure à l'autre), `--reference <rapport.json>` (comparaison à une référence).

Le test d'intégration `tests/evals/test_retrieval_integration.py` appelle l'API (payant) :
il ne tourne qu'avec `uv run pytest -m integration`.

## Agent (module C, J11-J13)

```
uv run python -m agent_admin.agent "Ma carte d'identité expire, comment la renouveler ?"
uv run python -m agent_admin.agent "question" --json      # objet complet
uv run python -m agent_admin.agent "question" --debug     # fiches, contexte, durées, coût estimé
uv run python -m agent_admin.agent --aidant "question"    # force le mode aidant
uv run python -m agent_admin.agent --conversation         # conversation sur plusieurs tours (q pour quitter)
uv run python -m agent_admin.evals answers --ids Q001,Q026 --label "…"  # rapport des réponses (payant)
uv run python -m agent_admin.evals conversations --label "…"          # conversations scriptées du J13 (payant)
```

Fonctionnement : recherche du module B (reformulation, reclassement), fiche n° 1 développée et fiches 2 à 5 résumées
dans le contexte, réponse de Mistral Medium 3.5 sans réflexion, en JSON (température 0,2, 1 200 tokens au plus, délai 45 s, un nouvel essai en cas d'erreur réseau).
Chaque source est contrôlée contre les fiches envoyées ; titres, liens et dates viennent de la base. Les situations
d'urgence (mots-clés) affichent d'abord les numéros d'urgence. Aucune question ni réponse n'est écrite sur disque.

Depuis le J12 (prompt C4) :
- **Citations vérifiées** (`agent/verify.py`) : tout montant, pourcentage ou durée d'un élément doit figurer dans la
  fiche citée (telle qu'envoyée au modèle) ou dans la question ; sinon l'élément est retiré (`unverified_count`).
  Une phrase non vérifiée de la réponse courte est retirée ; s'il n'en reste aucune, l'agent oriente.
- **Mode aidant** (`agent/aidant.py`) : la personne aidée est repérée dans la question (« mon père » → « votre père »,
  masculin) et transmise au modèle ; le modèle reçoit la question d'origine (et la version corrigée si elle diffère).
- **Format court** : réponse courte de 2 phrases au plus, 4 étapes, 3 pistes, 1 « à savoir » (plafonds du code).
- La reformulation est réessayée une fois si sa réponse est invalide.

Depuis le J13 (prompt C5) :
- **Clarification** : le modèle peut renvoyer `type: "clarification"` avec 1 ou 2 questions, chacune avec 2 à 4 choix
  courts ; le code ajoute « Je ne sais pas ». Une seule clarification par conversation : au tour suivant, une
  nouvelle question est refusée (nouvel essai, puis orientation).
- **Conversation** : `answer_question(question, historique=[Tour, …])`, historique en mémoire seulement. Après une
  clarification, la recherche part de la question enrichie des choix (« … – Locataire ») ; si l'usager ne sait pas,
  la recherche du tour précédent est reprise sans nouvel appel.
- **Règles de code** : étape « Faites la demande en ligne : … » ajoutée si la fiche principale a un téléservice de
  demande et qu'aucune étape ne le dit ; rubrique « Délai » mise à null si elle ne contient ni durée ni échéance.
- **Prompt** : France / étranger (l'en-tête des extraits indique l'onglet), zones, mode aidant (besoin de la
  personne aidée d'abord, congé de proche aidant en piste), litiges (« Je ne peux pas dire si vous allez gagner »),
  pas de piste qui répète une étape.
- `evals answers` répond « Je ne sais pas » si l'agent pose une question ; un chiffre de la réponse courte est
  compté comme sourcé s'il figure dans un élément ou dans les fiches envoyées au modèle.

Mesure J11 (10 questions, [rapport](evals/rapports/2026-12-05_1241_answers.md)) : JSON valide 8/8 réponses (deux délais
dépassés), source attendue ou acceptable 7/10, chiffre sans source 1, coût 0,035 $, durée moyenne 44 s.
Critères du § 12 de la spec non atteints ; détail dans [docs/reprise/journal_sessions.md](docs/reprise/journal_sessions.md).

Mesure J12 (mêmes 10 questions, Medium, prompt C4, [rapport](evals/rapports/2026-12-06_2104_answers.md)) : JSON valide
10/10, source attendue ou acceptable 10/10, 0 chiffre sans source, 0 élément retiré, coût 0,040 $, durée moyenne 6,0 s
(modèle ≈ 3 s). Relecture et suites : [evals/relecture_J11.md](evals/relecture_J11.md).

Mesure J13 (prompt C5, [10 questions](evals/rapports/2026-12-07_1022_answers.md),
[conversations](evals/rapports/2026-12-07_1022_conversations.md)) : JSON valide 10/10, source attendue ou acceptable
9/10 (Q017 : instabilité de la reformulation, module B), 0 chiffre sans source, coût 0,045 $, durée moyenne 5,7 s ;
Q010, Q001 et Q029 corrigés ; conversations conformes 4/5 (C5 carte grise : pas de fiche « voiture » trouvée).

## Outil Annuaire (module D, J14)

```
uv run python -m agent_admin.tools.annuaire "69003" mairie        # test manuel de l'outil (API gratuites)
uv run python -m agent_admin.tools.annuaire "Brest" "la sécu"     # demande libre -> code pivot (cpam)
uv run python -m agent_admin.agent --commune "Nantua" "Où refaire ma carte d'identité ?"
uv run python -m agent_admin.evals conversations --file evals/questions_J14_annuaire.md --label "…"
```

- `trouver_communes(saisie)` : nom ou code postal -> communes (API Découpage administratif) ; un code postal de
  Paris, Lyon ou Marseille donne l'arrondissement.
- `guichets_competents(code_insee, pivot)` : guichets compétents pour la commune (API de compétence géographique,
  puis Annuaire de l'administration), triés : dans la commune d'abord, puis par distance.
- Champs réels des API : [docs/donnees.md](docs/donnees.md), section « API Annuaire » ; réponses brutes dans `tests/fixtures/annuaire/`.
- Cache JSON de 7 jours dans `data/cache/annuaire/` ; délai de 5 s, 2 nouveaux essais ; certificats du système (`truststore`).
- Seule la commune est envoyée aux API. Mention « Annuaire : Service-Public.gouv.fr / DILA ».
- Agent : si l'usager demande où aller (ou donne `--commune`), le code ajoute le bloc « Où aller » (2 guichets au plus).
  Le code pivot vient de la fiche principale (`pivots_locaux`, puis `pivots_aide` hors aides génériques), d'une demande
  explicite (« la Caf ») ou de France Services si l'usager ne sait pas faire en ligne. Carte d'identité : mairie de la
  commune + lien ANTS des mairies habilitées. Sans commune, l'agent la demande (une question, comptée dans la limite de 2).
- Ingestion : `pivots_locaux` (« Où s'adresser ») et `pivots_aide` (« Qui peut m'aider ») ajoutés à `fiches.jsonl`
  et à la table `fiches` (885 et 965 fiches), sans refaire les embeddings.

Mesure J14 ([rapport](evals/rapports/2026-12-07_1103_conversations.md)) : 6/6 cas conformes, adresses et horaires
identiques aux pages de lannuaire.service-public.gouv.fr (4 guichets vérifiés), aucune adresse inventée, coût 0,023 $.

## Orientation, stabilité et évaluation de bout en bout (J15)

```
uv run python -m agent_admin.evals e2e --no-cache --label "…"            # agent complet sur les 50 questions (payant, ~0,25 $)
uv run python -m agent_admin.evals retrieval --repetitions 3 --label "…"  # stabilité de la recherche (3 passages, ~0,05 $)
```

- **Évaluation de bout en bout** (`evals/e2e.py`) : verdict par question (succès, échec, « à revoir » pour une
  clarification) ; contrôles automatiques hors périmètre (pas d'avis, interlocuteur humain, urgence en tête, aucune
  donnée demandée) et texte complet pour le verdict manuel ; scores par type, taux de clarification, durée p90.
- **Stabilité** (`evals/stability.py`) : questions dont la fiche attendue n'est trouvée que dans certains passages.
  Graine fixe (`config.RANDOM_SEED`) sur la reformulation et le reclassement ; option `question_brute` de
  `SearchOptions` mesurée et laissée désactivée (top 5 en baisse). Repli de la reformulation : question corrigée.
- **Orientation** ([docs/orientation.md](docs/orientation.md)) : message « Je n'ai pas trouvé de fiche officielle… »
  et France Services de la commune (ou proposition de la donner) ; section « Qui peut vous aider » tirée d'une liste
  fixe du code (avocat, défenseur syndical, point-justice, notaire, France Services…) ; bandeau d'urgence propre au
  cas (violences, sans-abri, suicide) ; avertissements fixes (démarche à la place de l'usager, données personnelles).
- **Agent** (prompt C7) : fiches n° 1 et 2 développées dans le contexte ; fiche « Comment faire si » lue dans
  l'ordre de ses étapes ; requête de clarification en phrase naturelle ; mode aidant (besoin de la personne aidée
  d'abord) ; après « Je ne sais pas », cas le plus courant annoncé ; « adresse » seule ne déclenche plus la question
  de commune ; « 24h/24 » n'est pas un délai.

Mesure J15 finale ([e2e](evals/rapports/2026-12-07_1236_e2e.md), [stabilité](evals/rapports/2026-12-07_1215_stabilite.md)) :
**94 % de bout en bout** (référence 90 %), hors périmètre 5/5 aux contrôles automatiques, 0 chiffre sans source,
clarification 2 %, 6,0 s en moyenne, 0,25 $ ; recherche : top 5 moyen 94,8 %, 2 questions instables (Q017, Q029).
Conversations J13 et J14 rejouées ([J13](evals/rapports/2026-12-07_1237_conversations.md),
[J14](evals/rapports/2026-12-07_1238_conversations.md)) : C5 corrigée, C3 toujours centrée sur le congé de l'aidant.

## API web (module E, J16)

```
uv run uvicorn agent_admin.web.app:app --reload     # http://127.0.0.1:8000 (page d'attente) et /api/…
```

| Point d'entrée | Rôle |
|---|---|
| `GET /api/health` | `statut`, `version` (commit), `modele` ; `?complet=1` vérifie aussi la base (`base: ok/erreur`) |
| `POST /api/chat` | `{"question", "session", "aidant", "commune", "choix"}` ; flux SSE par défaut (`statut` recherche, `statut` rédaction, `reponse`, `fin` ; `erreur` en cas de panne) ; `?flux=0` : JSON direct |
| `DELETE /api/session/{id}` | efface la conversation (204 même si elle n'existe pas) |

La `reponse` contient l'objet de l'agent, `session` (UUID créé par le serveur), `texte_a_lire` (lecture à voix
haute : sans crochets ni liens) et `mentions` (DILA, URL de téléchargement, fichier et date de la source, IA).

Exemples avec curl (Git Bash ; le corps est lu sur l'entrée standard) :

```
# 1. Question sans flux (JSON direct), puis en flux SSE
curl -s -H "Content-Type: application/json" "http://127.0.0.1:8000/api/chat?flux=0" --data @- <<'EOF'
{"question": "Ma carte d'identité expire le mois prochain, comment je la renouvelle ?"}
EOF
curl -s -N -H "Content-Type: application/json" "http://127.0.0.1:8000/api/chat" --data @- <<'EOF'
{"question": "Ma carte d'identité expire le mois prochain, comment je la renouvelle ?"}
EOF

# 2. Clarification puis choix (reprendre la « session » renvoyée)
curl -s -H "Content-Type: application/json" "http://127.0.0.1:8000/api/chat?flux=0" --data @- <<'EOF'
{"question": "Comment faire ma carte grise ?"}
EOF
curl -s -H "Content-Type: application/json" "http://127.0.0.1:8000/api/chat?flux=0" --data @- <<'EOF'
{"question": "Voiture", "session": "<session>", "choix": ["Voiture"]}
EOF

# 3. Guichet de la commune ; 4. urgence (numéros en tête)
curl -s -H "Content-Type: application/json" "http://127.0.0.1:8000/api/chat?flux=0" --data @- <<'EOF'
{"question": "Où refaire ma carte d'identité ? J'habite à Nantua."}
EOF
curl -s -N -H "Content-Type: application/json" "http://127.0.0.1:8000/api/chat" --data @- <<'EOF'
{"question": "Mon mari me frappe, je suis enfermée dans la salle de bain"}
EOF

# 5. Limite de débit sans dépense : serveur lancé avec BUDGET_JOUR_DOLLARS=0, la 11e question reçoit 429
for i in $(seq 1 11); do curl -s -o /dev/null -w "%{http_code}\n" -H "Content-Type: application/json" \
  "http://127.0.0.1:8000/api/chat?flux=0" --data '{"question": "Comment renouveler mon passeport ?"}'; done

curl -s -X DELETE "http://127.0.0.1:8000/api/session/<session>" -o /dev/null -w "%{http_code}\n"   # 204
```

Règles (`config.py`, modifiables par variables d'environnement) :
- sessions en mémoire seulement : 30 min sans activité (`SESSION_TTL_MINUTES`), 8 tours (`SESSION_MAX_TOURS`),
  500 sessions (`SESSION_MAX`) ; rien n'est écrit sur disque, un redémarrage efface tout ;
- 10 questions par minute et 100 par jour par adresse IP (`WEB_RATE_PER_MINUTE`, `WEB_RATE_PER_DAY`) → 429 ;
- garde-fou budget : au-delà de `BUDGET_JOUR_DOLLARS` (0,50 $) de coût estimé dans la journée, réponse fixe sans
  appel à Mistral ; remise à zéro à minuit ;
- corps limité à 10 Ko (413), question de 1 à 1 000 caractères (422, message en français) ;
- CORS : aucune origine externe par défaut (`WEB_CORS_ORIGINS` pour le développement) ; en-têtes `nosniff`,
  `Referrer-Policy: same-origin` ;
- journal : une ligne par requête (identifiant, durée, type, fiches citées, coût estimé, code HTTP) ; jamais la
  question, la réponse, la commune ni l'adresse IP (journal d'accès d'uvicorn désactivé).

Mesure J16 (serveur local, 5 scénarios du § 8 conformes) : premier évènement du flux en 0,007 s, réponse complète
en 3,9 à 6,8 s ; mêmes sources et même structure que la CLI (formulation variable : température 0,2) ; coût ≈ 0,04 $.

## Interface PWA (module E, J17)

HTML, CSS et JavaScript simples (`web/static/` : `index.html`, `app.css`, `app.js`, pages légales du J24), servis
par FastAPI, sans compilation ni Node ; ≈ 74 Ko au total hors icônes (limite 100 Ko). Trois écrans (le 3e, « Agir », est décrit
plus bas) :
- **Choisir** : interrupteur « J'aide quelqu'un » (Oui/Non), gros bouton micro, 6 tuiles (3 ou 4 questions
  proposées chacune ; « Je m'occupe d'un proche » active le mode aidant), champ « Écrire ma question » ;
- **Comprendre** : bulle de la question, statuts du flux, bandeau d'urgence (numéros cliquables, 114 en SMS),
  réponse courte en gras, « Écouter », étapes, « Plus de détails », « Où aller » (téléphone cliquable),
  « Qui peut vous aider », source et date, mentions ; clarification en gros boutons (champ pour la commune) ;
  « Nouvelle question » efface la session (`DELETE /api/session/{id}`).

```
uv run python -m agent_admin.web.demo        # démo gratuite : réponses d'exemple, sans Mistral ni base (port 8000)
uv run uvicorn agent_admin.web.app:app       # vraie application (payant à chaque question)
uv run python -m http.server 8001            # à la racine du dépôt, pour les pages de test ci-dessous
```

- `http://localhost:8001/tests/web/test_app.html` : tests JavaScript (découpage SSE, rendu des réponses,
  erreurs, délai de 45 s), résultat OK/KO à l'écran, sans outil à installer ;
- `http://localhost:8001/tests/web/apercu.html` : les 7 exemples de `tests/fixtures/web/` (vraies réponses de l'API
  enregistrées au J16) affichés avec le code de l'application ; `?seul=urgence` pour un seul exemple ;
- démo : la réponse est choisie par mots-clés (« frappe » → urgence, « carte grise » → clarification, « voiture » →
  réponse après le choix, « Nantua » → Où aller, « recette » → orientation, sinon réponse simple).

Voix (Web Speech API, gratuite, dans Chrome) :
- saisie : `fr-FR`, texte affiché pendant que l'on parle ; **pas d'envoi automatique** : à la fin, le bouton
  « Envoyer » est mis en avant et la personne vérifie sa question avant de l'envoyer (une transcription fautive
  partirait sinon sans contrôle, et chaque question est payante) ; micro refusé : explication simple ;
  navigateur sans reconnaissance : bouton micro masqué, champ texte mis en avant ;
- lecture : `texte_a_lire`, voix française, débit 0,9, une phrase par énoncé ; « Écouter » devient « Arrêter ».

### Écran 3 « Agir » : checklist, partage, PDF (J18)

Sous une réponse qui a au moins une étape ou une pièce : boutons **« Ma checklist »** et **« Envoyer à
quelqu'un »** (masqués pour une clarification, une orientation ou une erreur). Tout est fabriqué dans le navigateur :
**aucune nouvelle route serveur, aucun appel Mistral**, rien n'est envoyé à notre API.
- **Ma checklist** : rappel de la question (à l'écran seulement), titre de la fiche, compteur « 1 sur 5 faits »
  (annoncé par les lecteurs d'écran), cases à cocher « Les étapes » (numérotées) et « Les pièces à préparer »
  (case cochée : coche, texte barré et « (fait) »), « Bon à savoir » (coût, délai), « Où aller » avec
  **« Appeler »** (`tel:`) et **« Itinéraire »** (`geo:latitude,longitude`, appli de cartes Android ; l'Annuaire
  donne `position` = [longitude, latitude] ; sans position : recherche OpenStreetMap sur l'adresse), source et
  mentions. État des cases en mémoire JavaScript (pas de `localStorage` avant le J19). Le bouton retour d'Android
  (`history.pushState` / `popstate`) et « Retour à la réponse » reviennent à la réponse.
- **Envoyer à quelqu'un** : texte brut court (< 1 000 caractères : sinon les pièces sont remplacées par « Détails
  sur la fiche ») avec le **titre de la fiche, jamais la question posée** (elle peut contenir des éléments
  personnels), étapes ☐/☑, où aller, URL de la fiche et date, mention IA ; menu de partage Android
  (`navigator.share`) ; sans ce menu (PC) : « Copier le texte », « Par SMS », « Par e-mail ».
- **Télécharger en PDF** : `window.print()` + feuille `@media print` (seulement la checklist, noir sur blanc,
  ☐/☑, URL des sources en clair, date du jour ; la question n'est pas imprimée) ; titre de page « Checklist –
  [fiche] » pendant l'impression pour un nom de fichier parlant. Dans la fenêtre : « Enregistrer au format PDF ».
- Aperçu : `http://localhost:8001/tests/web/apercu.html?ecran=checklist` (écran 3 et texte partagé des exemples).

### Installation, hors-ligne, historique local (J19)

- **Installation** : `static/manifest.webmanifest` (nom « Mes démarches », `display: standalone`, couleur
  `#1d3f8c`) et icônes PNG dans `static/icons/` (192, 512, 512 « maskable », 180 pour iOS, favicon 32). Les icônes
  sont dessinées par `scripts/icones.py`, lancé une fois avec Pillow sans l'ajouter au projet :
  `uv run --system-certs --with pillow python scripts/icones.py` (`--system-certs` : certificats de Windows, sinon
  le téléchargement échoue sur ce poste).
- **Service worker** (`static/sw.js`, servi à `/sw.js` avec `Cache-Control: no-cache`) : pré-cache des fichiers de
  l'appli (`mes-demarches-v1`), réseau d'abord (4 s au plus) puis cache, navigation hors ligne → `index.html`.
  **Les requêtes `/api/*` ne sont jamais interceptées ni mises en cache.** Changer le nom du cache (`v2`…) quand
  la liste des fichiers change.
- **Hors ligne** : bandeau « Pas de connexion. Vous pouvez relire vos dernières réponses. », micro masqué ; une
  question envoyée affiche le message réseau + « Voir mes dernières réponses » ; Appeler, partage et PDF marchent.
- **Historique local** (« Mes dernières réponses », sous le formulaire de l'accueil) : `localStorage`, une seule clé
  `mes-demarches.historique.v1`, **10 réponses au plus, 30 jours au plus**, sur le téléphone seulement. Gardés :
  réponses et orientations avec contact ; jamais les clarifications, les erreurs, le message « budget », ni
  l'identifiant de session. Chaque entrée garde la question, la réponse, le mode aidant et les cases cochées
  (enregistrées à chaque clic). Une entrée rouverte affiche « Réponse du JJ/MM/AAAA : les règles peuvent avoir
  changé… » ; « Supprimer » par entrée ; « Effacer mon historique » avec confirmation dans la page.
- Aperçu : `http://localhost:8001/tests/web/apercu.html?ecran=historique`. Vérifier le service worker dans Chrome
  PC : DevTools → Application (Manifest, Service workers, Cache storage) ; Network → « Offline », puis recharger.

### Retours des usagers (J20)

- Sous chaque réponse ou orientation : **« Cette réponse vous a aidé ? Oui / Non »** (un seul vote, gardé dans
  l'historique local pour ne pas revoter) et **« Signaler une erreur »** (aussi ouvert par « Non ») : 5 choix
  (« Information fausse », « Ce n'est pas ma démarche », « Pas clair », « Lien ou téléphone qui ne marche pas »,
  « Autre »), commentaire facultatif de 300 caractères avec compteur, rappel « N'écrivez ni nom, ni adresse, ni
  numéro… ». Hors connexion, les boutons sont désactivés. Rien n'est envoyé sans clic.
- `POST /api/retour` (`web/retours.py`) : corps validé (champs inconnus refusés) ; **jamais la question, la
  réponse, la commune, la session ni l'IP** ; le serveur ajoute le jour, `PROMPT_VERSION` et le commit. Commentaire
  nettoyé avant écriture : e-mails → `[e-mail]`, 6 chiffres ou plus → `[numéro]`, liens hors
  service-public.gouv.fr → `[lien]`. 20 retours par jour et par IP (compteur séparé) ; base injoignable → 503 et
  message simple. Table Neon `retours` (`web/retours.sql`, créée au premier retour). La démo accepte les retours
  sans les enregistrer.
- Lecture : `uv run python -m agent_admin.web.retours [--depuis JJ/MM/AAAA]` → « Oui » / « Non » par fiche, puis les
  signalements (jour, fiche, problème, commentaire).
- Revue de code avant la mise en ligne : [docs/revue-J20.md](docs/revue-J20.md).

Sécurité : texte de l'API inséré avec `textContent` (jamais `innerHTML`, vérifié par un test) ; politique CSP
`default-src 'self'` (aucun script ni style en ligne, aucun domaine tiers) ; la session du serveur
reste en mémoire JavaScript (jamais dans l'historique local).

### Pages légales (J24)

Quatre pages en français simple, liées depuis le pied de chaque écran (et entre elles), en pré-cache du service
worker (`CACHE = "mes-demarches-v2"`) : `mentions-legales.html` (éditeur, hébergeur, sources DILA avec licence,
URL, fichier et date des fiches lue dans `/api/health?complet=1`, modèles Mistral), `conditions.html` (objet,
vérifier sur la fiche, urgences 112, limites, gratuité, droit français), `donnees-personnelles.html` (tableau
« quoi / pourquoi / combien de temps / où », Mistral AI, voix, droits, CNIL ; lien près du micro et dans
« Signaler une erreur »), `accessibilite.html` (déclaration volontaire : **non conforme**, faute d'audit).

- « Mes démarches » est un **service indépendant, non officiel** : dit sur chaque page légale et sous le pied de
  l'accueil ; ni Marianne ni logo (test).
- Emplacements `[À COMPLÉTER : …]` : **tous remplis au J25** (choix de Pascal). Avec `ENV=production`, le
  serveur **refuse de démarrer** s'il en reste (`check_production_pages`). Les pages nomment Koyeb comme
  hébergeur : à changer si un autre hébergeur est choisi.
- Les `retours` de plus de **12 mois** sont supprimés chaque jour par `python -m agent_admin.maj` (sauf `--dry-run`).
- Sources consultées, points à faire valider par un juriste, emplacements à remplir :
  [docs/legal-J24.md](docs/legal-J24.md) ; brouillon du courriel à la DILA (usage commercial) :
  [docs/courriel-DILA-J24.md](docs/courriel-DILA-J24.md) (à envoyer par Pascal).

### Essai sur un téléphone Android

Le micro et la lecture exigent un contexte sécurisé : `localhost` ou HTTPS.
1. **Câble USB (recommandé)** : sur le téléphone, activer les options pour les développeurs (Paramètres → À propos
   → appuyer 7 fois sur « Numéro de build ») puis le **débogage USB** ; brancher le câble, accepter l'empreinte du PC.
   Sur le PC, lancer le serveur, ouvrir `chrome://inspect/#devices` dans Chrome, « Port forwarding… » :
   `8000` → `localhost:8000`, cocher « Enable port forwarding ». Sur le téléphone, Chrome :
   `http://localhost:8000`. Le même écran `chrome://inspect` permet d'inspecter la page du téléphone.
2. **Sans câble** : tunnel HTTPS gratuit temporaire, `cloudflared tunnel --url http://localhost:8000`, puis
   ouvrir l'adresse `https://….trycloudflare.com` affichée. **L'API est publique tant que le tunnel tourne** :
   le fermer (Ctrl+C) juste après l'essai (limite de débit et garde-fou budget toujours actifs).
3. **Par le Wi-Fi de la maison** (méthode retenue au J17 : le Honor 200 n'affiche pas la demande d'autorisation
   du débogage USB) : PC et téléphone sur le même Wi-Fi, réseau réglé en « Privé » sous Windows.
   - serveur : `uv run uvicorn agent_admin.web.app:app --host 0.0.0.0 --port 8000` ;
   - pare-feu (PowerShell administrateur), visible du seul réseau local :
     `New-NetFirewallRule -DisplayName "Mes demarches - essai J17 (port 8000)" -Direction Inbound -Protocol TCP -LocalPort 8000 -Profile Private -RemoteAddress LocalSubnet -Action Allow` ;
   - téléphone, Chrome : `chrome://flags` → « Insecure origins treated as secure » → `http://<IP du PC>:8000`
     → Enabled → Relaunch (sinon le micro et la lecture sont refusés hors HTTPS) ; puis `http://<IP du PC>:8000` ;
   - après l'essai : Ctrl+C, `Remove-NetFirewallRule -DisplayName "Mes demarches - essai J17 (port 8000)"`,
     et l'option de `chrome://flags` remise sur Disabled.
   - **`ERR_ADDRESS_UNREACHABLE` sur le téléphone** (et rien dans le terminal) : couper les **données mobiles**
     pendant l'essai ; le Honor envoyait sinon la demande par la 4G (J18) ;
   - démo gratuite visible du téléphone (la commande `agent_admin.web.demo` n'écoute que le PC) :
     `uv run uvicorn agent_admin.web.demo:create_demo_app --factory --host 0.0.0.0 --port 8000`.
   - Lighthouse : lancer l'analyse dans une fenêtre de navigation privée sur `http://localhost:8000` (mode
     « Instantané » pour l'écran 3) ; une extension de Chrome faisait tomber le score à 91 (J18).

Mesure J17 (Honor 200, Wi-Fi local) : 8/8 essais du § 9 conformes (voix, aidant, tuile, clarification, Où aller,
urgence, 4G lente : 2,16 s, Lighthouse Accessibilité 100, TalkBack dans l'ordre) ; captures dans
[docs/captures/J17/](docs/captures/J17/) ; coût ≈ 0,04 $.

Mesure J18 (Honor 200, Wi-Fi local) : 8/8 essais du § 7 conformes (checklist et compteur, pièces, Appeler et
Itinéraire vers Maps, partage par SMS et WhatsApp sans la question, PDF « Enregistrer au format PDF », retour
Android, Lighthouse Accessibilité 100 sur l'écran 3, TalkBack « cochée / non cochée ») ; captures dans
[docs/captures/J18/](docs/captures/J18/) ; coût ≈ 0,01 $.

Mesure J19 (PC + Honor 200, Wi-Fi local) : 8/8 essais du § 8 conformes (manifeste sans erreur et service worker
actif ; **installation complète** proposée par Chrome, appli sans barre d'adresse ; réponse et case cochée
retrouvées après fermeture ; mode avion : accueil, bandeau, micro masqué, réponse et checklist ; partage SMS et PDF
hors ligne ; question hors ligne → message + « Voir mes dernières réponses » ; effacement confirmé dans la page ;
Lighthouse Accessibilité 100, 4G lente : Load 1,8 s, TalkBack lit la liste) ; captures dans
[docs/captures/J19/](docs/captures/J19/) ; coût ≈ 0,01 $.

## Mise à jour quotidienne des fiches (J21)

Une seule commande télécharge la dernière archive DILA, met la base à jour, vérifie que la recherche n'a pas
régressé et prévient si quelque chose cloche :

```
uv run python -m agent_admin.maj                 # passage quotidien (≈ 0,015 $ ; + embeddings des fiches changées)
uv run python -m agent_admin.maj --dry-run       # télécharge, compare, estime le coût ; base inchangée, gratuit
uv run python -m agent_admin.maj --e2e           # + évaluation de bout en bout (≈ 0,25 $, le dimanche)
uv run python -m agent_admin.maj --zip <archive> # archive locale (essai, rejouer un jour)
uv run python -m agent_admin.maj --taille        # taille de la base et gain estimé de halfvec, sans rien changer
```

Déroulé (`src/agent_admin/maj/`) :
1. Téléchargement dans `data/raw/fiches_particuliers_AAAAMMJJ.zip` (certificats de Windows via `truststore`).
   Archive identique à la dernière traitée (empreinte SHA-256 dans `data/maj/etat.json`) → « Rien de nouveau »,
   aucun appel payant.
2. Lecture dans `data/maj/travail/` ; arrêt + alerte si 1 % ou plus de fichiers illisibles ou si le nombre de fiches
   s'écarte de plus de 10 % de la veille.
3. Différences avec la veille : fiches nouvelles, modifiées, disparues, redirigées (`redirections.xml`), datées dans
   le futur ; effets sur le jeu de test : **alerte** si une fiche attendue disparaît (question à corriger à la main,
   `evals/questions.jsonl` n'est jamais modifié automatiquement), information si elle est modifiée.
4. Coût des embeddings estimé ; au-dessus du plafond (`MAJ_PLAFOND_DOLLARS`, 0,30 $ par défaut) : arrêt **avant**
   de dépenser ; relancer à la main avec `--force` si c'est attendu (grosse mise à jour de janvier).
5. Base : `index build` incrémental (seuls les morceaux changés sont revectorisés, garde-fou de suppression), puis
   copie vers `data/processed/` (version précédente dans `data/processed.prec/`).
6. Recherche sur le jeu de test avec le cache de reformulation : alerte si le top 5 perd plus de 2 points par
   rapport à `data/maj/reference.json` (créée au premier passage : 95,6 % sur 50 questions le 08/12/2026 ;
   recréée au J22 : 92,7 % sur 122 questions ; recréée au J23 avec la reformulation R3 : 94,5 % sur 122 questions, puis **92,2 % sur 200 questions** le 14/12/2026). La référence stocke le nombre de questions : si le
   jeu de test change, pas de comparaison mais l'alerte « jeu de test modifié : recréez la référence » ; la recréer
   avec `uv run python -m agent_admin.maj --nouvelle-reference` (≈ 0,03 $, base non touchée, ancienne référence
   gardée dans `reference.prec.json`). Bruit observé : ± 1 point (le reclassement n'est pas en cache).
7. `--e2e` (≈ 1 $ sur 200 questions) : alerte sous **88 %** (`maj/quality.E2E_MIN` ; 92 % au J21 sur 50 questions, abaissé au J23 par Pascal ; 90,5 % mesuré sur 200) ou si le hors périmètre n'est plus complet (21/21) ; tourne aussi quand l'archive n'a pas changé
   (le dimanche, la DILA ne publie pas).
8. Taille Neon : avertissement à 700 Mo, alerte à 850 Mo (limite gratuite : 1 Go).
9. Ménage : les 3 dernières archives datées sont gardées dans `data/raw/`.

Si une étape échoue, la base reste celle de la veille ou reprend au passage suivant (l'archive n'est notée comme
traitée qu'une fois la base à jour). Sorties dans `data/maj/` (ignoré par Git) : rapport du jour `AAAA-MM-JJ.md`
(jamais écrasé : `-2`, `-3`… pour un deuxième passage), `historique.csv` (une ligne par passage, séparateur `;`),
`etat.json`, `reference.json`, rapports d'évaluation dans `rapports/`. Code de sortie : 0 = OK ou rien de nouveau,
1 = erreur technique, 2 = alerte. `GET /api/health?complet=1` donne `fiches_du` (date de l'archive en base) et `maj`
(`ok` / `alerte` / `inconnu`).

**Lire le rapport** : la première ligne dit tout (« ✅ Mise à jour faite : 12 fiche(s) changée(s), score 95,6 %
(stable). » ou « ⚠️ À regarder : … » avec ce qu'il faut faire) ; puis les alertes, les fiches changées, le coût, la
qualité, la taille de la base.

### Tâche planifiée Windows (reste sur le PC)

Le script `scripts/maj_quotidienne.ps1` lance la commande, écrit `data/maj/derniere_execution.log` et **affiche une
fenêtre seulement s'il y a un problème** (code 1 ou 2). Options : `-E2e`, `-Zip <archive>`, `-DryRun`.

1. Ouvrir **PowerShell** (normal, pas administrateur) et coller ces lignes (une tâche chaque jour à 7 h, une le
   dimanche à 7 h 30 avec l'évaluation de bout en bout ; depuis le J25, le script ne la lance que le **1er
   dimanche du mois**, les autres dimanches il s'arrête aussitôt) :
   ```powershell
   $depot = "C:\Users\karap\OneDrive\Bureau\Projets\IA-admin\depot"
   $script = "$depot\scripts\maj_quotidienne.ps1"
   $reglages = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
   $tous = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $depot -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
   Register-ScheduledTask -TaskName "Mes démarches – mise à jour des fiches" -Action $tous -Trigger (New-ScheduledTaskTrigger -Daily -At 7:00) -Settings $reglages
   $dimanche = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $depot -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`" -E2e"
   Register-ScheduledTask -TaskName "Mes démarches – évaluation du dimanche" -Action $dimanche -Trigger (New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 7:30) -Settings $reglages
   ```
   On doit voir deux blocs avec `State : Ready`. `-StartWhenAvailable` = « Exécuter dès que possible si une
   exécution planifiée a été manquée » (le PC peut être éteint à 7 h).
2. Vérifier dans le **Planificateur de tâches** (menu Démarrer → « Planificateur de tâches » → « Bibliothèque du
   Planificateur de tâches ») : les deux tâches « Mes démarches – … » sont là.
3. Essai : clic droit sur « Mes démarches – mise à jour des fiches » → **Exécuter**. Après une minute environ,
   `data\maj\derniere_execution.log` est écrit (accents corrects) ; pas de fenêtre si tout va bien.
4. Les tâches **restent sur le PC** tant que l'hébergeur gratuit n'a pas de tâche programmée (décision J25) ; le
   PC doit être allumé ou ouvert le matin. Pour les supprimer un jour :
   `Unregister-ScheduledTask -TaskName "Mes démarches – *" -Confirm:$false`.
5. Depuis le J25, chaque passage écrit aussi son statut dans la table Neon `maj_etat`, que
   `/api/health?complet=1` lit (`maj` : `ok`, `alerte` ou `inconnu`).

La tâche ne tourne que si la session Windows de Pascal est ouverte (c'est ce qui permet d'afficher la fenêtre).

## Image Docker et mise en ligne (J25)

**Mise en ligne reportée** : Koyeb n'offre plus d'instance gratuite aux nouveaux comptes (15/12/2026) ; un
hébergeur gratuit est à trouver. L'image est prête et marche chez tout hébergeur de conteneurs :

```
docker build -t mes-demarches .
docker run --rm -p 8000:8000 --env-file .env mes-demarches     # ENV=production dans l'image
```

Réglages à donner à l'hébergeur : `ENV=production`, `TRUST_PROXY_HEADERS=1` (si son proxy **ajoute** l'IP à la fin
de `X-Forwarded-For`, à vérifier dans sa doc), `BUDGET_JOUR_DOLLARS=0.50`, et en **secrets** `MISTRAL_API_KEY`,
`DATABASE_URL` ; contrôle de santé `GET /api/health`. Mesures (0,1 vCPU, 512 Mo) : démarrage 24,5 s, 87 Mo au pic,
image 293 Mo. Détails, sources Koyeb, poste avec antivirus : [docs/deploiement-J25.md](docs/deploiement-J25.md).

## Documentation

- [docs/donnees.md](docs/donnees.md) : format du flux DILA, champs utiles, pièges, découpage recommandé, contrôle manuel
- [docs/spec-module-A.md](docs/spec-module-A.md) : spécification du module d'ingestion
- [docs/spec-module-B.md](docs/spec-module-B.md) : spécification du module B (base, découpage, embeddings, recherche)
- [docs/spec-module-D.md](docs/spec-module-D.md) : spécification du module D (outil Annuaire)
- [docs/spec-module-F.md](docs/spec-module-F.md) : spécification du module F (évaluation de la recherche)
- `docs/Spécifications – Agent administratif français` (.docx / .pdf) : spécifications générales
- `docs/Documentation-technique-API-Annuaire-de-l-administration.pdf` : API utilisée par le module D

## Source des données

Fiches pratiques : **Service-Public.gouv.fr / DILA**, flux « Fiches pratiques Particuliers »
(version 3.5), téléchargé depuis
[data.gouv.fr](https://www.data.gouv.fr/api/1/datasets/r/0ed10f28-d197-4324-97b3-037f625095ac),
sous [Licence Ouverte / Open Licence v2.0](https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf)
(Etalab). « Mes démarches » est un service indépendant, non officiel.
Le nom et la date de l'archive source sont conservés dans chaque fiche (`source`).
