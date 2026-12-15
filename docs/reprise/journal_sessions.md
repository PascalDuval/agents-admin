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
  - Q029 décès du père (F909) : F16507 « Un proche est décédé » (page guide) en 1re position. Décision de Pascal (04/12) : F16507 ajoutée aux fiches acceptables de Q029 ; le score principal (fiche attendue) ne change pas.
  - Q037 rentrée au collège (F1878 ARS) : pages guides « aides à la scolarité » devant.
  - Q042 crédits de la mère (F134) : acceptable F34972 au rang 1, F34642 (recevabilité surendettement) au rang 5.
- Constats : les formulations d'aidant sont le point faible ; les pages « guides » (F16507, F38244, F1885) concurrencent les fiches précises. Hors périmètre : la 1re fiche est pertinente pour Q047 (F33954 numéros d'urgence), Q048 (F2003 hébergement) et Q049 (F606 déshériter).

## J10 – 05/12 – Recherche améliorée (reformulation v2 + reclassement)

Référence J9 : 84,4 % top 5 ; normal 96,2 % ; aidant 66,7 % ; fautes 71,4 % ; top 1 55,6 %.

| Configuration | Top 5 | Aidant | Normal | Fautes | Top 1 | Latence | Gagnées / perdues vs J9 |
|---|---|---|---|---|---|---|---|
| Reformulation v2 (prompt nettoyé) | 84,4 % | 66,7 % | 96,2 % | 71,4 % | 57,8 % | 2,5 s | +Q026 / -Q017 |
| **+ reclassement** (mesure 1, rapport 1046) | 93,3 % | 83,3 % | 100 % | 85,7 % | 86,7 % | 3,2 s | +Q006 +Q026 +Q027 +Q037 / aucune |
| **+ reclassement** (mesure 2, rapport 1049) | 95,6 % | 83,3 % | 100 % | 100 % | 86,7 % | 4,0 s | +Q002 +Q006 +Q026 +Q027 +Q029 +Q037 / -Q017 |

Configuration retenue (défaut de `search()`) : reformulation v2 + reclassement Mistral Small sur les 20 premières fiches. Moyenne sur 2 mesures : 94,4 % top 5.

Objectifs du § 1 de la spec :
- Top 5 ≥ 90 % : atteint (93,3 et 95,6 %).
- Aidant ≥ 85 % : **non atteint** (83,3 %, soit 10 aidants sur 12).
- Aucune baisse sur les normales : atteint (100 %, contre 96,2 % en J9).
- Latence moyenne ≤ 3 s : **non atteint** (3,2 et 4,0 s).
- Coût ≤ 0,05 $ : à confirmer, voir ci-dessous.

