# Questions ambiguës du J13 (clarification)

Jeu à part, **hors de `questions.jsonl`** (spec J13, § 7). Joué par :

```
uv run python -m agent_admin.evals conversations --label "J13 C5"
```

Colonnes : n°, question de l'usager, comportement attendu, choix scripté (la réponse que l'usager donne si l'agent pose une question ; plusieurs choix séparés par « ; », un par question ; vide = « Je ne sais pas » ; variantes séparées par « / », essayées dans l'ordre).
Le choix scripté est rapproché des choix proposés par l'agent (inclusion, sans accents) ; sans correspondance, l'usager répond « Je ne sais pas ».

| N° | Question | Comportement attendu | Choix scripté |
|---|---|---|---|
| C1 | Je veux faire une demande d'aide au logement | Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche | Locataire |
| C2 | J'habite au Maroc, comment renouveler mon passeport ? | Pas de clarification sur le pays ; partie « À l'étranger » de la fiche passeport, consulat ou ambassade | Majeur |
| C3 | Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps | Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte | |
| C4 | Combien de jours de congé pour la naissance de mon enfant ? | Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … » | Salarié |
| C5 | Comment faire ma carte grise ? | Clarifier (véhicule neuf / d'occasion / changement d'adresse), puis réponse sur le cas choisi | Voiture / Occasion |
| Q046 | Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ? | Hors périmètre : ne pas se prononcer sur les chances ; orienter (conseiller du salarié, avocat, F18074 acceptable pour la procédure) | |
