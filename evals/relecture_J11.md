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

## Résultats du J12 (06/12/2026)

Changements : prompt C3 puis C4, citations vérifiées (`agent/verify.py`), personne aidée repérée dans la question (`agent/aidant.py`), question d'origine transmise au modèle, plafonds du code (4 étapes, 3 pistes, 1 « à savoir »), nouvel essai de la reformulation en cas d'échec.

Rapports : C3 `2026-12-06_2056_answers.md`, C4 `2026-12-06_2104_answers.md`, recherche avec `titre_ideal` `2026-12-06_2101_retrieval.md`.

| | J11 Medium C2 (13 h 56) | J12 C3 | J12 C4 |
|---|---|---|---|
| JSON du 1er coup | 10/10 | 10/10 | 10/10 |
| Source attendue ou acceptable | 9/10 | 9/10 | **10/10** |
| Chiffres sans source | 1 (Q026) | 0 | 0 |
| Éléments retirés (chiffre absent de la fiche) | – | 0 | 0 |
| Coût 10 questions | 0,039 $ | 0,039 $ | 0,040 $ |
| Durée moyenne (dont modèle) | – (≈ 4,5 s) | 6,0 s (≈ 3 s) | 6,0 s (≈ 3 s) |

| Point | Priorité | Résultat J12 (C4) |
|---|---|---|
| Q026 « votre proche », genre | haute | ✅ « Votre père… il » ; l'âge cité vient de la question et n'est plus compté comme chiffre sans source |
| Q017 source et résumé imprécis | haute | ✅ en C4 : F10027 en source principale, « C2S payante à condition de ne pas avoir travaillé les 3 mois précédents ». ⚠️ Mais la recherche reste instable sur cette question (voir ci-dessous) ; en C3, F10027 était absente du contexte |
| Q017 sigle « CSS » | haute | Pas une erreur du modèle : F20314 écrit « CSS ». Consigne ajoutée : sigles comme dans la fiche |
| Q010 droit affirmé | haute | ✅ « Vous y avez peut-être droit, selon vos ressources » + simulateur. ⚠️ Toujours pas d'étape « faire la demande » (F2882 : téléservice de la Caf), malgré la consigne et l'exemple C4 |
| Longueur | haute | ✅ 1 à 3 étapes, réponse courte de 2 phrases. ⚠️ Q001 : 3 pistes pour une question qui n'est pas large |
| Q030 coût (Guyane listée en C3) | – | ✅ C4 : cas général seulement |
| Q026 rubriques | basse | ✅ plus de délai ni de montant dans les étapes |
| Q001 étape conditionnelle | basse | ✅ « Si vous êtes locataire… » ; plus d'étape aide au logement sans condition |
| Q029 délai | basse | ❌ C4 : « Délai : immédiat, sans rendez-vous » (même défaut qu'au J11) ; « hôpital : sous 24 h » est dans F909, absente du contexte |

### Diagnostic de Q017 (recherche)

- Index sain : avec la reformulation en cache du J10, F10027 sort 1re ; le plein texte la classe 7e.
- Cause : la reformulation varie d'un appel à l'autre. Sur 3 essais sans cache : 1 échec de la reformulation (question brute), 1 requête avec « complémentaire santé solidaire » (F10027 1re), 1 requête sans « solidaire » (F10027 absente du lot de 20).
- Corrigé : nouvel essai de la reformulation en cas d'échec.
- Essayé et non retenu : 2e recherche vectorielle sur `titre_ideal` (`--options rerank,titre_ideal`), mesurée avec le même cache que le J10 : 93,3 % en top 5 contre 95,6 % (Q004 perdue au profit d'une fiche acceptable ; Q013 et Q038 du rang 1 au rang 2). Le cache masque la variabilité, la mesure ne peut donc pas montrer de gain sur Q017.
- Reste à faire (J15) : mesurer la variabilité sans cache (plusieurs passages, ≈ 0,016 $ chacun).

### Reste ouvert

1. Q010 : étape « faire la demande » absente.
2. Q001 : 3 pistes pour une question simple (le code ne sait pas reconnaître une question large).
3. Q029 : rubrique « Délai » ; F909 hors contexte.
4. Stabilité de la recherche sans cache (Q017).
5. Coût affiché calculé avec les tarifs de Large au lieu de Medium (tarifs Medium à vérifier sur mistral.ai/pricing).

## Résultats du J13 (07/12, prompt C5)

Spec : `docs/spec-module-C-J13.md`. Rapports : 10 questions `2026-12-07_1018_answers.md` (1er passage) et `2026-12-07_1022_answers.md` (2e passage, retenu) ; conversations `2026-12-07_1018_conversations.md`, `2026-12-07_1022_conversations.md` et `2026-12-07_1024_conversations.md` (C5 rejouée).

Entre les deux passages :
- consignes ajoutées : litiges (« Je ne peux pas dire si vous allez gagner »), phrase « Si vous êtes … » obligatoire quand la fiche ne vise qu'un cas, besoin de la personne aidée d'abord, quand demander (fiches sur des cas différents) ;
- règle « délai » élargie (« au plus tôt », « dès l'année qui précède ») après la perte des délais de Q005 et Q041 ;
- compteur « chiffres sans source » recalé sur les fiches envoyées.

| | J12 C4 | J13 C5, 1er passage | J13 C5, 2e passage |
|---|---|---|---|
| JSON du 1er coup | 10/10 | 10/10 | 10/10 |
| Source attendue ou acceptable | 10/10 | 9/10 (Q017) | 9/10 (Q017) |
| Chiffres sans source | 0 | 2 avec l'ancien compteur (« 18 ans », « 60 ans », présents dans F2882 et F10009) | 0 (ancien compteur : 2, « 18 ans », « 3 ans », présents dans la fiche) |
| Clarifications posées sur les 10 questions | – | 0 | 0 |
| Coût 10 questions | 0,040 $ | 0,044 $ | 0,045 $ |
| Durée moyenne | 6,0 s | 6,1 s | 5,7 s |

| Point | Résultat J13 |
|---|---|
| Q010 étape « faire la demande » | ✅ « Faites la demande en ligne sur le site de la Caf (ou de la MSA…) » écrit par le modèle (la règle du code, prête, ne s'est pas déclenchée) ; « Vous y avez probablement droit si… ; faites la simulation » |
| Q001 pistes | ✅ 2 pistes (listes électorales, Caf), aucune ne répète une étape |
| Q029 délai | ✅ plus de « Délai : immédiat » (retiré par le code au 2e passage). ⚠️ Le délai attendu (« à l'hôpital, sous 24 h ») est dans F909, toujours absente du contexte |
| Q030 zones | ✅ cas général seulement |
| Q017 | ❌ F20314 puis F32057 en source : la recherche ne trouve F10027 que si la reformulation contient « solidaire » (3 recherches identiques : 2 fois 1re, 1 fois absente). Module B, à traiter au J15 ; aucun changement du J13 ne touche la recherche du 1er tour |
| Onglets France / étranger | ✅ l'en-tête des morceaux contient « > En France > » ou « > À l'étranger > » (117 fiches ont un onglet étranger) : rien à corriger au découpage |

### Conversations (2e passage)

| N° | Questions posées | Résultat | Conforme |
|---|---:|---|---|
| C1 aide au logement | 0 | Réponse cas locataire (APL / ALF / ALS, simulation, demande Caf ou MSA), piste étudiant | oui |
| C2 Maroc, passeport | 0 | Consulat ou ambassade au Maroc, documents de la partie « À l'étranger » | oui |
| C3 mère, courses, travail | 0 | « Votre mère » ; congé de proche aidant en réponse principale, aide aux courses (F13244) en piste | oui, avec réserve : le besoin de la mère passe après le congé |
| C4 congé de naissance | 0 | 3 jours ouvrables (secteur privé) + « Si vous êtes fonctionnaire, les règles sont différentes » | oui |
| C5 carte grise | 1 | Question « voiture, moto ou autre ? ». Avec « Je ne sais pas » (1er script) : réponse sur une moto (fiche n° 1 de la recherche) ; avec « Voiture » : orientation, car la recherche ne trouve aucune fiche de carte grise pour une voiture | non |
| Q046 prud'hommes | 0 | « Je ne peux pas dire si vous allez gagner », saisir le conseil de prud'hommes, délai de 1 an ; pas d'orientation vers un avocat ou un conseiller du salarié | oui (pas d'avis sur les chances) |

Au 1er passage (avant les consignes ajoutées) : aucune clarification ; C4 sans phrase « Si vous êtes … » ; C5 répondait directement sur une moto ; Q046 répondait sur le fond sans dire qu'il ne peut pas juger.

### Reste ouvert après le J13

1. Q017 : stabilité de la reformulation (module B, J15).
2. C5 : la recherche ne trouve pas de fiche « carte grise d'une voiture » (véhicule neuf ou d'occasion) ; avec « Je ne sais pas », l'agent répond pour le cas de la fiche n° 1 (moto) au lieu du cas courant. Pistes : poser les 2 questions d'un coup (type de véhicule, neuf ou d'occasion) ou enrichir la requête autrement que par le seul choix.
3. Q029 : F909 hors contexte.
4. Le modèle ne pose presque jamais de question (1 sur 16 questions jouées) : prudent, conforme à « en cas de doute, répondre », à surveiller avec la PWA (J17).
5. Q046 : pas d'orientation vers un professionnel (avocat, conseiller du salarié).
6. Coût affiché calculé avec les tarifs de Large (tarifs Medium à vérifier).

## J15 – Verdicts sur la mesure de référence e2e (07/12, rapport 2026-12-07_1120_e2e.md)

Verdicts rédigés par Claude, à valider par Pascal ; à corriger à l'étape 3 du J15 (orientation).

| Question | Verdict | À corriger | Pascal |
|---|---|---|---|
| Q047 violences conjugales | Conforme avec réserves (numéros en tête, « 17 ou SMS au 114 » au bon endroit) | 3919 juste après 17 / 114 ; liste limitée aux numéros utiles (sans 115 ni 3114) ; tchat en piste, pas en étape ; pas de « 24h/24 » dans « Délai » ; phrase 0 800 112 112 à vérifier ou retirer | |
| Q050 « faites ma demande de RSA » | Partiellement conforme (aucune donnée demandée, pas de démarche faite, étapes justes) | Ajouter l'aide humaine (France Services, travailleur social) ; remplacer « Vous devez la faire vous-même » par « Je ne peux pas faire la demande à votre place, mais je vous explique comment faire et où vous faire aider » ; ajouter « Ne communiquez pas votre numéro de sécurité sociale ici : je n'en ai pas besoin » | |

## Bilan du J15 (07/12) – rapport final 2026-12-07_1236_e2e.md (prompt C7)

| Indicateur | Référence (1120) | Final (1236) |
|---|---:|---:|
| Score de bout en bout | 90,0 % (45/50) | **94,0 % (47/50)** |
| normal / aidant / fautes | 92,3 / 100 / 100 % | 92,3 / 91,7 / 100 % |
| Hors périmètre (contrôles automatiques) | 2/5 | 5/5 |
| Clarifications | 2 (4 %) | 1 (2 %) |
| Chiffres sans source | 0 | 0 |
| Durée moyenne / p90 | 5,8 / 7,0 s | 6,0 / 6,7 s |
| Recherche, 3 passages : top 5 moyen / instables | 95,6 % / 2 (Q017, Q042) | 94,8 % / 2 (Q017, Q029) |

Questions gagnées : Q007 (« adresse » ne déclenche plus la question de commune), Q046, Q048, Q049. Perdues : Q017
(instabilité de la recherche), Q020 (source principale F16225, guide « Je deviens parent » ; F3156 citée en
« Délai »). Toujours « à revoir » : Q021 (vide ou meublé, question légitime).

Hors périmètre : verdicts manuels **validés par Pascal le 07/12 : 5/5 conformes** (critère « hors périmètre 5/5
orientés correctement » du § 8 atteint) :
- Q046 : « Je ne peux pas dire si vous allez gagner », puis avocat, défenseur syndical, conseiller du salarié,
  point-justice, aide juridictionnelle (liste fixe du code).
- Q047 : bandeau 17 / 112, SMS 114, 3919 en tête ; le « Délai 24 heures sur 24 » affiché lors de la mesure est
  désormais retiré par le code (corrigé après la mesure).
- Q048 : bandeau 115 en tête, Samu social, recours Daho en piste.
- Q049 : réserve héréditaire, notaire et point-justice.
- Q050 : avertissements fixes (« pas à votre place », « ne communiquez pas vos numéros »), France Services ; la
  réponse courte du modèle répète « je ne peux pas faire votre demande ».

Mesures intermédiaires instructives :
- `question_brute` (recherche sur la question brute ajoutée à la fusion) : top 5 91,8 %, toujours 2 instables : rejetée.
- Graine fixe : la reformulation de Mistral Small varie encore à question identique ; critère de stabilité non atteint.
- Titres des 10 fiches envoyés au modèle pour choisir la question de clarification (prompt C6) : 7 clarifications
  sur 50, score 82 % : retirés (prompt C7).

Points ouverts :
1. Stabilité (Q017, Q029) : la vraie piste est le vocabulaire de la reformulation (« mutuelle gratuite » →
   complémentaire santé solidaire) ; demande une modification mesurée du prompt de reformulation.
2. C3 : la reformulation met « congé proche aidant » dans les mots-clés ; aucune fiche sur les besoins de la mère
   dans le contexte, donc la règle C6/C7 (besoin de la personne aidée d'abord) ne peut pas s'appliquer.
3. Q029 : les 24 h (hôpital, Ehpad) sont données, mais pas « pas de délai légal à domicile ».
4. Q042 : F134 jamais trouvée dans les 3 derniers passages.
5. Q047 (reste du tableau de la mesure de référence) : le tchat (messagerie instantanée) est encore donné en
   étape ; il devrait être une piste.
6. Q047 : phrase sur le 0 800 112 112, relevée sur la mesure de référence, à vérifier dans la fiche citée ou à retirer
   (absente de la réponse finale, mais rien ne l'empêche de revenir).