Points à connaître avant de reprendre :
- **Fuite corrigée** : les mesures 0946 et 0950 (88,9 % top 5) ont été faites avec des exemples du prompt qui reprenaient mot pour mot Q002 et Q017. Ces chiffres ne valent pas. Les exemples ont été remplacés par des cas inventés, vérifiés contre le jeu.
- **Fuite corrigée** : le prompt du reclassement citait « Congé de proche aidant » (fiche attendue de Q027). Remplacé par la consigne du § 12 de la spec.
- Le reclassement recevait les 5 fiches finales au lieu des 20 premières : corrigé (test ajouté).
- Multi-requêtes (étape 2) : non retenue, code retiré avant commit. Régressions sur les aidants (75 %) ; la mesure 88,9 % n'était pas une amélioration.
- Q017 (mutuelle d'une personne âgée) : trouvée en J9, perdue depuis que son exemple a été retiré du prompt. À traiter au prochain cycle, sans recopier la question dans le prompt.
- Variance : Q002 et Q029 ne passent que dans la mesure 2, et Q017 n'est perdue que dans la mesure 2. Un écart de 2 points sur 45 questions reste dans le bruit.
- Le coût du rapport (0,0044 $) ne compte que la reformulation et l'embedding. Les appels de reclassement (1 par question, Mistral Small) ne sont pas inclus : à corriger dans `evals/report.py`.
- La latence moyenne passe de 2,5 s (étape 1 seule) à 3,2-4,0 s avec le reclassement.

Reprise du § 12 point 1 (05/12, après-midi) : fait.
- `--options` : objet `SearchOptions` (`rerank`, actif par défaut). `--options aucune` désactive tout ; une option inconnue est refusée. Les options sont notées dans le rapport.
- `--cache-reformulation FICHIER` : relit les reformulations déjà calculées et complète le fichier. La clé dépend de la question, du modèle et du prompt : toute modification du prompt invalide le cache. Les reformulations en échec ne sont pas enregistrées. Fichier conseillé : `data/cache/reformulations.json` (ignoré par git).
- Rappel@20 : la recherche renvoie 20 fiches, le top 5 reste calculé sur 5. Colonne « rappel@20 » dans les tableaux.
- `--reference RAPPORT.json` : comparaison avec la référence choisie (au lieu du rapport précédent), avec la liste des questions normales perdues (critère § 2 : aucune perte).
- Coût estimé : appels de reclassement compris ; arrondi à 6 décimales.
- Module `reformulation_cache.py` : testé (6 tests), commité.
- Tests : 147 réussis, 1 ignoré.

Mesures avec le même cache de reformulations (rapports 1103, 1105, 1108) :

| Mesure | Top 5 | Aidant | Normal | Fautes | Top 1 | Rappel@20 | Rang 1-3 | Latence | Coût |
|---|---|---|---|---|---|---|---|---|---|
| A : reclassement (construit le cache) | 95,6 % | 83,3 % | 100 % | 100 % | 88,9 % | 95,6 % | 42 | 3,7 s | 0,0162 $ |
| B : sans reclassement (même cache) | 82,2 % | 58,3 % | 96,2 % | 71,4 % | 60,0 % | 95,6 % | 34 | 1,1 s | 0,0002 $ |
| C : reclassement, répétition (même cache) | 95,6 % | 83,3 % | 100 % | 100 % | 88,9 % | 95,6 % | 43 | 2,3 s | 0,0120 $ |

Questions gagnées ou perdues par rapport à J9 (critère strict : fiche attendue dans le top 5) :
- A : gagnées Q002, Q006, Q026, Q027, Q037 ; aucune perdue. Normales : 100 % (J9 : 96,2 %).
- B : gagnée Q026 ; perdues Q017 et Q039 (aidants).
- C : mêmes questions que A.

Effet du reclassement, à reformulations identiques (A contre B) : +13,4 points en top 5 ; gagnées Q002, Q006, Q017, Q027, Q037, Q039 ; aucune perdue. A et C donnent exactement les mêmes résultats : les écarts entre les mesures 1046 et 1049 viennent probablement de la reformulation, pas du reclassement.

Restent en échec en A : Q029 (la fiche acceptable F16507 est en tête, la fiche attendue F909 n'est pas dans le top 5 ; décision § 9 de la spec toujours en attente) et Q042 (absente du top 20).

Ce qui reste :
- Objectif aidant ≥ 85 % : non atteint (83,3 %, 10 aidants sur 12).
- Objectif latence ≤ 3 s : non atteint avec reclassement (2,3 à 3,7 s selon les mesures).
- `aucune_pertinente` n'est toujours pas enregistré dans le rapport (spec § 7, pour J12 et J15).
- § 12 point 2 (RRF pondérée, mesures de `titre_ideal` et `besoin_aidant` seuls, prompt `situation_personne`) : non commencé.
- Étape 4 (poids du titre, sigles, morceaux vides) : en réserve, non prioritaire.

Fichiers : `docs/orientation.md` écrit (§ 10). Rapports 0941 à 1049 dans `evals/rapports/` ; les rapports 0941 à 0952 mesurent des configurations invalides (voir ci-dessus).



## J11 – 05/12 – Module C : première réponse sourcée

- Spec `docs/spec-module-C.md` commitée. Code : `src/agent_admin/agent/` (modèles, contexte, prompt C1, orchestration, affichage, CLI), `evals answers`, tests `tests/agent/` (33) et `tests/evals/test_answers.py` (6). 187 tests verts.
- `llm.chat` accepte un délai (`timeout`, en secondes) ; tarifs dans `config.py`.
- Tarifs : seul Mistral Large est vérifié sur mistral.ai/pricing (0,5 $ / 1,5 $ par million de tokens). Small et embedding non vérifiés. Les alias `mistral-large-latest` et `mistral-small-latest` ne figurent pas dans la documentation consultée (qui affiche Large 4 et Small 4) : à confirmer avant de figer les alias.
- Mesure sur les 10 questions du J11 (rapport `evals/rapports/2026-12-05_1241_answers.md`, coût 0,035 $) :

| Critère (§ 12 de la spec) | Objectif | Mesuré | Statut |
|---|---|---|---|
| JSON valide | ≥ 9/10 | 8/10 (2 délais dépassés) | non atteint |
| Source principale attendue ou acceptable | ≥ 8/10 | 7/10 | non atteint |
| Chiffres sans source | 0 | 1 (« 85 ans », repris de la question, Q026) | non atteint |
| Coût | < 0,10 $ | 0,035 $ | atteint |
| Q026 : piste principale + 2 ou 3 pistes | — | 2 pistes sourcées | atteint |

Détail :
- Q001 et Q005 : `ReadTimeout` à 30 s, deux fois de suite (Mistral Large a mis 20 à 60 s sur les autres questions). Le délai de la spec (30 s) est trop court pour la latence observée.
- Q017 : la reformulation a renvoyé des mots-clés vides ; la recherche est partie de la question brute et n'a pas trouvé la fiche attendue F10027 (complémentaire santé solidaire). Problème du module B (reformulation non déterministe), pas de l'agent.
- Les autres réponses citent la bonne fiche, avec les extraits. Chaque élément sourcé est affiché avec son identifiant de fiche.
- Contrôle des chiffres : la première version comptait le symbole « € » à chaque occurrence et les chiffres repris de la question. Corrigée (un chiffre compte seulement s'il n'apparaît dans aucun élément sourcé). Les valeurs du rapport 1241 ont été recalculées hors API avec ce contrôle ; le brut est conservé dans le JSON (`chiffres_bruts`).
- Latence : 44 s en moyenne, bien au-dessus de « quelques secondes » (spec § 7).
- Points à décider : (1) porter le délai de Mistral Large à 60-90 s, en écart avec la spec ; (2) accepter les chiffres repris de la question de l'usager (« 85 ans ») comme non sourcés ou non ; (3) traiter le cas Q017 au module B.

### Mesure C2 : trois modèles sur les 10 questions (05/12, après-midi)

Prompt C2 (3 à 5 étapes, 3 pistes au plus, 2 « à savoir » au plus, phrases de moins de 20 mots, pas d'extrait recopié), max_tokens 1 200, délai 45 s. Coût modèle calculé au tarif de Large (tarifs de Medium 3.5 et Small 4 non publiés : indicatif).

| Modèle | Réflexion | Durée modèle moyenne (max) | Tokens entrée / sortie | Coût modèle | JSON 1er coup | Source attendue ou acceptable | Chiffre sans source | Rapport |
|---|---|---|---|---|---|---|---|---|
| Large 4 (`mistral-large-4-0`) | low | – (0/10 : erreur) | – | – | 0/10 | 0/10 | – | `2026-12-05_1353_answers` |
| Medium 3.5 (`mistral-medium-3-5`) | none | 4,57 s (11,7 s, Q010) | 56 471 / 4 964 | 0,0357 $ | 10/10 | 9/10 | 1 (« 85 ans ») | `2026-12-05_1356_answers` |
| Small 4 (`mistral-small-2603`) | none | 3,48 s (5,1 s) | 60 650 / 6 088 | 0,0395 $ | 10/10 | 8/10 | 1 (« 85 ans ») | `2026-12-05_1358_answers` |

- **Large 4, erreur 400 (réflexion « low ») — à examiner plus tard.** Toutes les requêtes ont échoué. Diagnostic : avec `max_tokens = 1 200`, la réflexion consomme toute la limite, le texte renvoyé est vide ; au second essai, le message assistant vide provoquait l'erreur « Assistant message must have either content or tool_calls ». Le code ne réinjecte plus les réponses vides (test ajouté), mais Large ne répond pas sous 1 200 tokens. Reste à mesurer Large avec une limite plus haute, et à vérifier que `reasoning_effort = low` n'est pas la cause de l'erreur 400 elle-même.
- Sur Q005, Large a facturé 4 783 tokens de sortie pour un JSON de 1 858 caractères : environ 4 000 tokens de réflexion cachée.
- Choix retenu : **Medium 3.5 sans réflexion** comme modèle de réponse par défaut (`config.MODEL_ANSWER`, `config.ANSWER_REASONING_EFFORT = "none"`). Raisons : 10/10 JSON valides, meilleure source (9/10), moyenne de 4,6 s, aucune erreur de personne relevée à la lecture (Small 4 se trompe sur Q027, « votre père » au lieu de « votre mère »).
- Points ouverts : objectif « moins de 10 s pour le modèle » atteint en moyenne, dépassé une fois (Q010, 11,7 s) ; « 85 ans » compté comme chiffre sans source dans les trois ; Q029 : délai de 24 h à vérifier sur F16507 (absent de la réponse de Medium).

## J13 – 07/12 – Module C : clarification et conversation (prompt C5)

- Spec `docs/spec-module-C-J13.md` commitée en premier.
- Code :
  - `type: "clarification"` (1-2 questions, 2-4 choix + « Je ne sais pas » ajouté par le code, une seule clarification par conversation) ;
  - `Tour` et `answer_question(..., historique=...)`, historique en mémoire seulement ;
  - recherche enrichie des choix, ou reprise sans appel si l'usager ne sait pas ;
  - règle « faire la demande » (téléservice de la fiche principale) et règle « délai » (`verify.is_deadline`) ;
  - CLI `--conversation`, commande `evals conversations`, réponse « Je ne sais pas » automatique dans `evals answers`.
- Tests : 282 verts (`tests/agent/test_conversation.py`, `tests/evals/test_conversations.py`).
- Mesures : 2 passages sur les 10 questions et les conversations, plus C5 rejouée. Coût total de la séance ≈ 0,16 $ (dont 0,004 $ de recherches de diagnostic).
- Retenu (2e passage) : JSON 10/10, source 9/10 (Q017, module B), 0 chiffre sans source, conversations conformes 4/5. Détail et points ouverts : `evals/relecture_J11.md`, section « Résultats du J13 ».
- Le compteur « chiffres sans source » de `evals answers` compte désormais un chiffre comme sourcé s'il est dans un élément ou dans les fiches envoyées ; l'ancien compteur est conservé (`chiffres_hors_elements`).

## J14 – 07/12 – Module D : outil Annuaire (guichet compétent)

- Spec `docs/spec-module-D.md` commitée en premier. API interrogées avant de coder ; champs réels et constats notés dans `docs/donnees.md` (section « API Annuaire »), 14 réponses brutes dans `tests/fixtures/annuaire/`.
- Constats :
  - les champs `id_service_local`, `adresse`, `telephone` et `plage_ouverture` sont du JSON encodé en texte ;
  - un code postal de Lyon ne donne l'arrondissement qu'avec `type=arrondissement-municipal` ;
  - plusieurs guichets compétents par commune ;
  - les fiches carte d'identité n'ont pas de pivot dans « Où s'adresser » ;
  - le code de France Travail est `france_travail`.
- Choix validés : mairie + lien ANTS pour la carte d'identité ; deux listes `pivots_locaux` / `pivots_aide` ; tri des guichets (commune d'abord, puis distance), 2 au plus ; arrondissement si code postal.
- Code :
  - ingestion (`pivots_locaux`, `pivots_aide`, nouvelles colonnes, table rechargée sans embeddings) ;
  - `tools/annuaire.py` (communes, guichets, cache 7 j, horaires lisibles, demandes libres -> pivot, CLI) ;
  - `agent/ou_aller.py` (repérage de « où aller » et de la commune, choix du pivot, bloc construit par le code) ;
  - question de commune (texte libre, ou liste si plusieurs communes) ; option `--commune`.
- Certificats : Python refusait le TLS de ce poste (« UnknownIssuer ») ; l'outil utilise `truststore` (magasin Windows).
- Corrections faites pendant la mesure :
  - code postal suivi d'une virgule ou d'un point non repéré ;
  - F11616 (feuille de soins) n'a que le pivot `msa` : quand une fiche ne donne que le régime agricole, le guichet du régime général cité dans « Où s'adresser » est utilisé ;
  - description des téléphones gardée (« 0 969 32 52 52 : pour les étudiants »).
- Tests : 349 verts.
- Mesure : 6/6 cas conformes (`evals/rapports/2026-12-07_1103_conversations.md`) ; 4 guichets comparés aux pages de l'annuaire : adresses et horaires identiques. Coût de la séance ≈ 0,06 $ (Mistral ; API Annuaire gratuites).
- Point ouvert : la mairie de la commune n'est pas forcément habilitée pour les cartes d'identité (l'annuaire ne le dit pas) ; le lien ANTS est affiché.

## J15 – 07/12 – Orientation, stabilité de la recherche, évaluation de bout en bout

- Spec `docs/spec-J15.md` commitée en premier. Ordre suivi : e2e de référence (§ 2, arrêt pour validation), stabilité (§ 3), orientation (§ 4), reliquats (§ 5), mesure finale (§ 6).
- Module F : `evals e2e` (verdicts, contrôles hors périmètre, texte complet pour le verdict manuel) et `evals retrieval --repetitions N` (rapport `_stabilite`) ; les rapports d'une même minute ne s'écrasent plus.
- Stabilité : `question_brute` rejetée (91,8 %) ; graine fixe gardée, sans effet net ; repli de la reformulation sur la question corrigée.
- Orientation : `agent/orientation.py` (liste fixe d'interlocuteurs, message « aucune fiche », France Services par l'Annuaire, avertissements fixes) ; bandeau d'urgence par cas ; « 24h/24 » n'est pas un délai.
- Reliquats : Q007 corrigée ; contexte à 2 fiches développées et fiche « Comment faire si » lue dans l'ordre (Q029) ; requête de clarification en phrase naturelle (C5 corrigée) ; prompt C6 puis C7 (titres candidats retirés : 7 clarifications).
- Tests : 378 verts.
- Mesure finale : 94 % de bout en bout (référence 90 %), hors périmètre 5/5 (contrôles automatiques et verdicts de Pascal), 0 chiffre sans source ; stabilité non atteinte (2 instables, top 5 94,8 %). Bilan et points ouverts : `evals/relecture_J11.md`, « Bilan du J15 ».
- Coût de la séance ≈ 1,2 $ (dont ≈ 0,75 $ pour les trois passages e2e complets).

## J16 – 07/12 – Module E : API web (FastAPI, flux SSE, sessions en mémoire)

- Spec `docs/spec-J16.md` commitée en premier. Dépendances : `fastapi`, `uvicorn[standard]`.
- Code : `web/app.py` (health, chat en flux SSE ou JSON, suppression de session, page d'attente), `web/sessions.py` (mémoire, 30 min, 8 tours, 500 sessions), `web/limits.py` (10/min, 100/jour par IP, budget du jour), `web/sse.py` ; `answer_question(on_progress=…)` ; `render_speech` (texte à lire, sans crochets ni liens) ; réglages dans `config.py`.
- Confidentialité : journal sans question, réponse, commune ni IP ; journal d'accès d'uvicorn (qui contient l'IP) désactivé ; erreurs journalisées par leur type seulement (un test a montré qu'une trace d'exception pouvait contenir la question).
- Tests : 404 verts (`tests/web/`, 25 tests).
- Mesure (serveur local, curl) : 5 scénarios du § 8 conformes ; premier évènement en 0,007 s, réponse complète 3,9 à 6,8 s ; sources et structure identiques à la CLI, formulation variable (température 0,2). Scénario 5 joué avec `BUDGET_JOUR_DOLLARS=0` : la limite de débit est vérifiée sans dépense. Coût ≈ 0,04 $.

## J17 – 07/12 – PWA : écrans accueil et réponse, voix

- Spec `docs/spec-J17.md` commitée en premier. Affichage développé d'abord sur des exemples JSON, sans Mistral.
- Code : `web/static/` (`index.html`, `app.css`, `app.js`, `conditions.html` provisoire), ≈ 40 Ko ; `web/demo.py`
  (PWA servie avec les réponses d'exemple) ; en-tête CSP et types MIME fixés (registre Windows) dans `web/app.py`.
- Exemples : `tests/fixtures/web/` (7 réponses réelles enregistrées pendant la mesure du J16, session anonymisée).
- Voix : pas d'envoi automatique après la dictée (l'usager vérifie, puis « Envoyer ») ; lecture débit 0,9.
- Tests : pytest vert (`tests/web/test_pwa.py`) ; 54 tests JavaScript OK (`tests/web/test_app.html`, lancés dans
  Chrome sans interface) ; Node absent du poste, non imposé.
- Essai sur Android (Honor 200) : le câble USB échoue (le téléphone n'affiche jamais la demande d'autorisation du
  débogage) ; méthode retenue : Wi-Fi local (serveur `--host 0.0.0.0`, règle de pare-feu limitée au réseau privé,
  option Chrome « Insecure origins treated as secure ») ; documentée dans le README.
- Mesure (§ 9, téléphone de Pascal) : 8/8 conformes, captures dans `docs/captures/J17/` :
  1. voix : dictée exacte, réponse F21089 en 8,6 s, lecture en voix française ;
  2. aidant (Q026) : « Votre père peut demander l'Apa… », F10009 ;
  3. tuile « Mes papiers » → « J'ai perdu mon passeport » → F21246 ;
  4. carte grise → clarification en boutons → « Voiture » → F1050 ;
  5. Nantua → bloc « Où aller », téléphone cliquable (composeur ouvert) ;
  6. Q047 → bandeau d'urgence en tête, 17 ouvre le composeur, 114 ouvre les SMS ;
  7. 4G lente (Chrome PC) : Load 2,16 s (< 3 s) ; la page pèse 39 Ko, les 939 Ko affichés venaient des extensions ;
  8. Lighthouse Accessibilité 100/100 ; TalkBack lit la réponse dans l'ordre.
- Réponses en 5,2 à 8,6 s ; journal du serveur sans question ni IP. Coût de la séance ≈ 0,04 $ (9 requêtes).
- Points ouverts (texte de l'agent, pas l'interface) : en mode aidant, « selon votre département » au lieu de
  « son département » ; passeport perdu : la réponse courte dit « en mairie ou en commissariat », l'étape 1
  « en même temps que votre demande » (à vérifier sur F21246) ; pas de favicon (404, icônes prévues au J19).

## J18 – 08/12 – PWA : checklist (écran 3), « Envoyer à quelqu'un », PDF

- Spec `docs/spec-J18.md` commitée en premier (avec `planning.md` et `REPRISE.md`). Séance menée sous le nouveau
  compte Claude.
- Code (`web/static/`, ≈ 57 Ko au total) : écran 3 « Ma checklist » (cases à cocher, compteur `aria-live`,
  « Bon à savoir », « Où aller » avec « Appeler » et « Itinéraire », source et mentions) ; « Envoyer à quelqu'un »
  sur les écrans 2 et 3 (`navigator.share`, repli copier / SMS / e-mail) ; « Télécharger en PDF » par
  `window.print()` + `@media print` ; retour Android par `history.pushState` / `popstate`. Aucune route serveur,
  aucun appel Mistral, CSP inchangée, aucune dépendance nouvelle.
- Choix : le texte partagé ne contient jamais la question (seulement le titre de la fiche) ; la question n'est pas
  non plus imprimée dans le PDF (rappel à l'écran seulement) ; étiquette du lien `geo:` avec parenthèses encodées
  (%28/%29) pour ne pas casser le format `q=lat,lon(nom)`.
- Tests : pytest vert (430 réussis, 2 ignorés ; 3 nouveaux dans `tests/web/test_pwa.py`) ; 90 tests JavaScript OK
  (36 nouveaux) dans Chrome sans fenêtre ; aperçu `tests/web/apercu.html?ecran=checklist` ; impression vérifiée
  en PDF dans Chrome sans fenêtre (☐/☑, URL des sources, date du jour).
- Essai sur Android : trois obstacles avant le premier affichage : règle de pare-feu retirée (recréée) ;
  `agent_admin.web.demo` n'écoute que 127.0.0.1 (démo lancée par `uvicorn … create_demo_app --factory --host
  0.0.0.0`) ; `ERR_ADDRESS_UNREACHABLE` sur le Honor, le PC ne recevant rien : le téléphone passait par la 4G,
  résolu en **coupant les données mobiles**. Documenté dans le README (méthode 3).
- Mesure (§ 7, téléphone de Pascal) : 8/8 conformes, captures dans `docs/captures/J18/` :
  1. checklist carte d'identité : case cochée → texte barré + « (fait) », rien de coupé à droite ;
  2. carte grise → « Voiture » : « Les pièces à préparer », « Bon à savoir », « Où s'adresser » sans bouton ;
  3. Nantua : « Appeler » ouvre le composeur (04 74 75 20 55), « Itinéraire » ouvre Maps sur la mairie ;
  4. SMS à soi-même : texte lisible, accents, ☑/☐ selon les cases, sans la question ;
  5. vraie appli (F21089, 3 étapes) : partage WhatsApp lisible (aperçu de la fiche ajouté par WhatsApp) ;
  6. vraie appli : `window.print()` marche sur Chrome Android, aperçu « Enregistrer au format PDF » sur 1 page,
     ☑ pour la case cochée, URL de la fiche en clair ; titre « Ma checklist » ensuite masqué à l'impression
     (doublon avec l'en-tête) ;
  7. retour Android → réponse, case 1 toujours cochée en revenant ;
  8. Lighthouse Accessibilité 91 → 100 : les 2 défauts venaient d'une extension ChatGPT de Chrome (bouton sans nom,
     tabindex > 0) ; mesure refaite en navigation privée sur `localhost` ; TalkBack annonce « cochée / non cochée ».
- Coût de la séance ≈ 0,01 $ (1 question sur la vraie appli).

## J19 – 08/12 – PWA : installation, service worker, hors-ligne, historique local

- Spec `docs/spec-J19.md` commitée en premier (avec `planning.md` et `REPRISE.md`).
- Code : `manifest.webmanifest`, icônes `static/icons/` (192, 512, 512 maskable, 180, favicon 32 : document blanc
  coché sur fond bleu, sans texte ni logo) dessinées par `scripts/icones.py` ; `sw.js` (pré-cache
  `mes-demarches-v1`, réseau d'abord 4 s puis cache, `/api/*` jamais intercepté) ; `Cache-Control: no-cache` sur
  `/sw.js` (vraie appli et démo, `add_cache_headers` dans `web/app.py`) ; type MIME PNG fixé ; bandeau hors-ligne,
  micro masqué hors connexion ; historique local (`createHistory` : une clé `localStorage`, 10 réponses, 30 jours,
  sans session, cases enregistrées à chaque clic), liste « Mes dernières réponses », bandeau « Réponse du … »,
  suppression par entrée et « Effacer mon historique » avec confirmation dans la page ; conditions mises à jour.
  CSP inchangée (`default-src 'self'` couvre déjà manifeste et service worker).
- Choix : une orientation n'est gardée que si elle a un contact ou un guichet (le message « budget atteint » n'est
  pas gardé) ; la liste montre le titre de la fiche, jamais la question (téléphone partagé).
- Poste : `uv run --with pillow` échouait sur un certificat (`invalid peer certificate: UnknownIssuer`, analyse
  HTTPS de l'antivirus) ; résolu par `--system-certs`.
- Tests : pytest vert (441 réussis, 2 ignorés ; 11 nouveaux) ; 118 tests JavaScript OK (28 nouveaux) ; aperçu
  `tests/web/apercu.html?ecran=historique`. Poids 74 Ko hors icônes (33 Ko d'icônes).
- Mesure (§ 8, PC et téléphone de Pascal) : 8/8 conformes, captures dans `docs/captures/J19/` :
  1. DevTools → Application : manifeste lu (2 avertissements non bloquants : captures d'écran facultatives pour une
     fenêtre d'installation plus riche, à voir au J25) ; service worker « activated and is running » ;
  2. Chrome Android propose **« Installer l'application »** (installation complète, pas un raccourci) même en
     `http://` grâce à l'option `chrome://flags` ; l'appli s'ouvre sans barre d'adresse ;
  3. vraie appli (F21089) : case 1 cochée, appli fermée puis rouverte → « 1 sur 3 faits », bandeau « Réponse du
     08/12/2026… », case toujours cochée (Chrome et l'appli installée partagent l'historique) ;
  4. mode avion : accueil affiché, bandeau « Pas de connexion », micro masqué, réponse et checklist rouvertes ;
  5. mode avion : SMS préparé, PDF enregistré ;
  6. mode avion : question → « Pas de connexion internet… » + « Voir mes dernières réponses » → retour à la liste ;
  7. « Effacer mon historique » → confirmation dans la page → liste vide, toujours vide après réouverture ;
  8. Lighthouse Accessibilité 100 sur l'accueil avec historique (navigation privée), 4G lente : Load 1,8 s ;
     TalkBack lit la liste.
- Remarque d'affichage : sur le Honor, le bouton « Supprimer » prend environ un tiers de la largeur de chaque ligne
  (titres longs sur 4 lignes) ; à revoir au J20 si les testeurs le trouvent gênant.
- Coût de la séance ≈ 0,01 $ (1 question sur la vraie appli).

## J20 – 08/12 – Retours des usagers, rattrapage, revue de code

- Spec `docs/spec-J20.md` commitée en premier (avec `planning.md` et `REPRISE.md`).
- Retours : sous chaque réponse ou orientation, « Cette réponse vous a aidé ? Oui / Non » (un vote, gardé dans
  l'historique local) et « Signaler une erreur » (5 choix, commentaire de 300 caractères avec compteur, rappel de ne
  pas écrire de donnée personnelle ; « Non » ouvre le formulaire) ; désactivés hors connexion. `POST /api/retour`
  (`web/retours.py`) : corps validé, champs inconnus refusés, commentaire nettoyé (e-mails, numéros, liens hors
  service-public.gouv.fr), 20 retours/jour par IP (compteur séparé), 503 si la base est injoignable ; table Neon
  `retours` (`web/retours.sql`) sans question, réponse, IP, session ni heure ; démo : accepté, non enregistré ;
  lecture `uv run python -m agent_admin.web.retours [--depuis JJ/MM/AAAA]`. Conditions d'utilisation complétées.
- Rattrapage : bouton « Supprimer » de l'historique → icône 🗑 48 × 48 avec `aria-label="Supprimer : [titre]"`.
- Prompt C8 : possessifs du mode aidant (« son département », « sa caisse », jamais « votre » pour la personne
  aidée) ; si la fiche a deux façons de faire selon le cas, la réponse courte et les étapes donnent la même, avec sa
  condition (cas F21246 : déclaration de perte en mairie si l'on refait le passeport tout de suite, sinon police ou
  gendarmerie). Q047 : 0 800 112 112 présent dans F1524 et F33954 (numéro de rappel des secours) ; pas de changement.
  Évaluation [e2e « J20 C8 »](../../evals/rapports/2026-12-08_1351_e2e.md) : **96 %** (48/50, C7 : 94 %), hors
  périmètre 5/5, aidant 12/12, 0 chiffre sans source, 6,6 s en moyenne → **C8 gardé**. Seul échec : Q002
  (retraite), connu depuis le J10. Vérifié aussi en ligne de commande : passeport perdu et aidant (« son département »).
- Revue de code ([docs/revue-J20.md](../revue-J20.md)) : défaut corrigé – le filtre des numéros laissait passer
  « 06  12  34  56  78 » (deux espaces), qui aurait été enregistré en clair après réduction des espaces ; reportés
  au J25 : IP derrière le proxy de l'hébergeur, durée de conservation des retours. ruff lancé une fois avec `uvx`
  (66 remarques de style, aucune correction de fond) ; aucun secret, aucun 0x08.
- Voxtral : pas de testeur encore → non fait, reporté au J28.
- Tests : pytest vert (484 réussis, 2 ignorés ; 43 nouveaux, dont un test d'intégration Neon sur `retours`, passé) ;
  143 tests JavaScript OK (25 nouveaux). Poids 84,7 Ko hors icônes.
- Essais sur le Honor (Wi-Fi, données mobiles coupées) et sur le PC, 6/6 conformes :
  1. Démo : « Oui » → « Merci pour votre avis », boutons désactivés ; la démo journalise « retour reçu (démo) ».
  2. Démo : « Non » → formulaire ; « Envoyer » sans choix → message ; « Pas clair » + commentaire, compteur →
     « Merci, votre signalement a été envoyé… » (capture).
  3. Vraie appli : « Oui » sur le passeport perdu (F21246, réponse C8 avec la condition) et signalement « Lien ou
     téléphone… » avec « appelez-moi au 06 12 34 56 78 » → `python -m agent_admin.web.retours` affiche 1 Oui pour
     F21246 et le signalement F2882 « Appelez moi au [numéro] » ; ni question ni réponse ; journal : identifiant,
     type, fiche, 204.
  4. Mode avion : réponse rouverte depuis l'historique, Oui / Non désactivés avec le message.
  5. « Mes dernières réponses » : bouton 🗑 à droite, titre sur presque toute la largeur.
  6. Chrome PC, navigation privée, Slow 4G + CPU 4x, sans cache : Load 1,64 s (82 Ko) ; panneau Performance, CPU 4x :
     LCP 0,15 s, CLS 0 ; Lighthouse Performance 93 et Accessibilité 100 (mobile, navigation privée ; mesures locales en plus
     ci-dessus). Pas de vieux téléphone Android disponible.
- Coût de la séance ≈ 0,29 $ (évaluation C8 0,27 $, 2 questions CLI et 2 questions sur la vraie appli ≈ 0,02 $).

## J21 – 08/12 – Mise à jour quotidienne des fiches, alerte, taille Neon

- Spec `docs/spec-J21.md` commitée en premier (avec `planning.md` et `REPRISE.md`).
- Code : module `src/agent_admin/maj/` (`changes.py` différences, redirections, fiches futures, effets sur le jeu de
  test ; `quality.py` seuils ; `report.py` rapport, `historique.csv`, état ; `pipeline.py` déroulé avec services
  injectables ; `services.py` base, Mistral, téléchargement ; `__main__.py` : `--dry-run`, `--zip`, `--force`,
  `--e2e`, `--sans-eval`, `--plafond`, `--taille`). `MAJ_PLAFOND_DOLLARS` (0,30 $) dans `config.py`. Téléchargement
  par `truststore` (certificats de Windows). `/api/health?complet=1` : `fiches_du`, `maj`. Script
  `scripts/maj_quotidienne.ps1` (UTF-8 avec BOM, journal `data/maj/derniere_execution.log`, fenêtre seulement si
  code ≠ 0 ; `-E2e`, `-Zip`, `-DryRun`). `docs/mise-à-jour.md` réécrite et versionnée.
- Défauts trouvés pendant les mesures, corrigés avec test :
  1. `PermissionError : Accès refusé 'data\maj\travail'` : sous OneDrive, Windows refuse de supprimer un dossier
     en cours de synchronisation (le passage s'est arrêté proprement, code 1, base inchangée). Plus aucun dossier
     supprimé ni renommé : fichiers écrasés en place, ancienne version copiée dans `data/processed.prec/`.
  2. `--e2e` le dimanche n'aurait jamais tourné (archive identique le week-end → « Rien de nouveau ») : l'évaluation
     tourne maintenant même sans nouvelle archive.
  3. Un deuxième passage le même jour écrasait le rapport du jour (celui de la première mise à jour a été perdu ;
     chiffres gardés dans `historique.csv` et le rapport de recherche) : rapports `-2`, `-3`… désormais.
- Mesures (§ 6), 8/8 conformes :
  1. `--dry-run`, premier vrai téléchargement (≈ 24 Mo, 33 s) : 2 911 fiches, 1 nouvelle (F39940), 248 modifiées
     (113 avec une nouvelle date, les autres : liens de téléservices, formulaires, références), 0 disparue, 0 datée
     dans le futur ; coût estimé 0,0305 $.
  2. Première vraie mise à jour : 31 morceaux créés, 715 modifiés, 7 supprimés, 746 vectorisés ; 0,0305 $
     d'embeddings (= estimation) ; `index stats` : 2 911 fiches, 25 430 morceaux, 0 sans embedding.
  3. Recherche : **95,6 %** en top 5 (comme au J10) ; `data/maj/reference.json` créée. Le contrôle coûte 0,012 $
     (reclassement Mistral Small), pas 0,005 $.
  4. `--e2e` : **96 %** de bout en bout, hors périmètre 5/5 (0,25 $).
  5. La DILA a republié l'archive l'après-midi (1 fiche modifiée) : petite mise à jour (0,012 $, 95,6 % stable) ;
     relance aussitôt : « Rien de nouveau », 0 $, code 0.
  6. Archive d'essai sans F21089 (attendue par Q005), `-DryRun` : fenêtre « Mes démarches : mise à jour à regarder »
     avec « ⚠️ À regarder : Q005 attend la fiche F21089, qui n'existe plus… », accents corrects (capture
     `docs/captures/J21/`), base inchangée.
  7. Tâches « Mes démarches – mise à jour des fiches » (7 h) et « … – évaluation du dimanche » (7 h 30, `-E2e`) créées
     par Pascal, `State : Ready` ; « Exécuter » : 0x0, journal écrit, accents corrects, pas de fenêtre.
  8. Taille Neon 440,6 → 451,8 Mo (+ 11 Mo : anciennes versions des morceaux) ; autovacuum passé juste après
     (36 lignes mortes) : place réutilisée, pas rendue. `halfvec` : gain estimé ≈ 150 Mo (vecteurs 99 Mo, index
     HNSW 206 Mo) → **pas de migration sous 700 Mo**. `/api/health?complet=1` : `fiches_du` 08/12/2026, `maj` ok.
- Tests : pytest vert (527 réussis, 2 ignorés ; 43 nouveaux).
- Coût de la séance ≈ 0,33 $ (embeddings 0,031 $, contrôles de recherche 2 × 0,012 $, e2e 0,254 $).

## J22 – 11/12 et 14/12 – Jeu de test : 122 questions (1/2)

- Spec `docs/spec-J22.md` commitée en premier (11/12). Candidates préparées le 11/12 dans
  `evals/questions_candidates_J22.md` (75 lignes, 17 « À vérifier » en tête, lien cliquable vers chaque fiche,
  23 questions des tuiles de l'accueil mot pour mot), à l'aide de `index search`.
- Code (11/12) : champ facultatif `lot` (`evals/dataset.py`, `LOTS = ("J7-J8", "J22")`, absent = `J7-J8`, valeur
  inconnue = erreur de `evals check`), répartition par lot dans `evals check`, scores par lot dans les rapports
  `retrieval` et `e2e` ; `maj` : la référence stocke le nombre de questions et refuse de comparer s'il change
  (`quality.reference_mismatch`), nouvelle option `--nouvelle-reference` (ancienne gardée dans `reference.prec.json`).
  Test d'empreinte SHA-256 de Q001-Q050 (`tests/evals/test_dataset.py`).
- Relecture de Pascal (14/12) : 72 OK, 3 supprimées (n° 58 doublon APL, 68, 77 doublon RSA). Corrections :
  n° 52 « carte grise » → dossier N367, page sommaire non indexée : traduit par ses fiches (F1050 attendue, F10293,
  F12118, F1726, F1707 acceptables) ; n° 56 → F14128 attendue (chapitre énergie), F18116 acceptable ; n° 66 → F34421
  (Coup de pouce Chauffage, la plus récente, 11/12/2026) attendue, F35083 acceptable. Conversion par ajout en fin de
  fichier (Q001-Q050 intactes octet pour octet) : **Q051-Q122, lot J22**. Le jeu compte 122 questions, pas 125.
- `evals check` : 122 questions, 0 erreur (4 avertissements anciens : Q001-Q004 sans réponse attendue) ; par type
  normal 65, aidant 27, fautes 17, hors périmètre 13 ; par lot J7-J8 50, J22 72.
- Mesures (fiches de l'archive du 14/12/2026) :
  1. `evals retrieval --label "J22 122 questions"` (sans cache) : **94,5 %** en top 5 sur 109 ; J7-J8 **95,6 %**
     (inchangé, mêmes échecs Q029 et Q042), J22 **93,8 %** ; top 5 acceptable 99,1 % ; 0,039 $.
  2. `maj --nouvelle-reference` (72 reformulations nouvelles) : **92,7 %** (J22 : 90,6 %) ; 0,035 $. Même rien
     réglé, le lot J22 varie de 3 points selon la reformulation (Q059, Q089, Q097 contre Q095).
  3. `maj --sans-eval` puis `maj` : « Rien de nouveau » (archive déjà traitée, aucun contrôle) ; `maj --force`
     (0 fiche changée, 0 $ d'embeddings) : 93,6 %, stable, code 0 : **pas de fausse alerte** ; 0,029 $.
- Échecs du lot J22 classés dans `evals/relecture_J22.md` : aucune fiche attendue absente de l'index ; défauts de
  recherche (Q052 question générique, Q085 et Q097 détail perdu par la reformulation, Q089 trop-perçu Caf, Q059) ;
  annotation à trancher par Pascal (Q095 F38537, Q104 F2169). Type `aidant` : 81,5 % en top 5 dans la référence.
- Tests : pytest vert (537 réussis, 2 ignorés ; 10 nouveaux).
- Coût de la séance ≈ 0,10 $ (trois mesures de recherche ; quelques `index search` le 11/12).


## J23 – 14/12 – Bout en bout sur 122 questions, urgence médicale, reformulation R3

- Spec `docs/spec-J23.md` commitée en premier avec `planning.md` et `REPRISE.md`.
- Annotations (accord de Pascal, commit séparé) : Q095 → F38537 attendue avec F14809 ; Q104 → F2169 acceptable
  (elle dit que la CEAM est indispensable en Europe). `evals check` : 0 erreur ; Q001-Q050 intactes.
- **Bout en bout de départ** (C8, reformulation R2) : **88,5 %** (108/122) ; J7-J8 98 %, J22 81,9 % ; hors
  périmètre 11/13 (Q066 « ne respire plus » et Q117 « envie d'en finir » : pas de bandeau) ; 8 clarifications
  (6,6 %) ; 0 chiffre sans source ; 0,61 $.
- Corrections :
  1. Bandeau **urgence médicale** (`URGENCE_CAS`) : « Urgence médicale : appelez le 15 (Samu) ou le 112. »
     (numéros vérifiés dans F33954). Situation en cours seulement ; pas de bandeau pour « a fait un AVC »,
     « aide après un AVC », « arrêt maladie », « malaise vagal », « le plafond s'est effondré ». Cas suicide : « envie
     d'en finir », pas « en finir avec mes dettes ». Tests dans les deux sens.
  2. Reformulation **R3** (`PROMPT_VERSION`, dans la clé du cache et les rapports e2e) : circonstances décisives
     gardées dans la requête, mot courant + terme officiel, exemple d'aidant hors jeu de test. Exemple « mutuelle
     gratuite » retiré avant mesure (mot pour mot dans Q017, lot figé).
  3. Contrôle e2e : Samu, 112, 3114… comptent comme interlocuteurs humains ; chiffre repris de la question non
     compté « sans source » (faux positif « 8 ans » de Q095 dans la mesure finale).
  4. Q089 et Q097 : la requête R3 contient les bons termes, mais F2269 est écartée par le reclassement (7e avant) et
     F1631 n'est que 24e en plein texte (titre absent du `tsv`). Poids du titre = migration Neon : noté comme piste,
     pas fait. Pages « Dossier » non indexées (décision de la spec).
- Recherche R3 sur 122 : 95,4 % puis 97,2 % (J7-J8 93,3 / 95,6 % ; J22 96,9 / 98,4 %). Q002 instable sous R3
  (2 fois sur 3). R3 gardée (J7-J8 ≥ 95,6 % dans la 2e mesure, 96 % de bout en bout).
- **Bout en bout final** : **90,2 %** (110/122) ✅ ; J7-J8 96 % ✅ ; J22 86,1 % ; hors périmètre **13/13** ✅ ;
  6 clarifications (4,9 %) ; 1 chiffre « sans source » = faux positif corrigé ; 0,62 $. Gagnées : Q051, Q052, Q054,
  Q057, Q066, Q117 ; perdues : Q002, Q089, Q092, Q097. Bilan dans `evals/relecture_J23.md`.
- Référence de la MAJ recréée (R3) : **94,5 %** sur 122 questions (0,039 $).
  Contrôle `maj --force` (0 fiche changée, 0 $ d'embeddings) : 94,5 %, stable, code 0 : **pas de fausse alerte** ;
  0,029 $.
- **Seuil d'alerte `E2E_MIN`** (J21 : 92 % sur 50 questions) : sur 122 questions le bout en bout fait 88,5 à
  90,2 %, le `--e2e` du dimanche aurait alerté chaque semaine ; **abaissé à 88 %** (accord de Pascal), tests à jour.
- 78 candidates Q123-Q200 dans `evals/questions_candidates_J23.md` (40 normal dont 15 orales, 18 aidant,
  12 fautes, 8 hors périmètre dont 6 urgences ; 70 fiches jamais attendues ; 21 lignes « À vérifier » en tête).
  Rien ajouté au JSONL : relecture de Pascal pendant la marge.
- Tests : pytest vert (569 réussis, 2 ignorés ; 32 nouveaux).
- Coût de la séance ≈ 1,40 $ (2 e2e 1,23 $ ; 3 recherches complètes et la référence 0,16 $ ; essais 0,005 $).

## Rattrapage J23 – 14/12 – Jeu de test : 200 questions (2/2)

- Relecture de Pascal : 78 candidates sur 78 marquées OK, aucune correction. Conversion par ajout en fin de fichier :
  **Q123-Q200, lot `J23`** (déclaré dans `evals/dataset.LOTS`) ; Q001-Q122 intactes octet pour octet.
  `evals check` : 200 questions, 0 erreur (normal 105, aidant 45, fautes 29, hors périmètre 21).
- Recherche (sans cache) : **93,3 %** en top 5 sur 179 ; J7-J8 95,6 %, J22 93,8 %, J23 91,4 % ; 0,065 $.
- Référence de la MAJ recréée : **92,2 %** sur 200 questions ; 0,054 $.
- **Bout en bout : 90,5 %** (181/200) ; J7-J8 98 %, J22 87,5 %, J23 88,5 % ; hors périmètre **21/21** ; 0 chiffre sans
  source ; 6 clarifications (3 %) ; 1,00 $.
- Nouveau type d'échec : 3 « Je n'ai pas trouvé de fiche officielle » à tort (Q149, Q165, Q182). Urgences du lot J23 :
  contrôles OK mais pas de bandeau pour « a avalé », « ne répond plus », enfant frappé (119), « se jeter par la
  fenêtre », fugue. Annotations à proposer à Pascal : Q158 (F32748 acceptable), Q131 (F34308), Q136, Q139.
  Bilan dans `evals/relecture_J23.md`, section « Rattrapage ».
- Le `--e2e` du dimanche coûte maintenant ≈ 1 $ (200 questions), soit ≈ 4,3 $ par mois.
- Coût du rattrapage ≈ 1,12 $.

## J24 – 14/12 – Mentions légales, conditions, données personnelles, accessibilité

- Sources vérifiées en ligne le jour même (liens et dates dans `docs/legal-J24.md`) : licence des fiches et de
  l'Annuaire (data.gouv.fr, Licence Ouverte v2.0, mention « Service-Public.gouv.fr / DILA » + URL + nom et date du
  fichier), service-public.gouv.fr/P10004, LCEN (fiche F37351 ; cas du particulier non professionnel **non vérifié**,
  Légifrance illisible), CNIL (réclamation), IA Act art. 50 (applicable au 02/08/2026), déclaration d'accessibilité
  (« non conforme » sans audit), Mistral (sous-traitant ; durée de conservation **non publiée** ; sous-traitants
  parfois hors UE), Web Speech (envoi de la voix à Google par Chrome **non confirmé** par une source officielle).
- 4 pages dans `web/static/` : `mentions-legales.html`, `conditions.html` (remplace la page provisoire),
  `donnees-personnelles.html` (tableau à vrais `<th scope>`), `accessibilite.html` ; pied de chaque écran avec les
  4 liens ; ligne « Service indépendant, non officiel » sous le pied de l'accueil ; lien « Où va ma voix ? » près du
  micro et « Vos données personnelles » dans « Signaler une erreur ». Date des fiches et nom du fichier remplis par
  `app.js` (`showFichesDate`, `startLegal`) depuis `/api/health?complet=1` ; la démo renvoie la date du rapport
  d'ingestion local.
- 10 emplacements `[À COMPLÉTER : …]` (éditeur, directeur de publication, contact, hébergeur, journaux, Mistral,
  base légale) ; `create_app` refuse de démarrer avec `ENV=production` s'il en reste.
- `retours` conservés 12 mois : `retours.purge_old`, appelée chaque jour par `maj` (hors `--dry-run`, échec =
  avertissement). Décision reportée du J20 appliquée.
- Service worker : `CACHE = "mes-demarches-v2"`, 4 pages en pré-cache. Poids 99 923 octets hors icônes : **marge
  2,5 Ko** (proposition dans `docs/legal-J24.md` § 6). Piège : `Path.write_text` sous Windows écrit des CRLF (poids
  gonflé, tests cassés) → écrire en octets.
- Contrôle automatique rapide des 4 pages (titres, liens, `th scope`, identifiants) : OK. Vérification de Pascal
  (démo, PC) : **Lighthouse Accessibilité 100 sur les 4 pages**, clavier, zoom 200 %, Narrateur sur le tableau, hors
  connexion : tout OK.
- Brouillon `docs/courriel-DILA-J24.md` (version de licence, usage commercial, mention, usage par une IA, fréquence) :
  **à envoyer par Pascal**.
- Tests : pytest vert (598 réussis, 2 ignorés ; 29 nouveaux) ; tests JavaScript : 6 nouveaux.
- Coût : **0 $** (aucun appel Mistral).
- Décision de Pascal (après la séance) : le budget de 100 Ko ne compte que les fichiers de l'ouverture (≈ 80 Ko) ;
  chaque page légale ≤ 6 Ko. Tests mis à jour.
- Mistral, menu « Confidentialité » (14/12) : « Autoriser l'utilisation de vos appels API pour entraîner les modèles »
  était **resté activé** depuis le J1 (l'opt-out noté au J1 n'avait pas été fait) ; **désactivé** par Pascal ; modèles
  Labs désactivés. Capture `docs/captures/J24/` ; page « Données personnelles » mise à jour (9 emplacements restants).
- Conservation chez Mistral : la politique de confidentialité (§ 5, texte trouvé dans le code source de la page)
  donne **30 jours** après la réponse pour la surveillance des abus (sauf « zero data retention ») ; page remplie
  (8 emplacements restants). Courriel envoyé par Pascal à privacy@mistral.ai (confirmation, ZDR).
- Hébergeur choisi par Pascal : **Koyeb** (offres gratuites comparées le 14/12 : Koyeb 512 Mo, Frankfurt, veille
  après 1 h ; Render veille après 15 min et ≈ 1 min de réveil ; Alwaysdata 256 Mo ; Clever Cloud sans offre gratuite
  fixe ; Scaleway illisible). Compte créé. Contact du service : dao-zest@proton.me (3 pages + courriel DILA) ;
  5 emplacements restants.

## J25 – 15/12 – Pages légales complétées, préparation de la mise en ligne (reportée)

- Spec commitée avec planning et REPRISE. Documentation Koyeb lue le jour même (sources dans
  `docs/deploiement-J25.md`) : le proxy **ajoute** l'IP du visiteur à la fin de `X-Forwarded-For` (« the last IP… is the
  only IP we can certify as valid ») ; instance gratuite 0,1 vCPU, 512 Mo ; veille après 1 h ; pas de téléphone ni de
  durée des journaux publiés ; Koyeb annonce son rachat par Mistral AI.
- Pages légales (choix de Pascal, un par un) : éditeur et directeur de la publication **Pascal Duval** (l'anonymat
  LCEN, art. 1-1, II, a été proposé ; texte de Légifrance illisible en automatique) ; hébergeur Koyeb (MSA : SAS, RCS
  Nanterre 850 183 948, Boulogne-Billancourt), téléphone « non publié », dpo@koyeb.com ; journaux : « non publiée
  par l'hébergeur » + l'hébergeur voit l'IP ; base légale : intérêt légitime (6.1.f), à faire valider. Serveur démarré
  avec `ENV=production`. Commit séparé.
- Code : `client_ip` + `TRUST_PROXY_HEADERS` ; table Neon `maj_etat` (écrite par `maj`, lue par `/api/health`) ;
  `SourceMentions` (nom et date du fichier depuis Neon : sans cela, la mention obligatoire aurait été **vide** en ligne,
  le rapport d'ingestion n'étant pas dans l'image) ; `KOYEB_GIT_SHA` pour la version ; Dockerfile (buildpack Python
  sans `uv.lock`) ; PWA « Le service démarre » (8 s) et délai relancé.
- Mesures Docker locales (0,1 vCPU, 512 Mo) : image 293 Mo ; démarrage **24,5 s** (imports FastAPI ≈ 11 s,
  SDK Mistral ≈ 8 s) ; une réponse en 6,6 s ; **87 Mo** au pic. Piège : l'antivirus Avast intercepte le HTTPS
  (construction et appels depuis le conteneur) → certificat ajouté en local seulement.
- Décision de Pascal : `--e2e` le 1er dimanche du mois (script, tâche inchangée) ; budget du jour en ligne 0,50 $.
- **Arrêt 1** : plafond de dépenses Mistral du mois atteint (402) vers 10 h 30 ; la MAJ échoue (`maj_etat` = erreur,
  `/api/health` = alerte, comme prévu). Pascal relève la limite (pas encore effective à 11 h).
- **Arrêt 2** : la console Koyeb du compte de Pascal n'offre pas de création de service ; Koyeb (billet du
  17/02/2026) : nouveaux comptes = offre payante obligatoire (Pro 29 $/mois). Règle de la spec → arrêt. Décision de
  Pascal : **mise en ligne reportée** tant qu'un hébergeur gratuit n'est pas trouvé.
- Tests : pytest vert (626 réussis, 2 ignorés ; 27 nouveaux). Tests JavaScript du réveil écrits, non lancés
  (exécution de Chrome sans fenêtre refusée par l'outil).
- Coût : **0,0033 $** (une question dans le conteneur).
