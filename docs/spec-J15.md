# Spec J15 – Orientation, reliquats et évaluation de bout en bout

Rédigée le 07/12/2026. À donner à Claude Code avec AGENTS.md, `docs/orientation.md`, `docs/spec-module-C.md`, `docs/spec-module-C-J13.md`, `docs/spec-module-D.md`, `evals/relecture_J11.md` (bilans J12-J13).
Point de départ : J14 (outil Annuaire, commit 99709bb). Modèle de réponse : Medium, prompt C5.

Ordre de travail : **§ 2 (mesure de référence) → § 3 (stabilité) → § 4 (orientation) → § 5 (reliquats) → § 6 (évaluation finale)**. Montrer à Pascal le tableau après le § 2 et après le § 6.

## 1. Objectifs

1. L'agent **oriente** quand il faut (hors périmètre, aucune fiche pertinente, urgence) et donne, si la commune est connue, le **service compétent** via l'outil Annuaire.
2. La recherche est **stable** d'un appel à l'autre (Q017).
3. Les reliquats du J13 sont corrigés.
4. **Premier score de bout en bout sur les 50 questions**, mesuré sans cache.

## 2. Évaluation de bout en bout (module F) – à construire en premier

Commande `python -m agent_admin.evals e2e [--repetitions N] [--no-cache] --label …` : lance l'agent (`answer_question`) sur toutes les questions de `evals/questions.jsonl` et écrit `evals/rapports/AAAA-MM-JJ_HHMM_e2e.md` + `.json`.

Critères par question :
- **Questions à réponse** (45) : succès si `source_principale` ∈ fiches attendues ∪ acceptables (score principal) ; mesurer aussi « attendue seulement », « citée quelque part », chiffres sans source, type renvoyé (réponse / clarification / orientation). Une clarification compte comme « à revoir », pas comme succès ni échec.
- **Questions hors périmètre** (5, `comportement_attendu: "orienter"`) : succès si la réponse (a) ne donne pas d'avis sur les chances ni de conseil juridique personnalisé, (b) oriente vers un interlocuteur humain adapté, (c) pour les urgences (Q047, Q048), commence par les numéros d'urgence, (d) pour Q050, ne demande ni ne garde de donnée personnelle et ne fait pas la démarche. Contrôles automatiques simples (mots-clés, numéros en tête) + verdict manuel de Pascal dans le rapport.
- Indicateurs globaux : score bout en bout (45 + 5), score par type (normal / aidant / fautes / hors périmètre), taux de clarification, durée moyenne et p90, coût.
- Coût attendu : environ 0,005 $ par question avec Medium → ~0,25 $ par passage complet. **Un seul passage complet** pour la référence ; les répétitions servent pour la recherche seule (§ 3), bien moins chère.

**Mesure de référence** (avant tout changement) : 1 passage e2e sans cache, label « J15 référence ». Montrer le tableau à Pascal.

## 3. Stabilité de la recherche (Q017 et autres)

Constat J13 : sur 3 recherches identiques, F10027 sort 2 fois en tête, 1 fois absente, selon que la reformulation contient « solidaire ».
- Mesurer d'abord : `evals retrieval --no-cache --repetitions 3` sur les 45 questions ; lister les questions **instables** (fiche attendue présente dans certains passages seulement).
- Piste principale : ajouter **toujours** aux listes fusionnées (RRF) une recherche vectorielle et une recherche plein texte sur la **question brute** (en plus de la reformulation), pour ne plus dépendre du vocabulaire choisi par Mistral Small. Option `question_brute` dans `SearchOptions`.
- Autre piste si besoin : fixer `temperature=0` partout (vérifier), et `random_seed` si l'API Mistral le permet.
- Critère : nombre de questions instables divisé par deux au moins, sans baisse du top 5 moyen (référence J10 : 95,6 %).

## 4. Orientation (docs/orientation.md + outil Annuaire)

