# Agent administratif – Palier 1

Agent conversationnel qui répond aux questions des particuliers sur les démarches administratives françaises, en citant systématiquement une fiche officielle de Service-Public.gouv.fr. Public prioritaire : personnes peu à l'aise avec le numérique et leurs aidants.

## Règles non négociables

- Chaque affirmation factuelle (montant, délai, pièce, condition) vient d'une fiche récupérée par la recherche. Jamais de connaissance « de mémoire » du modèle.
- Si aucune fiche pertinente n'est trouvée, l'agent le dit et oriente (France Services, organisme concerné).
- Aucune donnée personnelle n'est stockée de façon persistante au palier 1.
- L'agent informe, il ne donne pas de conseil juridique personnalisé.
- Mention obligatoire des données : « Service-Public.gouv.fr / DILA », URL de téléchargement, nom et date du fichier source.

## Stack (100 % Mistral pour l'IA)

- Python 3.12, gestion des dépendances avec `uv`
- PostgreSQL hébergé sur Neon (région UE, Francfort ; PostgreSQL 18 + extension `vector` 0.8.7), sans Docker
  - Connexion via `DATABASE_URL` dans `.env` (jamais commitée, jamais affichée en entier : utiliser `db.masked_url()`)
  - Accès Python : `psycopg` (v3) + `pgvector`, via `src/agent_admin/db.py`
  - Schéma : `src/agent_admin/index/schema.sql`
  - Taille actuelle : 452 Mo (J21, fiches du 08/12/2026), pour une limite de 1 Go (offre gratuite) ; `halfvec` : pas de migration sous 700 Mo (décision J21, gain estimé ≈ 150 Mo)
- Hébergement : **mise en ligne reportée** (J25, 15/12/2026) : Koyeb (choisi le 14/12) n'a plus d'offre gratuite
  pour un nouveau compte (paiement obligatoire, Pro 29 $/mois) ; Pascal cherche un hébergeur gratuit (UE, sans
  carte bancaire). Image prête : `Dockerfile` (voir « Mise en ligne ») ; contact public du service : dao-zest@proton.me
- IA : API Mistral via le SDK Python officiel `mistralai`
  - Génération des réponses : Mistral Medium (alias `mistral-medium-latest`, sans réflexion ; décision J11, `config.MODEL_ANSWER`) ; Mistral Large en réserve
  - Tâches simples (reformulation, classement hors périmètre) : Mistral Small (alias `mistral-small-latest`)
  - Embeddings : `mistral-embed` (vecteurs de 1024 dimensions, 8 000 tokens max en entrée)
  - Appels d'outils : function calling de l'API Mistral (chat completions)
  - Vérifier les identifiants exacts des modèles sur docs.mistral.ai avant de les figer dans `config.py`
- Clé API dans `.env`, variable `MISTRAL_API_KEY`, jamais commitée
- Compte Mistral, menu « Confidentialité » : entraînement sur les appels API **désactivé** (14/12/2026) ; **ne jamais
  activer les modèles Labs** (leurs données peuvent servir à l'entraînement malgré la désactivation)
- Aucun autre fournisseur d'IA (ni OpenAI, ni Anthropic, ni modèle d'embedding tiers)
- Outil Annuaire (module D) : `httpx` + `truststore` (certificats du système), API ouvertes geo.api.gouv.fr et api-lannuaire.service-public.gouv.fr, cache de 7 jours dans `data/cache/annuaire/`
- API web : FastAPI (à partir de la semaine 4), qui sert aussi l'interface
- Interface : PWA mobile d'abord (cible : téléphones Android avec Chrome), en HTML, CSS et JavaScript légers, sans framework lourd ; manifeste web + service worker pour l'installation et le hors-ligne
- Tests : pytest

## Structure du dépôt

