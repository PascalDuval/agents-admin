# REPRISE DU PROJET – à lire en premier

Point d'entrée pour reprendre le projet « Agent administratif » (palier 1) dans une nouvelle conversation Claude, sous un autre compte Anthropic ou avec un autre assistant. État au **02/12/2026, fin de J7**.

## 1. Le projet en 5 lignes

Agent conversationnel qui répond aux questions des particuliers sur les démarches administratives françaises en citant les fiches officielles Service-Public.gouv.fr (DILA). Public prioritaire : personnes peu à l'aise avec le numérique et leurs aidants. Palier 1 = MVP « l'agent qui répond » : PWA mobile Android, aucune donnée personnelle conservée, IA 100 % Mistral. Porteur : Pascal, solo, 3 h par jour, Windows, VS Code + Claude Code. Budget : aucune dépense hors ~10 € de crédits Mistral (plafond 11 €/mois).

## 2. Où est quoi

| Fichier | Contenu |
|---|---|
| `AGENTS.md` (racine) | Règles du projet, stack, structure, conventions, commandes. Lu par Claude Code via `CLAUDE.md`. |
| `README.md` (racine) | Installation, commandes, tableau d'avancement des modules. |
| `docs/specifications.md` | Specs complètes des 3 paliers (copie locale du Claude Doc d'origine). |
| `docs/reprise/planning.md` | Les 30 séances J1-J30 : dates, contenu, livrables, statut, identifiants Google Agenda. |
| `docs/reprise/journal_sessions.md` | Historique détaillé : décisions, erreurs et correctifs, résultats, séance par séance. |
| `docs/reprise/conventions.md` | Règles d'annotation du jeu de test et comportements attendus de l'agent. |
| `docs/reprise/maquette_pwa.md` | Description des 3 écrans de la PWA. |
| `docs/donnees.md` | Analyse du flux XML DILA v3.5. |
| `docs/spec-module-A.md` | Spec ingestion (fait). |
| `docs/spec-module-B.md` | Spec découpage, embeddings, recherche (fait) + mesures réelles J5. |
| `docs/presentation_fiches_dila.pdf` | Documentation officielle du flux. |
| `docs/Documentation-technique-API-Annuaire-de-l-administration.pdf` | Doc officielle de l'API Annuaire (module D, J14). |
| `docs/mise-à-jour.md` | Commandes de mise à jour des fiches (`--download`, `--zip`) ; note locale non versionnée : la committer si on reprend depuis GitHub. |
| `evals/questions.jsonl` | Jeu de test : 29 questions annotées (Q001-Q029). |
| `evals/questions_brouillon.md`, `evals/questions_candidates_J7.md` | Sources du jeu de test, résultats de la démo J6. |

## 3. Avancement

| Module | État |
|---|---|
| A – ingestion (`src/agent_admin/ingestion/`) | ✅ 2 910 fiches, 0 erreur |
| B – index (`src/agent_admin/index/`) | ✅ Neon + pgvector, 25 406 morceaux embeddés, recherche hybride (RRF) avec reformulation Mistral Small. 3/4 questions démo réussies (échec : retraite, F17904) |
| F – évaluation (`evals/`) | 🟡 29 questions annotées ; script d'évaluation à écrire (J9) |
| C – agent | à faire (J11-J13) |
| D – outil Annuaire | à faire (J14) |
| E – API FastAPI + PWA | à faire (J16-J19) |

Prochaine séance : **J8 (03/12)** puis **J9 (04/12)**. Voir `docs/reprise/planning.md`.

## 4. Comptes et services (aucun secret ici)

| Service | Usage | Remarque |
|---|---|---|
| GitHub | Dépôt synchronisé avec `C:\Users\karap\OneDrive\Bureau\Projets\IA-admin\depot` | Compte de Pascal ; indépendant d'Anthropic |
| Mistral (console.mistral.ai) | `MISTRAL_API_KEY` | Pay-as-you-go, plafond 11 €/mois, opt-out entraînement |
| Neon (neon.tech) | `DATABASE_URL` (pooler, Francfort) | Gratuit, 1 Go ; base à 429 Mo. **Mot de passe à réinitialiser** (exposé dans une conversation) |
| Google Agenda (lacsaplavud@gmail.com) | Planning des séances « [Agent admin] Jn » | Le nouveau Claude doit y être connecté (connecteur Google Calendar) pour le tenir à jour |
| Anthropic / Claude | Pilotage (claude.ai) + Claude Code dans VS Code | Changer de compte : se reconnecter dans l'extension Claude Code ; rien d'autre ne dépend du compte |

Les secrets sont uniquement dans `.env` à la racine (jamais commité ; modèle : `.env.example`). Environnement Python hors OneDrive : variable utilisateur Windows `UV_PROJECT_ENVIRONMENT=C:\Users\karap\.venvs\agent-admin`.

## 5. Choses en suspens

- [ ] Réinitialiser le mot de passe Neon, mettre à jour `.env`.
- [ ] Vérifier à la main 3 fiches contre le site (F1341, F12006, F265) – reliquat J4.
- [ ] Q4 : confirmer « de moins de 6 mois » sur la fiche.
- [ ] Q21 : vérifier la règle AAH taux 50-79 % sur le site.
- [ ] Q23 : regarder le congé de solidarité familiale (fiche acceptable ?).
- [ ] `docs/Spécifications – Agent administratif français.docx` et `.pdf` sont des exports anciens (déjà commités) : `docs/specifications.md` fait désormais référence ; les supprimer ou les laisser comme archive.
- [ ] Contacter des testeurs (France Services, association, aidants) dès mi-décembre, à cause des fêtes.
- [ ] J24 : demander à donnees-dila@dila.gouv.fr si l'usage commercial des fiches est possible.

## 6. Comment reprendre avec un nouveau Claude

1. Exporter le transcript de l'ancienne conversation si on veut le garder (claude.ai → Paramètres → Confidentialité → Exporter les données), avant de fermer l'ancien compte.
2. Dans le nouveau compte claude.ai, créer un projet et y déposer `docs/REPRISE.md`, `docs/specifications.md` et les fichiers de `docs/reprise/` (ou relier le dossier `depot` via l'appli de bureau).
3. Connecter Google Agenda (et éventuellement GitHub).
4. Premier message conseillé :

> Je reprends un projet en cours. Lis docs/REPRISE.md puis docs/reprise/planning.md et docs/reprise/journal_sessions.md. Tu joues le même rôle que l'assistant précédent : tu me guides pas à pas (je travaille seul, 3 h par jour, sous Windows, avec Claude Code dans VS Code), tu écris les specs de modules que je donne à Claude Code, et tu tiens à jour mon Google Agenda (événements « [Agent admin] Jn ») et docs/specifications.md. Contraintes : IA uniquement Mistral, aucune dépense, jamais de secret dans les fichiers ou la conversation. On en est à J8.

5. Dans VS Code, Claude Code lit automatiquement `CLAUDE.md` → `AGENTS.md` ; rien à refaire côté code.

## 7. Modèles de demandes à Claude Code

- **Démarrer une séance** : « Lis AGENTS.md et docs/spec-module-X.md. Implémente la partie Jn. Écris les tests d'abord (API Mistral simulée), lance `uv run pytest`, puis montre-moi un résumé et les commandes à lancer. Ne commite pas avant que j'aie validé. »
- **Committer** : « Commite et pousse avec le message "Jn : <livrable>". Vérifie avant que .env, data/ et scratch/ ne sont pas inclus. »
- **Convertir des annotations** : « Convertis le tableau de evals/questions_candidates_Jn.md en lignes ajoutées à evals/questions.jsonl (même schéma que l'existant, numéros à la suite) et vérifie que chaque ID de fiche existe dans data/processed/fiches.jsonl. »
- **Mesurer** : « Lance `uv run python -m agent_admin.index stats` et donne la taille de la base, sans jamais afficher DATABASE_URL. »

## 8. Prochaines étapes immédiates

- **J8 (03/12)** – 21 questions de plus pour arriver à 50 : 16 normales (dont des formulations d'aidant et quelques fautes) + 5 hors périmètre (litige personnel, urgence, question juridique pointue) avec le comportement attendu « orienter ». Même format que `evals/questions_candidates_J7.md`, mêmes conventions (`docs/reprise/conventions.md`). Thèmes peu couverts à viser : impôts, transports/permis, justice, étrangers, éducation, handicap.
- **Avant J9** – écrire `docs/spec-module-F.md` : script `python -m agent_admin.evals` qui, pour chaque question non hors périmètre, appelle `search(question, k=5)` et vérifie si une fiche attendue ou acceptable est dans le top 5 ; rapport (taux global, taux par type normale/aidant/fautes, liste des échecs avec les 5 fiches obtenues) écrit dans `evals/rapports/AAAA-MM-JJ.md` ; coût estimé affiché ; aucun appel Mistral dans les tests unitaires.
- **J10** – améliorer la recherche à partir des échecs (cible 85 % top 5).
