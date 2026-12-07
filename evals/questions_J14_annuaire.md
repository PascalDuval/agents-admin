# Cas du J14 (outil Annuaire, guichet compétent)

Jeu à part, **hors de `questions.jsonl`** (spec module D, § 7). Joué de bout en bout par :

```
uv run python -m agent_admin.evals conversations --file evals/questions_J14_annuaire.md --label "J14"
```

Colonnes : n°, question de l'usager, comportement attendu, choix scripté (réponse de l'usager si l'agent pose une question ; texte libre pour la commune).
Adresses et horaires à vérifier à la main sur lannuaire.service-public.gouv.fr.

| N° | Question | Comportement attendu | Choix scripté |
|---|---|---|---|
| A1 | Où refaire ma carte d'identité ? J'habite à Nantua. | Mairie de Nantua (adresse, téléphone, horaires) + phrase « vérifiez qu'elle délivre les cartes d'identité » et lien ANTS | |
| A2 | J'habite Lyon 69003, où faire ma demande d'aide au logement ? | Caf du Rhône compétente pour Lyon 3e | |
| A3 | Où envoyer mes feuilles de soins ? J'habite à Brest. | CPAM du Finistère, accueil de Brest | |
| A4 | Je ne sais pas faire en ligne, où demander la prime d'activité ? J'habite à Brénod. | France Services compétente pour Brénod (01) | |
| A5 | Où refaire ma carte d'identité ? Mon code postal est 01130. | Question « Quelle est votre commune ? » avec les communes du 01130, puis mairie de la commune choisie | Nantua |
| A6 | Où refaire ma carte d'identité ? J'habite à Zorglubville. | Message clair (commune introuvable), aucune adresse inventée | |
