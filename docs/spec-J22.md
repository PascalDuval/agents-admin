# Spec J22 – Jeu de test vers 200 questions (1/2) : 125 questions

Rédigée le 08/12/2026 pour la séance du **vendredi 11/12/2026**. À donner à Claude Code avec AGENTS.md,
`docs/REPRISE.md`, `docs/reprise/conventions.md` (règles d'annotation), `evals/questions_candidates_J8.md`
(modèle de tableau) et `docs/spec-J21.md` (format).
Point de départ : J21 – 50 questions (Q001-Q050 : 26 normal, 12 aidant, 7 fautes, 5 hors périmètre), recherche
**95,6 %** en top 5, bout en bout **96 %** (C8) ; fiches du 08/12/2026, mises à jour chaque jour par
`agent_admin.maj` ; référence `data/maj/reference.json` calculée sur les 50 questions.
**Portée J22** : préparer, faire vérifier par Pascal et ajouter **75 questions (Q051-Q125)**, puis mesurer la
recherche sur les 125. Le score de bout en bout sur l'ensemble et la suite vers 200 questions sont au J23.

## 1. Autorisation et règles

- **Pascal autorise explicitement, pour cette séance**, l'ajout de Q051 à Q125 dans `evals/questions.jsonl`.
  **Q001-Q050 ne sont pas modifiées** (ni texte, ni fiches, ni ordre). Toute autre modification reste interdite.
- Les questions ne sont ajoutées au JSONL qu'**après la relecture de Pascal** (§ 3). Avant, elles vivent dans
  `evals/questions_candidates_J22.md`.
- Conventions d'annotation inchangées (`docs/reprise/conventions.md`) : France par défaut, cas général, cas le plus
  courant, chapitre utile entre parenthèses, réponse attendue vérifiable, montants évités ou signalés.
- Aucune donnée personnelle réelle dans les questions (prénoms, communes réelles seulement si utiles : préférer
  « ma commune »).

## 2. Les 75 questions candidates (préparées par Claude Code)

Fichier `evals/questions_candidates_J22.md`, même tableau que `questions_candidates_J8.md` (n°, question, thème,
type, fiche proposée avec son titre, fiches acceptables, réponse attendue en une phrase), plus une colonne
**« À vérifier »** où Claude Code signale ses doutes (deux fiches possibles, montant, cas particulier).

**Répartition visée** (le jeu final doit ressembler aux vrais usagers de la PWA) :

| Type | Nombre | Remarques |
|---|---|---|
| `normal` | 42 | dont 15 **formulées comme à l'oral** (dictée vocale : sans ponctuation, phrases longues, « euh », mots du quotidien) |
| `aidant` | 15 | parent âgé, enfant handicapé, conjoint malade, voisin ; varier le lien (« ma mère », « mon fils », « la dame que j'aide ») |
| `fautes` | 10 | fautes de frappe et d'orthographe réalistes, sigles mal écrits (« la caf », « l'apl », « pole emploi ») |
| `hors_perimetre` | 8 | litige, urgence, conseil juridique pointu, démarche d'entreprise, question sans rapport ; `comportement_attendu: "orienter"` |

**Thèmes** : couvrir d'abord les **6 tuiles de l'accueil** (Je déménage, J'ai perdu mon emploi, Mes papiers, La
Caf, Je m'occupe d'un proche, Autre sujet), à raison d'au moins 8 questions par tuile, dont les **questions
proposées sous les tuiles** dans `web/static/app.js` (elles doivent marcher, c'est ce que les testeurs toucheront
en premier) ; puis les thèmes peu présents : retraite, impôts, santé, handicap, décès, justice, consommation,
étrangers (titre de séjour, sans aller dans le juridique pointu), énergie, transports.

**Fiches** :
- au moins **60 questions sur des fiches qui ne sont pas déjà attendues dans Q001-Q050** ; les 15 autres peuvent
  réutiliser une fiche déjà présente **avec une formulation très différente** (pour tester la robustesse) ;
- fiches vérifiées sur la version en base (08/12/2026 ou plus récente) : titre et chapitre utile lus dans
  `data/processed/fiches.jsonl` ; **aucune fiche datée dans le futur** ni fiche redirigée ;
- réponse attendue tirée du texte de la fiche, avec un élément vérifiable (délai, organisme, pièce, condition).
- 5 questions **ambiguës** qui devraient déclencher une clarification (ex. « comment faire ma carte grise ? »),
  annotées avec la fiche du cas le plus courant et la mention « clarification attendue » dans la remarque.

Claude Code s'aide de la recherche existante (`uv run python -m agent_admin.index search "…"`, quelques centimes
au plus) pour repérer les fiches concurrentes à mettre en « acceptables ».

