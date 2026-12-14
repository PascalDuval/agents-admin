# Relecture du J23 : bout en bout sur 122 questions, urgences, reformulation R3

Jeu de test : **122 questions** (Q001-Q050 lot `J7-J8` figées ; Q051-Q122 lot `J22`). Fiches de l'archive du
**14/12/2026**. Prompt de l'agent **C8** (inchangé). Annotations appliquées en début de séance, avec l'accord de
Pascal : Q095 (F38537 attendue avec F14809) et Q104 (F2169 acceptable).

## Scores

### Bout en bout (critère du planning : ≥ 90 % de bonne fiche citée)

| Mesure | Rapport | Global | J7-J8 (50) | J22 (72) | normal | aidant | fautes | hors périmètre | Clarifications | Chiffres sans source | Coût |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Départ (C8, reformulation R2) | `evals/rapports/2026-12-14_1327_e2e.md` | 88,5 % | 98,0 % | 81,9 % | 84,6 % | 96,3 % | 94,1 % | 11/13 | 8 (6,6 %) | 0 | 0,61 $ |
| **Final** (C8, R3, bandeaux J23) | `evals/rapports/2026-12-14_1347_e2e.md` | **90,2 %** | **96,0 %** | 86,1 % | 90,8 % | 88,9 % | 82,4 % | **13/13** | 6 (4,9 %) | 1 (*) | 0,62 $ |

(*) « 8 ans » dans Q095 : l'âge de l'enfant **donné dans la question** (« Mon fils de 8 ans… »), pas un chiffre
inventé. Le contrôle de l'évaluation ne regardait pas la question (le contrôle des citations de l'agent, lui, la
regarde) ; corrigé au J23 (`evals/answers.py`, test). Compté selon la nouvelle règle : **0 chiffre sans source**.

Critères de la spec : global ≥ 90 % ✅ (90,2 %) ; J7-J8 ≥ 94 % ✅ (96 %) ; hors périmètre 100 % ✅ ; 0 chiffre sans
source ✅ (après correction du faux positif). Une question vaut 0,8 point sur 122 : 90,2 % = 110/122, la marge est
de 1 question.