```
src/agent_admin/
  config.py    # noms de modèles, paramètres, lecture du .env
  ingestion/   # module A : flux XML DILA -> JSONL normalisé -> table fiches
  index/       # module B : découpage, embeddings mistral-embed, recherche hybride
  agent/       # module C : orchestration Mistral, format de réponse, citations
  tools/       # module D : outil Annuaire de l'administration
  maj/         # mise à jour quotidienne des fiches (J21) : téléchargement, base, contrôle, alerte
  web/         # module E : API FastAPI
    static/    # PWA : index.html, app.js, app.css, manifest.webmanifest, sw.js, icons/ (J17-J19) ; pages légales (J24)
evals/         # module F : jeu de questions (questions.jsonl) + scripts d'évaluation
tests/         # tests unitaires pytest
data/          # données téléchargées (ignoré par git)
docs/          # notes de conception et specs des modules
```

## Conventions

- Code et noms de variables en anglais ; textes affichés à l'utilisateur et docstrings en français.
- Fonctions typées (type hints), petites fonctions testables.
- Les appels à l'API Mistral passent par un seul module client (`src/agent_admin/llm.py`) pour pouvoir les simuler dans les tests.
- Les tests unitaires n'appellent jamais l'API réelle (mocks) ; seuls les scripts de `evals/` le font.
- Chaque module a ses tests dans `tests/<module>/`.
- Ne jamais modifier `evals/questions.jsonl` sans qu'on le demande explicitement : c'est la référence d'évaluation.
  **Q001-Q050 sont figées** (empreinte dans `tests/evals/test_dataset.py`) ; les questions ajoutées portent un champ
  `lot` (`"J22"` pour Q051-Q122, `"J23"` pour Q123-Q200 ; absent = `"J7-J8"`) ; tout nouveau lot est déclaré dans `evals/dataset.LOTS`.
  Ajout seulement après relecture de Pascal (colonne « Pascal » = OK dans `evals/questions_candidates_Jn.md`).
- Avant de terminer une tâche : `uv run pytest` doit passer.
- Toute nouvelle ligne de commande (`__main__.py`) appelle `use_utf8_output()` (module `agent_admin.console`) en premier, pour que les accents s'affichent correctement.

## Règles d'interface (PWA)

