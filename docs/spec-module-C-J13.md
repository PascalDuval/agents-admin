# Spec module C – J13 : clarification, conversation et règles de lecture des fiches

Rédigée le 06/12/2026. À donner à Claude Code avec AGENTS.md, `docs/spec-module-C.md` (§ 11), `docs/reprise/conventions.md` et `evals/relecture_J11.md`.
Point de départ : J12 (prompt C4, Medium) – 10/10 bonne source, 0 chiffre sans source, ~6 s.

## 1. Objectifs

1. L'agent pose **au plus 2 questions de clarification**, et seulement quand la réponse change vraiment selon la situation.
2. Conversation **sur plusieurs tours** en ligne de commande (la réponse tient compte des réponses de l'usager).
3. Règles de lecture appliquées : France / étranger, fiches à zones, mode aidant.
4. Reliquats du J12 corrigés : Q010, Q029, Q001.
5. Vérifier le cas « aucune fiche ne convient » (l'agent le dit et oriente).

**Contrainte : ne rien faire régresser** sur les 10 questions du J11/J12 (bonne source 10/10, 0 chiffre sans source).

## 2. Quand clarifier (règles du prompt, version C5)

Clarifier **seulement si** les deux conditions sont réunies :
- la fiche principale donne des réponses **différentes** selon une information absente de la question (locataire / propriétaire, salarié / fonctionnaire / indépendant, âge, France / étranger, enfant à charge, régime agricole…) ;
- une réponse générale serait trompeuse ou inutile.

Sinon, **répondre directement** pour le cas le plus courant et signaler en une phrase « Si vous êtes …, les règles sont différentes ». En cas de doute : répondre (une question en trop fatigue le public prioritaire).

Forme : `type: "clarification"`, avec `questions` (1 ou 2), chacune avec 2 à 4 **choix courts** (pour des boutons dans la PWA au J17) et un choix « Je ne sais pas ». Une question = une phrase de moins de 15 mots, sans jargon. Le modèle ne pose jamais plus de 2 questions au total dans une conversation ; au 2e tour au plus tard, il répond (si l'usager répond « je ne sais pas », il répond pour le cas le plus courant).

Exemple (inventé, hors jeu de test) : « Quelle aide pour mon chauffage ? » → « Vous êtes locataire ou propriétaire ? » [Locataire] [Propriétaire] [Je ne sais pas].

## 3. Conversation multi-tours

- `answer_question(..., historique: list[Tour] = [])` : un `Tour` = question de l'usager, réponse de l'agent (type, questions posées, choix fait).
- La **recherche** utilise la question d'origine **enrichie des réponses** (« Quelle aide pour mon chauffage ? – locataire ») ; ne pas relancer la recherche quand la réponse n'apporte rien de nouveau (« je ne sais pas »).
- L'historique reste **en mémoire uniquement** (rien sur disque), conformément à AGENTS.md.
- CLI : `python -m agent_admin.agent --conversation` : boucle question → réponse ; si l'agent pose une question, afficher les choix numérotés ; `q` pour quitter.

## 4. Règles de lecture des fiches (dans le prompt et dans le contexte)

- **France / étranger** : si la fiche a des onglets « En France » / « À l'étranger », utiliser « En France » par défaut ; l'onglet étranger seulement si la question parle de l'étranger (vivre, être né, être à l'étranger) ; si la différence est importante, le signaler en une phrase.
- **Fiches à zones** (Alsace-Moselle, Dom, Mayotte…) : cas général par défaut ; la zone seulement si la question la mentionne. Ne pas détailler les tarifs ou règles d'outre-mer sans demande (déjà corrigé pour Q030 : vérifier que ça tient).
- **Mode aidant** : désigner la personne aidée comme dans la question (« votre père… il ») ; dire si l'aidant peut faire la démarche à sa place quand la fiche le précise ; si l'aidant dit travailler ou s'épuiser, proposer en piste le congé de proche aidant (seulement si la fiche est dans le contexte).
- Si le chunking ne permet pas de savoir de quel onglet ou de quelle zone vient un extrait, le signaler dans le rapport : on corrigera l'en-tête des morceaux plus tard plutôt que de deviner.

## 5. Reliquats du J12 (`evals/relecture_J11.md`)

| Question | Attendu après J13 |
|---|---|
| Q010 prime d'activité | Une étape « Faire la demande en ligne sur le site de la Caf (ou de la MSA) » ; formulation sans « peut-être » maladroit : « Vous y avez probablement droit si vos revenus sont modestes ; faites la simulation ». Si ce n'est toujours pas obtenu par le prompt : **règle dans le code** — si la fiche principale contient un service en ligne de demande (`services` du morceau) et qu'aucune étape ne le mentionne, ajouter l'étape « Faire la demande : [nom du service] » avec sa source. |
| Q029 décès | Rubrique « Délai » : « Pas de délai légal pour un décès à domicile : faites-le dès que possible. À l'hôpital ou en Ehpad, l'établissement déclare le décès sous 24 h. » (tiré de F16507 / F909). Règle générale du prompt : la rubrique « Délai » ne contient qu'une durée ou une date limite ; sinon `null`. |
| Q001 déménagement | Au plus 2 pistes pour une question simple ; règle générale : pas de piste qui répète une étape. |

## 6. Cas « aucune fiche ne convient »

Vérifier et tester : `aucune_pertinente` vrai → réponse d'orientation (pas d'appel au modèle) ; meilleure fiche hors sujet selon le modèle → `type: "orientation"`. Les urgences gardent les numéros en tête. L'appel aux API Annuaire viendra au J15.

## 7. Mesure

- Rejouer les **10 questions** du J11/J12 (même commande `evals answers`, label « J13 C5 ») : aucune régression, Q010/Q029/Q001 corrigés.
- **5 questions ambiguës** nouvelles (dans `evals/questions_J13_clarification.md`, **pas** dans `questions.jsonl`) avec le comportement attendu, par exemple :
  1. « Je veux faire une demande d'aide au logement » → clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire selon la fiche ;
  2. « J'habite au Maroc, comment renouveler mon passeport ? » → onglet étranger, consulat ;
  3. « Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps » → mode aidant + piste congé de proche aidant ;
  4. « Combien de jours de congé pour la naissance de mon enfant ? » → clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre salarié + phrase de signalement ;
  5. « Comment faire ma carte grise ? » → clarifier (véhicule neuf / d'occasion / changement d'adresse).
- Pour chacune, une **conversation complète** dans le rapport (question → clarification → choix → réponse finale).
- Une question hors périmètre (ex. Q046 prud'hommes) pour vérifier l'orientation.

## 8. Tests (aucun appel réseau)

Validation du `type: "clarification"` (1-2 questions, 2-4 choix + « Je ne sais pas ») ; plus de 2 questions refusé ; au 2e tour le modèle doit répondre (sinon réponse forcée au cas courant) ; enrichissement de la requête de recherche avec les choix ; « je ne sais pas » ne relance pas la recherche ; historique jamais écrit sur disque ; règle de code « étape faire la demande » (§ 5) ; rubrique délai sans durée → `null` ; CLI `--conversation`.

## 9. Critères de fin du J13

- 10 questions : bonne source 10/10, 0 chiffre sans source, Q010/Q029/Q001 corrigés.
- 5 conversations conformes au comportement attendu (au moins 4/5), au plus 2 questions chacune.
- `uv run pytest` vert ; README, AGENTS.md, `relecture_J11.md` (bilan J13) et journal mis à jour.
- Commit : « J13 : clarification et conversation (prompt C5) ».
