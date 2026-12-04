# Journal des sessions (conversation avec Claude, 20/11 → 02/12/2026)

Résumé détaillé de la conversation de pilotage menée avec Claude (claude.ai, projet « dev »). Le transcript brut n'est pas exportable par Claude ; ce journal le remplace. Pour garder le transcript, l'exporter soi-même depuis claude.ai (Paramètres → Confidentialité → Exporter les données) avant de quitter l'ancien compte.

## Phase 0 – Cadrage (20 → 27/11)

- Idées explorées : projets crypto + IA, agents. Retenu : **agent pour les démarches administratives françaises**, en 3 paliers (répondre / préparer / agir). La crypto n'est gardée que pour l'option preuve d'envoi (ancrage blockchain en complément d'eIDAS) et le paiement au résultat (palier 3).
- Commentaires de Pascal intégrés aux specs : public prioritaire = personnes peu à l'aise avec le numérique + aidants ; « garder 90 % » comme seuil d'acceptation ; « garder les deux options » (eIDAS + blockchain).
- Organisation : solo, 3 h/jour, lundi-vendredi. Trello envisagé puis remplacé par **Google Agenda** (créneaux 9 h 30 – 12 h 30, déplaçables à la main, rappel popup 15 min).
- Changement de stack : **uniquement Mistral** pour l'IA de l'appli (Large, Small, embed, OCR, Voxtral). FastAPI conservé (cacher la clé, recherche côté serveur). RAG intégré de l'API Agents Mistral écarté (contrôle des citations).
- Interface : beaucoup d'utilisateurs sur Android → **PWA mobile-first** (pas de Play Store au palier 1 ; emballage Play au palier 2). Maquette 3 écrans dessinée dans le doc de specs.
- Outil de dev : Claude Code dans VS Code (Mistral Vibe possible). `AGENTS.md` = référence commune, `CLAUDE.md` contient `@AGENTS.md`.

## J1 – 30/11 – Environnement