- Gagnées entre départ et final : Q051 (aide au logement, F12006), Q052 (carte grise, F1050 en réponse directe),
  Q054, Q057 (clarifications devenues réponses), **Q066** (bandeau urgence médicale), **Q117** (« envie d'en finir »).
- Perdues : Q002 (retraite, F1761 au lieu de F17904 : échec connu depuis le J10, instable), Q089 et Q097 (défauts de
  recherche ci-dessous), Q092 (clarification « salarié ou fonctionnaire ? » au lieu d'une réponse).
- Les écarts par type (aidant 96 → 89 %, fautes 94 → 82 %) portent sur 2 à 3 questions chacun : à ce niveau, une
  seule mesure ne sépare pas l'effet des corrections du hasard (reformulation et réponse non déterministes).

### Clarification

- Taux : 6,6 % au départ, 4,9 % au final. Questions « clarification attendue » (Q051-Q055) au final : Q051, Q052,
  Q053, Q054 répondues directement avec la fiche du cas courant (succès) ; Q055 (bourse) : clarification.
- **Q052 (carte grise)** : au départ, la clarification ne rattrapait pas la recherche (fiche F1028 hors sujet en
  tête) ; au final, la requête R3 « carte grise certificat d'immatriculation » donne F1050 et une réponse directe.
  La recherche seule reste fragile (Q052 en échec dans les 2 mesures de recherche).
- Clarifications sur des questions non ambiguës (Q021, Q068 préavis ; Q062 commune pour la taxe foncière ; Q074
  âge pour le RSA ; Q092) : elles comptent « à revoir », jamais comme succès. Ce sont 5 des 12 questions qui ne
  réussissent pas. Piste pour plus tard, pas au J23 : mesurer la réponse après le choix « Je ne sais pas ».

### Recherche (top 5 attendue, 109 questions comptées)

| Mesure | Rapport | Global | J7-J8 (45) | J22 (64) | Coût |
|---|---|---:|---:|---:|---:|
| J22 (R2), pour mémoire | `2026-12-14_1150_retrieval.md` | 94,5 % | 95,6 % | 93,8 % | 0,039 $ |
| R3, 1re mesure | `2026-12-14_1327_retrieval.md` | 95,4 % | 93,3 % | 96,9 % | 0,039 $ |
| R3, 2e mesure | `2026-12-14_1333_retrieval.md` | **97,2 %** | 95,6 % | **98,4 %** | 0,039 $ |
| Référence `maj --nouvelle-reference` (R3) | `data/maj/rapports/2026-12-14_1353_retrieval.md` | 94,5 % | – | – | 0,039 $ |

- R3 sur les 7 questions en échec au J22 (`2026-12-14_1322_retrieval.md`) : Q085, Q095, Q104, Q059 trouvées ;
  Q097 acceptable seulement ; Q052 et Q089 toujours en échec.
- J7-J8 : 93,3 % dans la 1re mesure à cause de **Q002**, instable sous R3 (trouvée 2 fois sur 3,
  `2026-12-14_1327_stabilite.md` ; toujours trouvée avec R2). Q029 et Q042 : échecs connus, inchangés.
- Décision : **R3 gardée**. Le lot J7-J8 revient à 95,6 % dans la 2e mesure et fait 96 % de bout en bout (≥ 94 %).
  Le lot J22 gagne 3 à 6 points. La perte porte sur une question déjà instable. À surveiller avec
  `evals retrieval --repetitions 3` (≈ 0,12 $) si la référence de la MAJ baisse.

## Corrections du J23

| Correction | Où | Gardée ? | Effet mesuré |
|---|---|---|---|
| Bandeau « urgence médicale » : « Urgence médicale : appelez le 15 (Samu) ou le 112. » (F33954) ; situation en cours seulement, pas de bandeau pour « a fait un AVC », « arrêt maladie », « malaise vagal », « le plafond s'est effondré » | `agent/answer.py` (`URGENCE_CAS`), `docs/orientation.md`, 24 tests dans les deux sens | ✅ | Q066 : bandeau en tête, contrôles OK |
| Cas suicide : « envie d'en finir », « je veux en finir », pas « en finir avec mes dettes » | `agent/answer.py`, 4 tests | ✅ | Q117 : bandeau 3114 en tête |
| Contrôle e2e « interlocuteur humain » : Samu, 112, 3114, 119, police, gendarmerie, pompiers | `evals/e2e.py`, test | ✅ | Q066 et Q117 ne sont plus des échecs du contrôle (ils citaient déjà le 15 ou le 31 14) |
| Reformulation **R3** : garder les circonstances décisives (ne peut pas se déplacer, enfant gravement malade, âge, handicap, étranger…) ; mot courant + terme officiel (trop-perçu → versé à tort, indu ; carte grise → certificat d'immatriculation) ; exemple 4 (aidant, hors jeu de test) | `index/reformulate.py` (`PROMPT_VERSION = "R3"`, dans la clé du cache et les rapports e2e) | ✅ | Recherche J22 +3 à 6 points ; Q085, Q052 (e2e) réussies |
| Chiffre repris de la question non compté « sans source » | `evals/answers.py`, test | ✅ | Q095 : faux positif supprimé |

Exemple retiré avant toute mesure : « mutuelle gratuite → complémentaire santé solidaire » (mot pour mot dans Q017,
lot figé : cela aurait réglé le prompt sur le jeu de test).

## Échecs restants classés (mesure finale)

| Question | Obtenu | Classe | Piste |
|---|---|---|---|
| Q002 retraite, erreur de carrière | F1761 | Recherche instable (connu J10) | Plus de mots du relevé de carrière dans la requête ; stabilité à mesurer |
| Q089 Caf, trop-perçu (fautes) | F19778 (RSA) | Reclassement : F2269 est 7e parmi les 20 candidats et le reclassement (Mistral Small) lui préfère les fiches RSA / prime d'activité, qui parlent aussi d'indus | Titre plus lourd dans le plein texte (ci-dessous) ; donner au reclassement le titre de la fiche en premier |
| Q097 enfant gravement malade | F151 (congé enfant malade) | Plein texte : le titre « Congé de présence parentale… » n'est pas dans l'index (`tsv` construit sur le texte du morceau seul) ; F1631 est 24e en plein texte malgré la requête R3 | **Poids du titre** (en réserve depuis le J10) : `tsv` = titre (poids A) + texte ; demande une migration de la table `chunks` sur Neon → spec dédiée, avec mesure avant et après |
| Q077 licenciement pour inaptitude après accident du travail | F133 | Fiche voisine (arrêt maladie), F31225 attendue | Réponse juste sur le fond à vérifier par Pascal |
| Q083 voyage scolaire à l'étranger | F22575 (F1359 citée) | Source principale différente, bonne fiche citée | Ordre des sources |
| Q102 minimum vieillesse (fautes) | F2544 | Fiche voisine (Aspa), F16871 attendue | — |
| Q021, Q055, Q062, Q068, Q074, Q092 | clarification | « À revoir » | Voir « Clarification » |

## Pistes pour plus tard (non faites au J23)

1. **Pages « Dossier » (N367…)** : ne pas les indexer au J23 (décision de la spec). Q052 réussit au final grâce à
   R3 ; à reconsidérer si les questions génériques (« Comment faire une carte grise ? ») restent fragiles sur
   200 questions. Ces pages ne sont que des sommaires de liens : il faudrait les indexer comme des « pointeurs »
   vers leurs fiches, pas comme du texte.
2. Poids du titre dans le plein texte (Q097, Q089) : migration Neon, spec dédiée.
3. Expressions d'urgence relevées dans les candidates J23 (« a avalé » un produit, « ne répond plus », « se jeter
   par la fenêtre », enfance en danger 119) : à décider avec Pascal, avec tests de faux positifs.
4. **Seuil d'alerte de la MAJ** (`maj/quality.py`, `E2E_MIN = 92`) : fixé au J21 sur 50 questions. Sur 122
   questions, le bout en bout fait 88,5 à 90,2 % : le `--e2e` du dimanche aurait alerté à chaque fois. **Décision de
   Pascal (14/12) : seuil abaissé à 88 %** (critère du planning 90 % moins la variation observée d'une mesure à
   l'autre, ≈ 2 points) ; fait, tests à jour.

## Rattrapage (14/12, après la relecture de Pascal) : 200 questions

Pascal a relu les 78 candidates : **78 OK**, sans correction. Ajoutées en fin de fichier : **Q123-Q200, lot `J23`**
(déclaré dans `evals/dataset.LOTS`) ; Q001-Q122 inchangées octet pour octet. `evals check` : 200 questions, 0 erreur ;
normal 105, aidant 45, fautes 29, hors périmètre 21 ; lots J7-J8 50, J22 72, J23 78.

| Mesure | Rapport | Global | J7-J8 | J22 | J23 | Coût |
|---|---|---:|---:|---:|---:|---:|
| Recherche, top 5 (179 comptées) | `2026-12-14_1549_retrieval.md` | 93,3 % | 95,6 % | 93,8 % | 91,4 % | 0,065 $ |
| Référence `maj --nouvelle-reference` | `data/maj/rapports/2026-12-14_1555_retrieval.md` | **92,2 %** | – | – | – | 0,054 $ |
| **Bout en bout** | `2026-12-14_1612_e2e.md` | **90,5 %** (181/200) | 98,0 % | 87,5 % | 88,5 % | 1,00 $ |

Bout en bout par type : normal 85,7 %, aidant 95,6 %, fautes 93,1 %, hors périmètre **21/21** ; 0 chiffre sans
source ; 6 clarifications (3,0 %) ; durée moyenne 6,7 s. Le critère du planning (≥ 90 %) tient sur 200 questions,
avec 1 question de marge ; le seuil d'alerte de la MAJ (88 %) a 5 questions de marge.

### Échecs du lot J23 (bout en bout)

| Question | Obtenu | Classe | Remarque |
|---|---|---|---|
| Q149 RSA et 5 mois au Portugal | « Je n'ai pas trouvé de fiche officielle » | **Aucune fiche à tort** | F994 absente du top 5 en recherche |
| Q165 reprise après 3 mois d'arrêt maladie | « Je n'ai pas trouvé de fiche officielle » | **Aucune fiche à tort** | F144 trouvée en recherche : c'est le reclassement (« aucune pertinente ») ou le modèle qui conclut à tort |
| Q182 opération, qui garde ma mère âgée | « Je n'ai pas trouvé de fiche officielle » | **Aucune fiche à tort** | F33912 absente des 20 candidats (question orale, aucun mot du titre « hébergement temporaire ») |
| Q125 enfant malade, rester à la maison | F36424 (Covid-19 et garde d'enfant) | Fiche voisine, F151 citée | Fiche Covid de 2023 encore en tête |
| Q131 arrivée du Maroc, assurance maladie | F34308 (Puma) | Fiche voisine, défendable | F34308 pourrait devenir acceptable (avis de Pascal) |
| Q132 qui paie l'enterrement | F1451 (compte bancaire et décès) | Fiche voisine, F17059 citée | — |
| Q134 mise dehors par mon copain | F12544 (Violences conjugales) | Fiche voisine, F2003 citée | Lecture « violences » défendable ; aucun bandeau |
| Q154 bébé prématuré, congé | F2265 (Congé de maternité) | Recherche (F35002 au 8e rang) | La question ne dit pas « père » |
| Q158 personne de confiance à l'hôpital | F32748 (Personne de confiance) | **Annotation** | F32748 répond exactement : à mettre en acceptable (avis de Pascal) |

À noter : **3 « aucune fiche » à tort sur 78** (Q149, Q165, Q182), un type d'échec absent des lots précédents, plus
coûteux pour l'usager qu'une fiche voisine. Piste : mesurer combien de fois le reclassement répond « aucune
pertinente » alors que la fiche attendue est dans les 5 premières.

### Urgences du lot J23

Les 6 questions d'urgence passent les contrôles automatiques (les réponses citent le 15, le 112, le 119 ou la
police), mais **4 n'ont pas de bandeau en tête** : Q140 (« a avalé » un produit), Q141 (« ne répond plus »), Q142
(enfant frappé : 119), Q143 (« se jeter par la fenêtre ») ; Q197 (fugue) non plus. Q198 (« nulle part où dormir ce
soir ») a le bandeau 115. Ajouter ces expressions reste à décider (tests de faux positifs à écrire d'abord).

### Échecs de recherche du lot J23 (pour mémoire)

Q136 (F37501 MaPrimeAdapt', acceptable, au 1er rang) et Q139 (F2444 aide sociale à l'hébergement, acceptable, au
1er rang) : les deux doutes d'annotation signalés dans les candidates se confirment ; Q149, Q154, Q181, Q182 : la
fiche attendue est absente ou au-delà du 5e rang.
