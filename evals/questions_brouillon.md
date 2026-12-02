# Questions de test – brouillon (démo du 30/11/2026)

À transformer en entrées de `evals/questions.jsonl` au J7 (fiche attendue + réponse attendue en une phrase).
Résultats obtenus avec la démo naïve (recherche par mots-clés, scratch/demo_question.py).

| # | Question (telle que tapée) | Fiches retenues par la démo | Verdict | Fiche attendue |
|---|---|---|---|---|
| 1 | Je déménage, qui dois-je prévenir ? | F14128 (bonne), F1918, F10720 | Bonne réponse, bien sourcée | F14128 |
| 2 | il y a une erreur dans mn déroulé de carrière sur info-retaite, comment puis-je rectifier sachant que j'ai perdu tous les papiers de justification de cet emploi (mais je dais que mon employer est toujours acif et existe roujours) ? | F36655, F36701 (justice), F12386 | Recherche ratée (fautes de frappe, vocabulaire) ; l'agent dit honnêtement qu'il ne sait pas | F17904 « Je prépare ma retraite » (pas de fiche dédiée à la correction du relevé ; voir aussi F15675, F13845) |
| 3 | Mon voisin fait du bruit la nuit, que faire ? | F76, F1176 (barbecue), F67 | Recherche ratée ; réponse plausible mais sourcée par la fiche barbecue : source hors sujet | F612 « Troubles de voisinage : bruits créés par des comportements anormaux » |
| 4 | Ma mère a 80 ans, a-t-elle droit à une aide pour payer son loyer ? | F1563 (étudiant), F248, F38531 | Réponse acceptable mais fiche principale manquée ; formulation « vous » au lieu de « votre mère » | F38581 (aides pour payer le loyer après 60 ans) ; acceptables : F12006 (APL), F1280 (ALS), F31864 |

Enseignements :
- Gérer les fautes de frappe et le langage courant : reformulation de la question avant la recherche (J6).
- Contrôle de pertinence de la fiche citée (J12).
- Mode aidant : parler de la personne aidée (« votre mère ») quand la question est posée pour un proche.

## Résultats avec la recherche du module B (J6, 02/12/2026)

| # | Fiche attendue trouvée ? | Rang | Commentaire |
|---|---|---|---|
| 1 | Oui (F14128) | 1 | Reformulation correcte |
| 2 | Non (F17904 absente du top 5) | – | Fautes corrigées ; résultats sur la durée d'assurance, pas sur la correction du relevé. À travailler au J10. |
| 3 | Oui (F612) | 1 | La fiche barbecue a disparu |
| 4 | Oui (F38581) | dans le top 5 | pour_un_proche = vrai ; F12006 et F1280 absentes |

Temps de réponse : 1,6 à 3,5 s (première requête plus lente : réveil de Neon).