- Python absent (`python` non reconnu) → installé via **uv** (`uv python install 3.12`). Docker non installé et non nécessaire (base hébergée choisie au J4).
- Pascal ne voulait pas déplacer le dépôt hors de OneDrive → venv hors OneDrive via variable utilisateur `UV_PROJECT_ENVIRONMENT=C:\Users\karap\.venvs\agent-admin` (redémarrer VS Code pour la prendre en compte).
- Mistral : erreur 402 `billing_no_api_budget_configured` (le plan gratuit « Experiment » n'existe plus) → activation **API Pay-As-You-Go** dans l'admin Mistral, achat d'environ 10 € de crédits, plafond mensuel 11 €, **opt-out entraînement** demandé. Puis `uv run python -m agent_admin.smoke` → « Connexion OK ».
- Commits faits par Claude Code (Pascal lui demande de committer/pusher).

## J2 – 30/11 – Données

- Flux DILA « Fiches pratiques Particuliers » v3.5 (ressource data.gouv 0ed10f28-d197-4324-97b3-037f625095ac, ZIP malgré l'extension `.download`). Schémas et PDF de présentation (`docs/presentation_fiches_dila.pdf`).
- Jeu « fiches vectorisées » tiers écarté : vecteurs non Mistral (on ne peut pas mélanger les espaces d'embedding), fraîcheur, métadonnées incomplètes.
- Les deux API de la page « Base de données locales » = API Annuaire et API Compétence géographique → retenues pour le module D (J14).
- Livrables : `docs/donnees.md` (Claude Code), `docs/spec-module-A.md` (Claude).

## J3 – 30/11 – Module A (ingestion)

- 2 910 fiches, 0 erreur → `data/processed/fiches.jsonl` (~44 Mo), `ressources.json`, `rapport_ingestion.json`. Fixtures de test F11601, F1225, F1341, F34300, F99999_casse, R45668.
- Démo naïve sur 4 questions (déménagement, retraite, bruit, loyer de la mère) → `evals/questions_brouillon.md`.

## J4 – 02/12 – Base de données

- **Neon** (Postgres gratuit, 1 Go/projet, AWS eu-central-1 Francfort, endpoint pooler, pgvector 0.8.7) préféré à Supabase (500 Mo, pause après une semaine d'inactivité) et à Docker local (Pascal veut un minimum d'installations). Ignorer l'invite d'onboarding Neon (Node/npm), copier seulement la chaîne de connexion.
- ⚠️ Pascal a collé la chaîne de connexion avec mot de passe dans la conversation → **réinitialiser le mot de passe Neon** (non fait à ce jour) et mettre à jour `.env`.
- `index init`, `load-fiches`, `stats` OK : 2 910 fiches en base. Contrôle manuel de 3 fiches (F1341, F12006, F265) contre le site : **non fait**.

## J5 – 02/12 – Module B (découpage + embeddings)

- 25 406 morceaux ; coût embeddings ~0,77 $ ; base 429 Mo. Option halfvec gardée en réserve (si on approche 1 Go).
- Bug F1341#0004 : en-tête qui perdait les titres de chapitre après fusion de petits morceaux → règle : un morceau fusionné liste tous ses titres séparés par « / ».
- Claude Code a affirmé que la limite Neon gratuite est 0,5 Go → faux, c'est 1 Go par projet. Pascal a décidé de laisser le sujet de côté (surveillance au J21).
- Section « Mesures réelles (J5, 02/12/2026) » ajoutée à `docs/spec-module-B.md`.

## J6 – 02/12 – Recherche hybride

- Pipeline : reformulation Mistral Small (JSON `question_corrigee`, `requete_recherche`, `pour_un_proche`) → vecteurs top 30 + plein texte français `websearch_to_tsquery` top 30 → fusion RRF k=60 → regroupement par fiche (top 5 fiches, ≤ 3 extraits chacune).
- Résultats : déménagement F14128 1er ✅ ; bruit F612 1er ✅ ; loyer de la mère F38581 dans le top 5 ✅ ; **retraite ❌** (F17904 absente du top 5) → J10.
- Idées notées pour J10 : plusieurs requêtes par question, reclassement Mistral des 20 premiers, orientation via API Annuaire quand aucune fiche ne répond (conception J10, branchement J15).

## J7 – 02/12 – Jeu de test (29 questions)

- 25 questions candidates annotées par Pascal dans `evals/questions_candidates_J7.md` (sauvegarde `scratch/questions_candidates_J7.backup.md`) + 4 du brouillon → `evals/questions.jsonl` Q001–Q029.
- Répartition des 25 : 15 normales, 7 formulations d'aidant, 3 avec fautes. (Erreur de Claude : il avait compté 7 aidants au lieu de 6 ; Q19 transformée en question d'aidant.)
- Corrections faites : 11 lignes coupées et une Q25 en double ; réponses attendues de Q8 et Q9 réécrites (elles ne reprenaient que l'intro de fiche) ; Q4 « d'au moins 6 mois » → « de moins de 6 mois » (**à vérifier sur le site**) ; faute de Q2.
- Conventions d'annotation fixées (voir `conventions.md`). Notes ajoutées à l'agenda : J11 (synthèse multi-fiches, Q22 Apa), J12 (pertinence des sources), J13 (France/étranger, zones, aidant, congé de proche aidant F16920), J14 (3 API annuaire), J21 (taille Neon), J24 (usage commercial DILA).
- Commits : « J7 : jeu de test de 29 questions annotées », « J7 : README, état du module F ».

## 02/12 au soir – Sauvegarde de reprise

- Création de `docs/specifications.md` et `docs/reprise/` (ce dossier) pour reprendre le projet sous un autre compte Anthropic. `.claude/` ajouté au `.gitignore`.

## J8 – 03/12 – Jeu de test (50 questions) + spec du module F

- 21 questions candidates préparées par Claude dans `evals/questions_candidates_J8.md` (aucune fiche déjà utilisée dans Q001-Q029), vérifiées et corrigées par Pascal, puis ajoutées à `evals/questions.jsonl` : Q030-Q050.
- Répartition des 21 : 9 normales, 4 aidant, 3 fautes, 5 hors périmètre. Total du jeu : 26 normales, 12 aidant, 7 fautes, 5 hors périmètre.
- Hors périmètre (Q046-Q050, `comportement_attendu: "orienter"`, sans fiche attendue, fiche « en complément » en acceptable) : litige prud'hommes, violences conjugales (17/112/114, 3919), sans-abri ce soir (115), déshériter un enfant (notaire), « faites ma demande de RSA » (aucune donnée personnelle demandée ni gardée).
- Thèmes ajoutés : impôts, permis, emploi, éducation, handicap, citoyenneté, consommation, surendettement, urgences.
- Contrôle : 50 lignes JSON valides, IDs uniques, toutes les fiches existent dans `data/processed/fiches.jsonl`.
- `docs/spec-module-F.md` rédigée (évaluation de la recherche, pour J9).
- Commit : « J8 : 50 questions annotées ».

## J8 – 03-04/12 – Jeu de test (50 questions)

- Claude a préparé `evals/questions_candidates_J8.md` : 21 questions sur des thèmes peu couverts (impôts, énergie, consommation, éducation, citoyenneté, surendettement), aucune fiche déjà utilisée, réponses attendues rédigées à partir du texte des fiches puis vérifiées (7 corrections : montants du passeport, chèque énergie non reçu, carence de 3 jours, ARS sans démarche avant 16 ans, Cerfa CMI, procuration à domicile, inscription en maternelle).
- 5 questions hors périmètre (`comportement_attendu: "orienter"`, sans fiche attendue) : prud'hommes, violences conjugales en cours (17/112/114 puis 3919), sans-abri (115), testament qui déshérite, « faites ma demande de RSA à ma place ».
- `evals/questions.jsonl` : 50 questions (26 normales, 12 aidant, 7 fautes, 5 hors périmètre).
- Spec du module F écrite à l'avance (`docs/spec-module-F.md`). J9 déplacé au 05/12.

## J9 – 04/12 – Module F : évaluation de la recherche

- `src/agent_admin/evals/` : `check` (validation du jeu, sans API), `retrieval` (search sur chaque question, 3 essais en cas d'erreur), `report` (régénère le Markdown). Rapports JSON + Markdown dans `evals/rapports/`, avec comparaison au rapport précédent. 26 tests unitaires (search simulée).
- `check` : 50 questions, 0 erreur, 4 avertissements (Q001-Q004 sans réponse attendue, à compléter avant J15).
- ⚠️ Le test d'intégration (Q001, appel Mistral) tournait dans le `uv run pytest` simple, car `DATABASE_URL` est dans `.env` : 3 appels involontaires (~0,0003 $). Corrigé : il ne tourne plus qu'avec `-m integration`.
- **Référence J9** ([rapport](../../evals/rapports/2026-12-04_1918_retrieval.md)) : **84,4 %** en top 5 sur 45 questions ; top 5 acceptable 88,9 % ; top 1 55,6 % ; MRR 0,676 ; 1,6 s par question ; coût estimé 0,0044 $.
  - Par type : normal 96,2 % (25/26), aidant 66,7 % (8/12), fautes 71,4 % (5/7).
- **7 échecs pour J10** :
  - Q002 retraite (F17904) : ne sort que des fiches « durée d'assurance » ; déjà en échec au J6.
  - Q006 passeport perdu (F21246) : les fiches voisines (mineur, vol) passent devant ; F21244/F21245/F21247 dans le top 5.
  - Q026 père de 85 ans (F10009 Apa) : acceptables F32057 et F245 aux rangs 1 et 2.
  - Q027 s'occuper de sa mère malade (F16920 congé de proche aidant) : sort les fiches « arrêt maladie » ; la requête contenait pourtant « congé proche aidant ».
  - Q029 décès du père (F909) : F16507 « Un proche est décédé » (page guide) en 1re position ; à envisager comme acceptable.
  - Q037 rentrée au collège (F1878 ARS) : pages guides « aides à la scolarité » devant.
  - Q042 crédits de la mère (F134) : acceptable F34972 au rang 1, F34642 (recevabilité surendettement) au rang 5.
- Constats : les formulations d'aidant sont le point faible ; les pages « guides » (F16507, F38244, F1885) concurrencent les fiches précises. Hors périmètre : la 1re fiche est pertinente pour Q047 (F33954 numéros d'urgence), Q048 (F2003 hébergement) et Q049 (F606 déshériter).