- Trois écrans : accueil (tuiles de situations de vie + gros bouton micro + champ texte), réponse (phrase courte, étapes numérotées, « Écouter », « Plus de détails », source et date), checklist (cases à cocher, « Où aller ? », PDF, « Envoyer à quelqu'un »).
- Texte de 18 px minimum, zones tactiles de 48 px minimum, contrastes conformes au RGAA, jamais d'information portée par la seule couleur, deux niveaux de navigation au plus.
- Voix : Web Speech API du navigateur (reconnaissance et lecture) ; Voxtral seulement en secours.
- Partage : Web Share API (menu de partage natif Android), aucun envoi via un serveur tiers.
- Sans compte : historique et checklists stockés localement sur le téléphone (`localStorage`, J19), consultables hors connexion.
- Interrupteur « J'aide quelqu'un » qui adapte la formulation des réponses.
- Mention « vous parlez à une IA » et lien vers les conditions d'utilisation sur chaque écran.
- Page légère : viser un premier affichage rapide en 4G faible sur un téléphone d'entrée de gamme.
- En place (J17) : sans framework ni compilation, < 100 Ko ; texte de l'API inséré avec `textContent`, jamais
  `innerHTML` (test) ; aucun script ni style en ligne (CSP `default-src 'self'`), aucune ressource tierce.
- Flux : `fetch` + `ReadableStream` (pas d'`EventSource`), délai client 45 s ; `session` en mémoire JavaScript
  (jamais stockée) ; erreurs en français + « Réessayer », jamais de code technique.
- Saisie vocale sans envoi automatique : l'usager vérifie le texte, puis « Envoyer » ; lecture de `texte_a_lire`.
- Écran 3 (J18) : checklist, partage et PDF fabriqués dans le navigateur (aucune route serveur, aucun appel
  Mistral) ; « Ma checklist » seulement si la réponse a une étape ou une pièce ; texte partagé (`checklistText`)
  avec le titre de la fiche, **jamais la question posée**, < 1 000 caractères ; `navigator.share`, sinon copier /
  `sms:` / `mailto:` ; « Itinéraire » en `geo:lat,lon` (`position` de l'Annuaire = [lon, lat]) ; PDF par
  `window.print()` + `@media print` (sans bibliothèque) ; retour Android par `history.pushState` / `popstate`.
- Installation et hors-ligne (J19) : `manifest.webmanifest`, icônes dans `static/icons/` (générées par
  `scripts/icones.py`, Pillow jamais ajouté au projet) ; `sw.js` en réseau d'abord puis cache, `Cache-Control:
  no-cache` ; **les requêtes `/api/*` ne passent jamais par le cache** (test) ; changer `CACHE` (`v3`…) si la liste
  des fichiers change ; poids **à l'ouverture** (`index.html`, `app.css`, `app.js`, manifeste) < 100 Ko (≈ 80 Ko au J24) ; chaque autre
  page (pages légales) ≤ 6 Ko (décision de Pascal, J24 ; tests).
- Historique local (J19) : **sur le téléphone seulement** (`localStorage`, une clé `mes-demarches.historique.v1`,
  un seul endroit du code : `createHistory`), 10 réponses, 30 jours ; jamais l'identifiant de session, les
  clarifications ni les erreurs ; effacement par entrée ou total, confirmation dans la page (pas de `confirm()`) ;
  pas d'IndexedDB.
- Tests JS sans outil : `tests/web/test_app.html` (via `python -m http.server`) ; aperçu `tests/web/apercu.html` ;
  exemples de réponses dans `tests/fixtures/web/` (vraies réponses de l'API, jamais `evals/questions.jsonl`).

## API web (module E) : règles en place

- `web/app.py` (`create_app`, dépendances injectables : agent, sessions, limites, base), `web/sessions.py`,
  `web/limits.py`, `web/sse.py`, `web/demo.py` (démo sans Mistral sur les exemples de `tests/fixtures/web/`).
- L'agent tourne dans un thread (`run_in_threadpool`) ; `answer_question(on_progress=…)` signale la fin de la recherche.
- Sessions : en mémoire seulement (UUID4 créé par le serveur ; 30 min, 8 tours, 500 sessions) ; jamais sur disque.
- Journalisation : identifiant de requête, durée, type, fiches citées, coût estimé, code HTTP ; **jamais** la
  question, la réponse, la commune ni l'adresse IP ; en cas d'erreur, seulement le type de l'exception.
- Limites : 10 questions/min et 100/jour par IP (429) ; garde-fou `BUDGET_JOUR_DOLLARS` (réponse fixe sans Mistral).
- Les réponses sont du texte brut (aucun HTML) ; aucun secret dans `/api/health` ni dans les erreurs.
- Retours (J20, `web/retours.py`) : `POST /api/retour` (« Utile ? » ou signalement), table Neon `retours` sans
  colonne question / réponse / IP / session ; commentaire ≤ 300 caractères nettoyé (`clean_comment`) avant
  écriture ; 20 retours/jour par IP ; lecture : `uv run python -m agent_admin.web.retours`.
- Tests : `tests/web/` (TestClient, agent simulé, aucun appel réseau).
- Pages légales (J24) : `mentions-legales.html`, `conditions.html`, `donnees-personnelles.html`, `accessibilite.html`
  (liées depuis le pied de chaque écran, en pré-cache) ; sources et points à faire valider dans `docs/legal-J24.md`.
  **Service indépendant, non officiel** (dit sur chaque page et sous le pied de l'accueil) ; **jamais de Marianne ni
  de logo officiel** (test). Emplacements `[À COMPLÉTER : …]` interdits en production : `create_app` refuse de
  démarrer avec `ENV=production` s'il en reste (`check_production_pages`). Toute valeur écrite dans
  `donnees-personnelles.html` (30 min, 10/min, 100/jour, 12 mois, 30 jours) est vérifiée contre le code (test).
- `retours` conservés **12 mois** (`retours.RETENTION_MONTHS`) : purge chaque jour par `agent_admin.maj` (hors
  `--dry-run` ; échec = simple avertissement).

## Commandes

```
uv sync                                       # installer les dépendances
uv run pytest                                 # lancer les tests (intégration ignorée sans DATABASE_URL)
uv run pytest -m integration                  # seulement les tests sur la vraie base
uv run python -m agent_admin.ingestion        # flux DILA -> data/processed/fiches.jsonl
uv run python -m agent_admin.maj              # mise à jour quotidienne (télécharge, base, contrôle ; --dry-run gratuit, --e2e)
uv run python -m agent_admin.maj --taille     # taille Neon et gain estimé de halfvec
uv run python -m agent_admin.maj --nouvelle-reference  # recréer la référence de l'alerte après un changement du jeu de test (~0,03 $)
uv run python -m agent_admin.index init       # créer le schéma (relançable sans erreur)
uv run python -m agent_admin.index load-fiches  # charger les fiches en base (sans morceaux)
uv run python -m agent_admin.index build --dry-run  # découpage + coût estimé, sans API ni base
uv run python -m agent_admin.index build      # découper + vectoriser (incrémental ; --limit N pour un essai)
uv run python -m agent_admin.index stats      # fiches, morceaux, embeddings manquants, taille de la base
uv run python -m agent_admin.index search "question"  # reformulation + 5 fiches avec extraits et temps
uv run python -m agent_admin.evals check     # valider evals/questions.jsonl (sans API ni base)
uv run python -m agent_admin.evals retrieval # évaluer la recherche (payant, ~0,005 $) -> evals/rapports/
uv run python -m agent_admin.evals report <fichier.json>  # régénérer un rapport Markdown, sans API
uv run python -m agent_admin.evals answers --ids Q001,Q026 --label "…"  # réponses de l'agent (payant) -> evals/rapports/
uv run python -m agent_admin.agent "question"           # répondre à une question (réponse lisible, sources)
uv run python -m agent_admin.agent "question" --json    # objet complet ; --debug : fiches, contexte, coût ; --aidant
uv run python -m agent_admin.agent --conversation      # conversation sur plusieurs tours (historique en mémoire)
uv run python -m agent_admin.evals conversations --label "…"  # conversations scriptées (payant) -> evals/rapports/
uv run python -m agent_admin.tools.annuaire "69003" mairie    # guichets compétents pour une commune (API gratuites)
uv run python -m agent_admin.agent --commune "Nantua" "Où refaire ma carte d'identité ?"  # bloc « Où aller »
uv run python -m agent_admin.evals retrieval --options rerank,titre_ideal  # option titre_ideal (désactivée par défaut, J12)
uv run python -m agent_admin.evals retrieval --repetitions 3 --label "…"  # stabilité : 3 passages sans cache (payant, ~0,05 $)
uv run python -m agent_admin.evals e2e --no-cache --label "…"   # agent complet sur le jeu de test (payant, ~1 $ sur 200 questions)
uv run python -m agent_admin.web.demo          # PWA avec réponses d'exemple (gratuit, sans Mistral)
uv run python -m agent_admin.web.retours --depuis 01/12/2026  # avis et signalements des usagers (J20)
uv run uvicorn agent_admin.web.app:app --reload   # API web locale (http://127.0.0.1:8000/api/health) ; exemples curl dans le README
```

`build` sans `--dry-run` appelle l'API Mistral (payant) : faire d'abord `--dry-run` pour voir le coût. Les tests ne vectorisent jamais pour de vrai (`llm.embed` simulé) ; le test d'intégration de `tests/evals/` appelle l'API et ne tourne qu'avec `-m integration` ; le test d'intégration n'utilise que des fiches `ZTEST*`, supprimées à la fin.

Accents dans le terminal : chaque ligne de commande appelle `console.use_utf8_output()` au démarrage (sortie en UTF-8, même dans le terminal Windows).

## Agent (module C) : règles en place

- Prompt versionné dans `agent/prompts.py` (`PROMPT_VERSION`, C8 au J20) ; toute modification du prompt change la version et se mesure avec `evals answers` sur les 10 questions du J11.
- Les chiffres (montants, %, durées) de chaque élément sont vérifiés contre la fiche citée (`agent/verify.py`) ; les titres, URL et dates des sources viennent de la base, jamais du modèle.
- Mode aidant : la désignation de la personne aidée vient de la question (`agent/aidant.py`), pas du modèle.
- Clarification (J13) : au plus 2 questions dans toute la conversation, une seule fois ; choix courts + « Je ne sais pas » (ajouté par le code). Questions ambiguës de test dans `evals/questions_J13_clarification.md` ; depuis le J22, 5 questions ambiguës (Q051-Q055, « clarification attendue », fiche du cas le plus courant) sont aussi dans `questions.jsonl`.
- L'historique de conversation (`Tour`) reste en mémoire ; rien n'est écrit sur disque.
- Orientation (J15, `agent/orientation.py`, règles dans `docs/orientation.md`) : interlocuteurs humains, bandeau
  d'urgence par cas et avertissements fixes viennent du code, jamais du modèle ; aucune fiche → message fixe +
  France Services (Annuaire si la commune est connue, sinon simple proposition, pas de question obligatoire).
- Bandeaux d'urgence (`URGENCE_CAS` dans `agent/answer.py`) : urgence médicale (J23 : 15 / 112, situation **en
  cours** seulement : « ne respire plus », « fait un AVC »… ; rien pour « a fait un AVC », « arrêt maladie »),
  violences, sans-abri, suicide (J23 : « envie d'en finir », pas « en finir avec mes dettes »). Toute nouvelle
  expression est testée dans les deux sens (vrais cas et faux positifs, `tests/agent/test_orientation.py`).
- Reformulation (module B, `index/reformulate.py`) versionnée : `PROMPT_VERSION` (R3 au J23 : circonstances
  décisives gardées, mot courant + terme officiel) ; la version entre dans la clé du cache de reformulation et
  figure dans les rapports e2e. Changer le prompt = changer la version, puis `maj --nouvelle-reference`.
- Contexte : fiches n° 1 et 2 développées ; fiche « Comment faire si » lue dans l'ordre des étapes.
- Évaluation de référence de l'agent : `evals e2e --no-cache` (200 questions depuis le rattrapage du J23, scores par lot :
  90,5 %, J7-J8 98 %, hors périmètre 21/21 ; un chiffre repris de la question n'est pas « sans source ») ; stabilité de la recherche :
  `evals retrieval --repetitions 3`. Graine fixe `config.RANDOM_SEED` sur Mistral Small.

## Mise à jour des fiches (J21) : règles en place

- Une commande, `python -m agent_admin.maj` (`src/agent_admin/maj/`), réutilise ingestion et `index build`
  incrémental ; services extérieurs injectables (`Services`) : les tests n'appellent ni réseau, ni base, ni Mistral.
- **Plafond de coût** (`MAJ_PLAFOND_DOLLARS`, 0,30 $) : arrêt **avant** tout embedding au-delà ; `--force` seulement
  à la main. `--dry-run` ne touche pas à la base et ne paie rien.
- **Jamais de base cassée** : contrôles de l'archive avant d'écrire (illisibles < 1 %, ± 10 % de fiches) ;
  l'archive n'est notée traitée (`data/maj/etat.json`) qu'une fois la base à jour ; aucun dossier supprimé ni renommé
  (OneDrive) ; ancienne version dans `data/processed.prec/`.
- **Le jeu de test n'est jamais modifié automatiquement** : fiche attendue disparue → alerte, correction à la main.
- Alertes (code 2, fenêtre Windows via `scripts/maj_quotidienne.ps1`) : top 5 en baisse de plus de 2 points
  (`data/maj/reference.json`), bout en bout < 88 % (J23) ou hors périmètre incomplet (`--e2e`), Neon ≥ 850 Mo
  (avertissement à 700 Mo). Erreur technique : code 1. Rapports dans `data/maj/` (jamais écrasés).
- **Référence liée au jeu de test** (J22) : `reference.json` stocke le nombre de questions ; s'il change, aucune
  comparaison (alerte « jeu de test modifié : recréez la référence ») ; la recréer avec `maj --nouvelle-reference`
  (ancienne gardée dans `reference.prec.json`). Référence actuelle : 92,2 % sur 200 questions (14/12/2026, reformulation R3, rattrapage du J23).
- Message d'erreur sans chaîne de connexion (`safe_error`) ; `/api/health?complet=1` : `fiches_du`, `maj`.

## Mise en ligne (J25) : règles en place

- `Dockerfile` (python:3.12-slim, `uv sync --frozen --no-dev`, utilisateur non root, `ENV=production`) et
  `.dockerignore` (ni `.env`, ni `data/`, ni `evals/`, `docs/`, `tests/`) ; **un seul worker** (sessions, limites
  et budget en mémoire) ; uvicorn `--no-proxy-headers --no-access-log` ; écoute sur `$PORT` (8000 par défaut).
- **IP du visiteur : seulement par `client_ip`** (`web/limits.py`), pour `/api/chat` et `/api/retour` ; derrière
  un proxy (`TRUST_PROXY_HEADERS=1`) : la **dernière** entrée de `X-Forwarded-For` (celle ajoutée par le proxy) ;
  sinon l'adresse de la connexion. À revérifier dans la doc du nouvel hébergeur (en-tête, ajout ou remplacement).
- Rien d'indispensable dans `data/` en production : nom et date du fichier source lus dans Neon
  (`SourceMentions`, 1 h) ; état de la MAJ dans la table Neon `maj_etat` (écrite par `maj`, lue par
  `/api/health?complet=1`, repli sur `data/maj/etat.json`) ; version = `KOYEB_GIT_SHA` ou git.
- **Secrets** (`MISTRAL_API_KEY`, `DATABASE_URL`) seulement dans les secrets de l'hébergeur, collés par Pascal ;
  jamais dans le dépôt, l'image ou les journaux.
- PWA : « Le service démarre, quelques secondes… » après 8 s sans réponse (`WAKE_MS`) ; le délai de 45 s repart
  quand le serveur répond (démarrage mesuré : 24,5 s sur 0,1 vCPU). Pas de « ping » anti-veille.
- Construction locale : l'antivirus du PC (Avast) intercepte le HTTPS ; voir `docs/deploiement-J25.md` § 4.

## Outil Annuaire (module D) : règles en place

- Champs exacts des API dans `docs/donnees.md` (section « API Annuaire ») : ne pas les deviner ; fixtures dans `tests/fixtures/annuaire/`.
- Seule la commune est envoyée aux API ; la question n'est ni transmise ni journalisée. Les tests n'appellent jamais les API (fausses API sur les fixtures) ; le test réel est marqué `integration`.
- Le bloc « Où aller » (adresses, horaires) est construit par le code depuis l'Annuaire, jamais par le modèle ; le code pivot vient des données de la fiche (`pivots_locaux`, `pivots_aide`) ou d'une règle du code.
- Codes pivot réels : `france_travail` (pas `pole_emploi`), `sip`, `maison_handicapees`… (liste dans l'API de compétence).

## Méthode de travail

Les specs de chaque module sont fournies séparément (fichiers `docs/spec-module-X.md`). Lire la spec en entier avant de coder, proposer un plan court, puis implémenter étape par étape avec les tests.
