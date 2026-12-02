# Questions candidates pour J7 (préparées le 02/12/2026)

But : écrire les 25 premières entrées de `evals/questions.jsonl`.
Les fiches proposées ont été repérées par leur titre dans `data/processed/fiches.jsonl` : **ce sont des pistes, pas des réponses validées.**

Pour chaque question, tu dois :
1. Ouvrir la fiche proposée sur service-public.gouv.fr et vérifier qu'elle répond bien à la question (sinon, chercher la bonne).
2. Noter les fiches acceptables (autres fiches qui répondent aussi correctement).
3. Écrire la réponse attendue en UNE phrase, tirée de la fiche (pas de mémoire).
4. Reformuler la question si elle ne te semble pas naturelle pour ton public.

Types : `normal`, `aidant` (posée pour un proche), `fautes` (fautes de frappe, sans ponctuation).

| # | Question | Thème | Type | Fiche proposée (à vérifier) |
|---|---|---|---|---|
| 1 | Ma carte d'identité expire le mois prochain, comment je la renouvelle ? | Papiers | normal | F21089 Renouvellement de la carte d'identité d'un majeur |
| 2 | jai perdu mon passeport pendant les vacances que faire | Papiers | fautes | F21246 Passeport d'un majeur : renouvellement en cas de perte |
| 3 | Je viens de déménager, comment changer l'adresse sur ma carte grise ? | Véhicule | normal | F12118 Changer l'adresse sur son certificat d'immatriculation |
| 4 | J'ai perdu mon permis de conduire, comment en refaire un ? | Véhicule | normal | F1727 Perte du permis de conduire français |
| 5 | Je suis étudiant, est-ce que je peux avoir les APL pour mon studio ? | Logement | normal | F1563 Un étudiant peut-il bénéficier d'une aide au logement |
| 6 | Je travaille à mi-temps au Smic, ai-je droit à la prime d'activité ? | CAF | normal | F2882 Prime d'activité : salarié ou fonctionnaire |
| 7 | Mon fils de 26 ans n'a plus aucune ressource, peut-il toucher le RSA ? | CAF | aidant | À trouver : fiche principale RSA (F286 RSA jeune actif ne concerne que les 18-25 ans) |
| 8 | C'est la première fois que je dois déclarer mes revenus, comment faire ? | Impôts | normal | F369 Impôt sur le revenu - Première déclaration de revenus |
| 9 | Je veux m'inscrire à France Travail, mon CDD se termine | Emploi | normal | F1636 Chômage : inscription à France Travail |
| 10 | Mon patron me propose une rupture conventionnelle, comment ça se passe ? | Emploi | normal | F19030 Rupture conventionnelle d'un salarié du secteur privé |
| 11 | si je démissionne est ce que jai droit au chomage | Emploi | fautes | F89 Un salarié peut-il percevoir l'allocation chômage en cas de démission ? |
| 12 | j'ai perdu ma carte vitale comment en avoir une nouvelle | Santé | fautes | F265 Carte Vitale |
| 13 | Ma mère a une petite retraite, peut-elle avoir une mutuelle gratuite ? | Santé | aidant | F10027 Complémentaire santé solidaire (ex-CMU-C) |
| 14 | Comment déclarer un médecin traitant ? | Santé | normal | F163 Médecin traitant et parcours de soins coordonnés |
| 15 | Ma femme vient d'accoucher, on a combien de temps pour déclarer la naissance ? | Famille | normal | F961 Déclaration de naissance |
| 16 | Je suis salarié, combien de jours de congé de paternité j'ai droit ? | Famille | normal | F3156 Congé de paternité et d'accueil de l'enfant d'un salarié du secteur privé |
| 17 | Je veux quitter mon appartement, combien de temps de préavis je dois donner ? | Logement | normal | F1168 Préavis et formalités du congé donné par le locataire |
| 18 | Mon propriétaire ne m'a toujours pas rendu ma caution, 3 mois après mon départ | Logement | normal | F31269 Dépôt de garantie dans un bail d'habitation |
| 19 | Comment faire une demande de HLM ? | Logement | normal | F10007 Faire une demande de logement social (HLM) |
| 20 | Je pars à la retraite l'an prochain, comment faire ma demande ? | Retraite | normal | F13941 Comment faire sa demande de retraite lorsqu'on est salarié ? |
| 21 | Mon frère est handicapé et ne peut pas travailler, comment demander l'AAH ? | Handicap | aidant | F12242 Allocation aux adultes handicapés (AAH) |
| 22 | Mon père a 85 ans et ne peut plus vivre seul sans aide, quelles aides existent ? | Autonomie | aidant | F10009 Allocation personnalisée d'autonomie (Apa) |
| 23 | Je dois m'occuper de ma mère malade, est-ce que je peux arrêter de travailler quelque temps ? | Aidants | aidant | F16920 Congé de proche aidant |
| 24 | On me demande un extrait de casier judiciaire pour un emploi, où l'obtenir ? | Justice | normal | F1420 Demande d'extrait de casier judiciaire (bulletin n°3) |
| 25 | Mon père est décédé hier, que dois-je faire en premier ? | Décès | aidant | F909 Déclaration de décès (vérifier s'il existe une fiche « démarches après un décès » plus complète) |

Répartition : 16 normales, 7 aidant, 3 avec fautes ; 12 thèmes. Les 4 questions de `questions_brouillon.md` s'ajoutent (29 au total).

## Format cible de `evals/questions.jsonl` (une ligne par question)

```json
{"id": "Q001", "question": "Ma carte d'identité expire le mois prochain, comment je la renouvelle ?", "theme": "papiers", "type": "normal", "fiches_attendues": ["F21089"], "fiches_acceptables": [], "reponse_attendue": "…une phrase tirée de la fiche…", "comportement_attendu": "repondre"}
```

`comportement_attendu` : `repondre` ou `orienter` (pour les questions hors périmètre du J8).
