# Spec J23 – Score de bout en bout sur 122 questions, défauts de recherche, candidates vers 200

Rédigée le 14/12/2026. À donner à Claude Code avec AGENTS.md, `docs/REPRISE.md`, `docs/spec-J22.md` (format),
`evals/relecture_J22.md` (échecs classés) et `docs/reprise/conventions.md`.
Point de départ : J22 – `evals/questions.jsonl` = **122 questions** (Q001-Q050 lot `J7-J8`, figées ; Q051-Q122
lot `J22`, relues par Pascal) ; recherche en top 5 : 95,6 % (J7-J8), 90,6 à 93,8 % (J22) ; référence de
`agent_admin.maj` = 92,7 % ; prompt C8 (96 % de bout en bout sur 50 questions au J20) ; fiches du 14/12/2026.
**Portée J23** : (1) la mesure qui compte, le **bout en bout sur les 122 questions** ; (2) corriger les défauts
de recherche et d'urgence repérés au J22, sans dégrader Q001-Q050 ; (3) préparer les **78 candidates
Q123-Q200**, que Pascal relira **pendant la marge** (pas pendant la séance). Critère du planning : **≥ 90 % de
bonne fiche citée** de bout en bout.

## 1. Règles (inchangées)

- Q001-Q050 figées (test d'empreinte). Q051-Q122 : seules les corrections **marquées OK par Pascal** dans la
  colonne « Pascal » de `evals/relecture_J22.md` sont appliquées (§ 2).
- Toute dépense annoncée avant ; « fais le J23 » vaut feu vert pour les mesures de cette spec (≈ 1,50 $ en tout,
  § 6). Au-delà, demander.
- Un changement de prompt ou de recherche n'est **gardé que s'il ne fait pas baisser** le lot J7-J8 (recherche
  ≥ 95,6 %, bout en bout ≥ 94 %) ni le hors périmètre (100 %).

## 2. Décisions d'annotation (Pascal, au début de la séance)

Claude Code affiche les deux propositions de `evals/relecture_J22.md` en une phrase chacune, avec le lien de la
fiche, et attend la réponse de Pascal (OK / non) :
- **Q095** (enfant autiste) : F38537 passe de « acceptable » à « attendue » avec F14809 ?
- **Q104** (soins en Espagne) : lire F2169 ; si elle parle de la carte européenne d'assurance maladie (CEAM),
  l'ajouter aux acceptables ?
Puis appliquer, `evals check`, commit séparé « J23 : annotations Q095, Q104 (accord de Pascal) ».

## 3. Bout en bout sur 122 questions (mesure de départ)

`uv run python -m agent_admin.evals e2e --no-cache --label "J23 départ C8 122 questions"` (≈ 0,60 $).
Rapport avec scores global, par lot (J7-J8 / J22) et par type (normal, aidant, fautes, hors périmètre), plus le
taux de clarification et les 5 questions « clarification attendue » (dont Q052 carte grise : la clarification
suffit-elle à rattraper la recherche ?). Si le global est déjà ≥ 90 %, le § 4 reste à faire mais sans pression.

## 4. Corrections

1. **Bandeau d'urgence santé** (Q066 : malaise, « ne respire plus ») : nouveau cas dans `agent/answer.py`
   (« urgence_medicale » : ne respire plus, inconscient, malaise grave, arrêt cardiaque, AVC, crise cardiaque,
   s'étouffe…) → « Urgence médicale : appelez le 15 (Samu) ou le 112. » Expressions à tester **dans les deux
   sens** : pas de faux positif sur des questions administratives (« arrêt maladie », « malaise vagal remboursé ? »,
   « aide après un AVC de mon père » → pas de bandeau ou bandeau justifié : décider et tester). Liste et numéros
   vérifiés dans `docs/orientation.md` et sur les fiches officielles.
2. **Reformulation qui perd le détail utile** (Q085 « ne peut plus se déplacer », Q097 « présence parentale »,
   questions d'aidant à 81,5 %) : faire évoluer le prompt de reformulation (Mistral Small) pour **garder les
   circonstances décisives** (personne qui ne peut pas se déplacer, enfant gravement malade, âge, handicap,
   étranger…) dans au moins une des requêtes ; nouvelle version du prompt (numéro suivant) ; cache de
   reformulation invalidé pour la nouvelle version.
3. **Q089 trop-perçu Caf** : regarder pourquoi F2269 n'est pas trouvée (titre, synonymes « indu », « trop-perçu »,
   « remboursement ») ; corriger seulement par un moyen général (synonymes dans la reformulation, poids du titre
   déjà mis en réserve au J10), **jamais par une règle propre à cette question**.
4. **Q052 carte grise générique** et pages « Dossier » (N367) : ne pas indexer les dossiers au J23 ; noter la
   piste et la décision dans `evals/relecture_J23.md`.
Pour chaque correction : test unitaire, puis `evals retrieval` sur les questions concernées (`--ids`, quelques
centimes), puis sur les 122.

## 5. Mesure finale et nouvelle référence

1. `evals retrieval` sur les 122 : J7-J8 ≥ 95,6 %, J22 noté (objectif ≥ 93 %).
2. `evals e2e --no-cache --label "J23 final"` sur les 122 (≈ 0,60 $) : **≥ 90 % de bonne fiche citée**, J7-J8
   ≥ 94 %, hors périmètre 100 %, 0 chiffre sans source. Si une correction fait baisser quelque chose, la retirer
   et le noter.
3. Référence de `agent_admin.maj` recréée (`--nouvelle-reference`) si la reformulation a changé ; un passage
   `maj --force` sans alerte.

## 6. Candidates Q123-Q200 (pour la marge)

- `evals/questions_candidates_J23.md`, même format et même tri que celui du J22 (lignes « À vérifier » d'abord,
  colonne « Pascal » vide), **78 lignes**.
- Répartition : 40 normal (dont 15 orales), 18 aidant, 12 fautes, 8 hors périmètre ; viser les points faibles vus
  au J22 et au § 3 : aidants, enfants malades ou handicapés, Caf (indus, contrôles, changements de situation),
  personnes qui ne peuvent pas se déplacer, santé à l'étranger, urgences médicales et sociales (les cas
  d'urgence en `hors_perimetre` avec `comportement_attendu: "orienter"`) ; au moins 60 fiches jamais attendues.
- Fiches de l'archive la plus récente, aucune datée dans le futur ni redirigée.
- **Rien n'est ajouté au JSONL au J23** : Pascal relit pendant la marge (18-22/12), l'ajout et la mesure sur
  200 questions se font dans une courte séance de rattrapage (à planifier).

## 7. Critères de fin du J23

- Décisions Q095 / Q104 appliquées (ou refusées) ; `evals check` vert ; Q001-Q050 inchangées.
- Rapports e2e de départ et final dans `evals/rapports/` ; `evals/relecture_J23.md` : scores (global, lots,
  types), corrections gardées ou retirées, échecs restants classés, pistes pour plus tard.
- `uv run pytest` vert ; README (scores), AGENTS.md (nouveau cas d'urgence, version de reformulation),
  `docs/orientation.md`, journal, `docs/reprise/planning.md` (J23 ✅) et `docs/REPRISE.md` (état, prochaine séance
  J24) mis à jour.
- Coût de la séance annoncé (attendu ≈ 1,50 $ : 2 e2e à 0,60 $, recherches et essais ≈ 0,30 $).
- Commit et push : « J23 : bout en bout sur 122 questions, urgence médicale, reformulation ».