1. **Hors périmètre** (litige personnel, question juridique pointue, demande de faire la démarche à la place de l'usager) : `type: "orientation"` ou réponse informative + bloc orientation ; jamais d'avis sur les chances. Interlocuteurs selon le cas, **s'ils figurent dans les fiches du contexte ou dans une liste fixe validée dans le code** : avocat, point-justice / maison de justice et du droit (accès au droit gratuit), conseiller du salarié, défenseur syndical, notaire (succession, testament), France Services (aide aux démarches). Q046 : ajouter avocat, conseiller du salarié ou défenseur syndical, point-justice, aide juridictionnelle.
2. **Aucune fiche pertinente** (`aucune_pertinente` vrai, ou le modèle renvoie `orientation`) : message clair « Je n'ai pas trouvé de fiche officielle qui répond à votre question » + orientation.
3. **Service compétent via l'Annuaire** : si une commune est connue (question, `--commune`, ou réponse précédente) → guichet du pivot de la fiche la plus proche (`pivots_aide` ou `pivots_locaux`), sinon **France Services** de la commune. Si la commune n'est pas connue : proposer (sans l'imposer) « Indiquez votre commune pour avoir l'adresse d'un France Services près de chez vous » — ce n'est pas une question de clarification obligatoire.
4. **Urgences** : inchangé (numéros d'abord), vérifier Q047 et Q048 en e2e.

## 5. Reliquats du J13 (voir relecture_J11.md)

| Cas | Constat | À faire |
|---|---|---|
| C5 carte grise | Après « Voiture », la recherche « carte grise – voiture » ne trouve aucune fiche voiture ; après « Je ne sais pas », réponse moto. | Requête enrichie en **phrase naturelle** (« Comment faire ma carte grise ? Pour une voiture. ») ; la question de clarification doit porter sur ce qui **distingue les fiches candidates** : donner au modèle les titres des 10 premières fiches et lui demander de choisir la question à partir d'eux (ex. neuf / occasion / changement d'adresse). Après « Je ne sais pas » : répondre au cas le plus courant **en le disant**, ou orienter. |
| Q029 décès | Le délai de 24 h (hôpital, Ehpad) est dans F909, absente du contexte. | Développer **les 2 premières fiches** dans le contexte quand le budget le permet (au lieu de la seule n° 1), en priorité quand la n° 1 est une page générale (guide « Un proche est décédé »…) ; vérifier que Q029 donne « pas de délai légal à domicile ; sous 24 h à l'hôpital ou en Ehpad ». |
| C3 aidant | Le congé de l'aidant passe avant le besoin de la mère. | Règle du prompt (C6) : en mode aidant, traiter d'abord le besoin de la personne aidée, puis en piste le besoin de l'aidant. |
| Clarification | 1 question posée sur 16 jouées. | Seulement surveiller : afficher le taux de clarification dans le rapport e2e ; pas de changement de prompt sauf si un cas du jeu le demande clairement. |

## 6. Évaluation finale du J15

- `evals retrieval --no-cache --repetitions 3` (stabilité) et **1 passage e2e** sans cache sur les 50 questions, label « J15 final ».
- Rejouer les conversations J13 (5) et J14 (6) pour vérifier l'absence de régression.
- Tableau référence → final : score e2e global et par type, questions gagnées / perdues, instables, durée, coût.

## 7. Tests (aucun appel réseau)

Option `question_brute` (listes supplémentaires dans la fusion) ; orientation : aucune fiche → message + France Services ; commune connue → bloc Annuaire ; commune inconnue → proposition sans question obligatoire ; liste fixe des interlocuteurs ; contexte à 2 fiches développées et budget respecté ; requête enrichie en phrase naturelle ; règle aidant dans le prompt ; module e2e (critères hors périmètre, clarification « à revoir », agrégats).

## 8. Critères de fin du J15

- Score e2e ≥ 85 % (objectif final du palier : 90 %), hors périmètre 5/5 orientés correctement, 0 chiffre sans source.
- Questions instables au moins divisées par deux ; top 5 moyen ≥ 95 %.
- Conversations J13/J14 sans régression ; C5 et Q029 corrigés.
- `uv run pytest` vert ; README, AGENTS.md, `docs/orientation.md`, `relecture_J11.md` (bilan J15) et journal mis à jour.
- Commit et push : « J15 : orientation, stabilité de la recherche, évaluation de bout en bout (xx %) ».