## 3. Relecture par Pascal (pas à pas)

Le tableau est trié pour que Pascal commence par les lignes marquées « À vérifier ». Pour chaque ligne :
1. ouvrir le lien de la fiche (colonne avec l'URL service-public.gouv.fr cliquable) ;
2. corriger la fiche, les acceptables ou la réponse attendue si besoin, reformuler la question si elle ne sonne pas
   naturelle ;
3. écrire « OK » (ou « supprimer ») dans une dernière colonne **« Pascal »**.
Objectif réaliste en 3 h : toutes les lignes « À vérifier », et un coup d'œil rapide sur les autres. Les lignes
sans « OK » restent dans le fichier de candidats (reprises au J23), elles ne sont pas ajoutées.

## 4. Ajout au jeu et outils

- Conversion du tableau validé en JSONL, Q051 à Q125 (numérotation continue, trous refermés si des lignes sont
  supprimées), avec un nouveau champ facultatif **`lot`** : `"J22"` pour les nouvelles ; les anciennes n'en ont
  pas (lu comme `"J7-J8"`). `evals/dataset.py` : champ accepté et validé par `evals check`.
- `uv run python -m agent_admin.evals check` : 0 erreur ; vérifie aussi que les fiches attendues **existent dans la
  base actuelle** et qu'aucun identifiant n'est en double.
- Rapports `retrieval` et `e2e` : score global **et** score par lot (`J7-J8` / `J22`), pour garder la comparaison
  avec les mesures précédentes.
- `agent_admin.maj` : la référence `data/maj/reference.json` est **recréée** après la mesure du § 5 (sinon l'alerte
  de baisse compare 125 questions à 50) ; la référence stocke désormais le nombre de questions et refuse de
  comparer si ce nombre change (message clair : « jeu de test modifié : recréez la référence »).
- Tests : champ `lot` (présent, absent, valeur inconnue) ; score par lot ; référence refusée si le nombre de
  questions change ; Q001-Q050 identiques à avant (empreinte de ces 50 lignes figée dans un test).

## 5. Mesure du J22

1. `evals check` : 125 questions, 0 erreur, répartition par type et par thème affichée.
2. `uv run python -m agent_admin.evals retrieval --label "J22 125 questions"` (≈ 0,03 $) :
   - Q001-Q050 : toujours ≈ 95,6 % en top 5 (sinon, chercher pourquoi avant d'aller plus loin) ;
   - Q051-Q125 : noter le score **sans rien régler** ; c'est la mesure honnête de la recherche sur des questions
     qu'elle n'a jamais vues. Attendu : plus bas que 95 %, c'est normal.
3. Liste des échecs de Q051-Q125 classés : fiche manquante dans l'index, mauvaise annotation (à corriger dans le
   jeu avec l'accord de Pascal), vrai défaut de recherche (à traiter au J23).
4. Référence de `agent_admin.maj` recréée ; `uv run python -m agent_admin.maj --sans-eval` puis un passage normal :
   pas de fausse alerte.
Coût attendu : < 0,10 $ (recherche sur 125 questions, quelques `index search`). **Pas d'e2e au J22** (≈ 0,60 $ sur
125 questions, prévu au J23).

## 6. Critères de fin du J22

- 125 questions dans `evals/questions.jsonl` (ou moins si des lignes n'ont pas été validées : le dire), toutes
  relues par Pascal ; Q001-Q050 inchangées (test d'empreinte vert).
- Rapport de recherche dans `evals/rapports/` avec scores par lot ; liste des échecs dans
  `evals/relecture_J22.md`.
- `uv run pytest` vert (527 réussis + nouveaux) ; README (scores par lot), AGENTS.md (règle du champ `lot`, Q001-Q050
  figées), `docs/reprise/conventions.md` (questions orales, clarification attendue), journal,
  `docs/reprise/planning.md` (J22 ✅) et `docs/REPRISE.md` (état, prochaine séance J23) mis à jour.
- Commit et push : « J22 : jeu de test de 125 questions ».
