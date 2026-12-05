# Relecture des réponses du J11 (à traiter au J12)

Rapport relu : `evals/rapports/…_answers.md` du 05/12/2026 13:36 (label « J11 : 10 questions, Q005/Q027/Q029 relancées »), prompt C1.
Remarques de Claude (pilotage) ; **les points « à vérifier » doivent être confirmés par Pascal sur service-public.gouv.fr**. Colonne « Pascal » : validée par Pascal le 05/12/2026.

## Problèmes techniques (à régler avant / pendant le J12)

| # | Constat | Action |
|---|---|---|
| T1 | Mistral Large produit 1 800 à 4 300 tokens pour ~300 mots visibles → 15 à 57 s, 2 timeouts (Q005, Q027) | Vérifier si Large 4 raisonne (réflexion cachée) et la désactiver ; `max_tokens` 1 200 ; comparer Large / Medium / Small (objectif < 10 s pour le modèle) |
| T2 | Bornes du format non respectées : « à savoir » 3 à 5 éléments au lieu de 2 (Q010, Q017, Q026, Q045) | Format allégé + rappel dans le prompt ; le code tronque déjà, mais le modèle doit respecter la consigne |

## Problèmes de contenu (exemples pour le contrôle du J12)

| Question | Constat | Type d'erreur | Pascal |
|---|---|---|---|
| Q026 (père de 85 ans) | « Votre proche » puis « vérifiez qu'**elle** a au moins 60 ans » : la personne aidée est un homme (« votre père… il »). | Mode aidant : genre / désignation de la personne aidée || OK, à corriger – haute |
| Q026 | Étapes 3 et 4 ne sont pas des étapes (un délai d'accusé de réception, un montant d'Apa forfaitaire d'urgence). | Mauvaise rubrique || OK, à corriger – basse |
| Q017 (mutuelle de la mère) | 2e phrase de la réponse courte : « Si elle perçoit l'Aspa, elle aura une C2S payante ». **Vérifié sur F10027** : la fiche dit « accès facilité à la C2S payante, à condition de ne pas avoir travaillé au cours des 3 mois précédents ». La phrase est donc imprécise (elle omet « facilité » et la condition) et laisse croire que la mère est exclue de la C2S gratuite. La piste « Si elle perçoit l'Aspa » plus bas est, elle, correcte. | Résumé imprécis (condition omise) || OK, à corriger – haute |
| Q029 (décès du père) | Rubrique « Délai » : « La déclaration est immédiate et se fait sans rendez-vous ». **Vérifié sur F16507 et F909 : ce n'est pas une erreur de fait** (la fiche dit « gratuite et immédiate, sans rendez-vous »), contrairement à ce que Claude pensait. Mais ce n'est pas un délai : la fiche dit qu'il n'y a **pas de délai légal pour un décès à domicile** (« dès que possible ») et que **l'hôpital ou l'Ehpad déclare le décès dans les 24 h**. | Mauvaise rubrique / information utile omise || OK, à corriger – basse |
| Q029 | Source principale = F16507 (guide) au lieu de F909 (fiche « Déclaration de décès ») ; acceptable, mais le délai précis est dans F909. | Choix de la source principale || Acceptable : F16507 convient (contient l'information) |
| Q010 (prime d'activité) | « Oui, vous pouvez bénéficier… » : trop affirmatif ; dire « vous y avez probablement droit selon vos ressources ; faites la simulation ». | Réponse qui affirme un droit sans connaître la situation || OK, à corriger – haute |
| Q001 (déménagement) | Étape 3 « demandez une nouvelle aide au logement » : seulement si on en touche une. | Condition omise || OK, à corriger – basse |
| Toutes | Réponses trop longues pour le public prioritaire (Q001 : 5 étapes + 3 pistes + 2 « à savoir »). | Longueur / lisibilité || OK, à corriger – haute |

## Bonnes réponses (référence de ton et de forme)

Q030 (passeport), Q041 (vote par procuration en mode aidant), Q045 (maternelle, question avec fautes) : sources justes, étapes concrètes, ton adapté.

## À retenir pour le J12

1. Chaque affirmation (délai, montant, condition) doit être **dans l'extrait cité**, avec ses conditions : contrôle automatique (Q017).
2. Ne pas affirmer un droit quand il dépend de conditions non connues (Q010, Q001).
3. Mode aidant : reprendre la désignation et le genre de la personne aidée tels que la question les donne (Q026).
4. Rubriques respectées : une étape est une action, un délai est un délai (Q026, Q029).
5. Rejouer ces 8 questions + Q005 et Q027 après correction et comparer.

## Complément : mesures C2 (05/12, 13 h 53 – 13 h 58)

Prompt C2 (format allégé), `max_tokens` 1 200, délai 45 s, réflexion désactivée.

| Modèle | JSON 1er coup | Bonne source | Chiffres sans source | Temps modèle (moy.) | Coût 10 q. |
|---|---|---|---|---|---|
| Large (réflexion « low ») | 0/10 – erreur 400 de l'API à chaque appel | – | – | – | – |
| **Medium 3.5** | 10/10 | **9/10** | 1 (Q026) | **≈ 4,5 s** | 0,039 $ |
| Small 4 | 10/10 | 8/10 | 1 (Q026) | ≈ 3,5 s | 0,043 $ |

Décision (Pascal + Claude, 05/12) : **Medium devient le modèle de réponse par défaut** (Large : 15-57 s, et erreur 400 avec la réflexion réglée sur « low », à examiner plus tard seulement si la qualité de Medium ne suffit pas).

Constats sur les réponses Medium, à ajouter au J12 :

| Question | Constat | Priorité |
|---|---|---|
| Q017 | Source principale F20314 (mutuelle en général) au lieu de F10027 (C2S) ; sigle « CSS » au lieu de « C2S » ; « Où s'adresser » mélange banques, mutuelles, Caf et CPAM. | haute |
| Q026 | Toujours « votre proche » au lieu de « votre père » (mode aidant). 1 chiffre sans source. | haute |
| Q010 | « Oui, vous pouvez peut-être » : maladroit ; plus aucune étape « faire la demande » (réponse incomplète). | haute |
| Q029 | « La déclaration doit être faite sans délai » : acceptable, mais manque « l'hôpital ou l'Ehpad déclare sous 24 h ». | basse |
| Toutes | Longueur nettement meilleure qu'avec C1. | – |
