# Relecture de la recherche du J22 (à traiter au J23)

Jeu de test : **122 questions** (Q001-Q050 lot `J7-J8` inchangées ; Q051-Q122 lot `J22`, relues par Pascal le
14/12/2026 ; 3 candidates supprimées par Pascal : n° 58, 68, 77 du fichier `questions_candidates_J22.md`).
Fiches de l'archive du **14/12/2026**. Classement proposé par Claude Code ; **les corrections d'annotation demandent
l'accord de Pascal** (colonne « Pascal »), les Q001-Q050 ne sont jamais modifiées.

## Mesures

| Mesure | Rapport | Cache de reformulation | Global (109 comptées) | J7-J8 (45) | J22 (64) | Coût |
|---|---|---|---:|---:|---:|---:|
| `evals retrieval --label "J22 122 questions"` | `evals/rapports/2026-12-14_1150_retrieval.md` | désactivé | 94,5 % | 95,6 % | 93,8 % | 0,039 $ |
| Référence `maj --nouvelle-reference` | `data/maj/rapports/2026-12-14_1159_retrieval.md` | 50 relues, 72 calculées | **92,7 %** | 95,6 % | 90,6 % | 0,035 $ |
| `maj --force` (contrôle, pas d'alerte) | `data/maj/rapports/2026-12-14_1204_retrieval.md` | 122 relues | 93,6 % | – | – | 0,029 $ |

- **Q001-Q050 : 95,6 % dans les deux mesures**, mêmes échecs qu'avant (Q029, Q042, fiche acceptable au rang 1).
- **Q051-Q122 : 90,6 à 93,8 %** selon la reformulation (mesure honnête, rien n'a été réglé). Variabilité : 4 échecs
  communs aux deux mesures ou presque (Q052, Q085, Q104), puis Q095 dans la 1re seulement, Q059, Q089 et Q097 dans
  la 2e seulement. Une question vaut 0,9 point sur 109 : l'alerte de baisse (2 points) correspond à 3 questions.
- Hors périmètre (13) : aucune erreur ; Q120 (météo) n'a pas de reformulation (question brute utilisée), normal.

## Échecs du lot J22 classés

Classes : **A** fiche manquante dans l'index ; **B** mauvaise annotation (correction du jeu avec l'accord de Pascal) ;
**C** vrai défaut de recherche (J23).

| Question | Mesures | Fiches obtenues (top 5, extrait) | Classe | Proposition | Pascal |
|---|---|---|---|---|---|
| Q052 « Comment faire une carte grise ? » (clarification attendue) | échec dans les 2, **aucune acceptable** | F1028 (justifier son domicile), F21814 (2 roues d'occasion), F1478, F1480 | C (et A : dossier N367 non indexé) | Requête trop générique ; le bout en bout du J23 dira si la clarification suffit. Indexer les pages « Dossier » (sommaires) est une piste à discuter, pas une correction du jeu. | |
| Q085 père de 92 ans, carte d'identité | échec dans les 2, F21089 (acceptable) rang 1 | F21089, F37904 (Je vis à l'étranger), F33640, F1887 | C | « Ne peut plus se déplacer » est perdu par la reformulation ; F556 (déplacement d'un agent à domicile) est la bonne réponse, annotation gardée. | |
| Q104 soins en Espagne | échec dans les 2, F213 (acceptable) rang 2 | F2169 (Vacances à l'étranger : comment être bien assuré ?), F213, F1765 | B ou C | F2169 parle-t-elle de la CEAM ? Si oui, l'ajouter aux acceptables ; F34441 reste attendue. | |
| Q095 enfant autiste, aide financière | 1re mesure seulement, F38537 (acceptable) rang 1 | F38537, F24610, F38529 | B | F38537 (« Comment faire si » : enfant reconnu handicapé, aides) mène à l'AEEH : la passer en attendue avec F14809 ? | |
| Q059 mère Alzheimer, protection | 2e mesure seulement, F2120 (acceptable) rang 1 | F2120, F2094, F10507, F39656, F33832 | C (léger) | Toutes les fiches obtenues sont des mesures de protection ; F10424 (comparaison) sort du top 5 selon la requête. Annotation gardée. | |
| Q089 Caf, trop-perçu (fautes) | 2e mesure seulement, **aucune acceptable** | F19778 (RSA), F2882 et 3 autres fiches Prime d'activité | C | La requête « CAF trop perçu remboursement contestation » ramène des prestations, pas F2269 : vrai défaut, à regarder au J23. | |
| Q097 fille de 6 ans gravement malade | 2e mesure seulement, **aucune acceptable** | F151 (enfant malade), F16920 (proche aidant), F32112 (don de jours) | C | La reformulation dit « congé proche aidant » au lieu de « présence parentale » ; F1631 attendue gardée. | |

Aucune fiche attendue n'est absente de l'index (classe A pure) : `evals check` vérifie leur présence dans
`fiches.jsonl` (archive du 14/12/2026).

## À retenir pour le J23

1. Décisions de Pascal sur Q095 et Q104 (annotation), sans toucher à Q001-Q050.
2. Défauts de recherche à étudier : questions d'aidant (top 5 attendue 81,5 % sur le type `aidant` dans la
   référence), reformulation qui perd le détail utile (Q085, Q097), trop-perçu Caf (Q089), question générique (Q052).
3. Bout en bout sur les 122 questions (≈ 0,60 $) ; bandeau d'urgence pour Q066 (malaise, « ne respire plus » :
   le code ne prévoit que violences, sans-abri, suicide).
4. Candidates restantes : aucune ligne en attente dans `questions_candidates_J22.md` (72 OK, 3 supprimées) ;
   la suite vers 200 questions part de zéro.
