# Spec module C – L'agent qui répond (J11 ; aperçu J12-J13)

Rédigée le 05/12/2026. À donner à Claude Code avec AGENTS.md, `docs/specifications.md` (palier 1 et interface), `docs/orientation.md` et `docs/reprise/conventions.md`.
**Portée J11** : première réponse sourcée, en ligne de commande. Les §§ 10-11 décrivent J12 et J13 pour que l'architecture les prévoie, **sans les coder maintenant**.

## 1. Objectif

`python -m agent_admin.agent "Ma carte d'identité expire, comment la renouveler ?"` affiche une réponse courte, des étapes, les pièces, le coût, le délai et **la fiche source avec sa date de mise à jour**. Chaque élément vient des extraits fournis : rien de mémoire.

Point de départ : la recherche du module B (J10 : 95,6 % top 5, top 1 88,9 %, reclassement actif, signal `aucune_pertinente`).

## 2. Structure

```
src/agent_admin/agent/
  __init__.py
  __main__.py     # CLI
  context.py      # construction du contexte envoyé au modèle
  prompts.py      # prompt système et consignes (versionnés : PROMPT_VERSION)
  answer.py       # orchestration : search -> contexte -> Mistral Large -> validation
  models.py       # Answer et sous-objets (dataclasses)
  render.py       # affichage texte (CLI) ; JSON pour la future API
tests/agent/
```

Tout appel au modèle passe par `llm.py` (règle d'AGENTS.md). Ajouter si besoin un paramètre de délai maximal (`timeout`) à `llm.chat`.

## 3. Flux

1. `search(question, k=5)` (options par défaut du J10) → reformulation (dont `pour_un_proche`, `aucune_pertinente`) + 5 fiches avec extraits.
2. **Cas sans fiche** : aucun résultat, ou `aucune_pertinente is True` → pas d'appel à Mistral Large ; réponse d'orientation générique tirée de `docs/orientation.md` (France Services, organisme concerné). L'orientation complète (urgences, annuaire) viendra au J15 ; voir quand même le § 6 pour les urgences.
3. **Contexte** (`context.py`) :
   - la **fiche n° 1** en version large : ses extraits + ses autres morceaux dans l'ordre de la fiche (résumé, chapitres utiles), dans la limite d'environ 2 500 mots ; pour une fiche plus longue, garder le résumé, les 3 extraits trouvés et les morceaux dont le titre contient « démarche », « pièces », « coût », « délai », « où s'adresser » ;
   - les **fiches 2 à 5** : titre, description, extraits trouvés (3 au plus) ;
   - chaque bloc commence par `[F1234] Titre — mise à jour le JJ/MM/AAAA` ;
   - budget total ≈ 8 000 mots (paramètre) ; tronquer d'abord les fiches 4-5.
4. **Appel Mistral Large** (`config.MODEL_LARGE`), `json_mode=True`, température 0,2, délai maximal 30 s, 1 nouvel essai en cas d'erreur réseau.
5. **Validation** (`answer.py`) : JSON lu et contrôlé (§ 5). Si invalide : 1 nouvel essai avec un message « ta réponse n'était pas un JSON valide : … » ; sinon réponse d'orientation générique + avertissement dans le journal.
6. **Habillage par le code** (pas par le modèle) : titres, URL et dates des sources pris dans la base, jamais dans la sortie du modèle ; mention de licence (« Source : Service-Public.gouv.fr / DILA, fiche mise à jour le … ») ; mention « Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche ».

## 4. Prompt système (`prompts.py`)

Contenu attendu (en français, `PROMPT_VERSION = "C1"`) :
- Rôle : aider un particulier à comprendre une démarche administrative française, **uniquement** à partir des extraits fournis. Information, pas conseil juridique.
- **Sourcé ou silencieux** : chaque étape, pièce, coût, délai, montant ou date doit venir d'un extrait et porter l'identifiant de la fiche ; sinon ne pas l'écrire. Si les extraits ne répondent pas, le dire (`type: "orientation"`).
- **Style pour le public prioritaire** : vouvoiement, phrases courtes (≤ 20 mots), mots simples, sigles expliqués à la première occurrence (« la Caf (caisse d'allocations familiales) »), pas de jargon juridique, 3 à 5 étapes.
- **Défauts de lecture des fiches** (conventions J7) : situation en France par défaut ; cas général pour les fiches à zones (Alsace-Moselle, Dom…) ; cas le plus courant si la fiche a plusieurs situations ; signaler en une phrase quand la réponse dépend vraiment de la situation (« Si vous êtes fonctionnaire, les règles sont différentes »).
- **Montants** : donner le montant de la fiche avec sa source s'il est fixe (prix d'un passeport) ; pour une aide calculée, ne pas calculer, renvoyer au simulateur officiel si la fiche en cite un.
- **Mode aidant** (si `pour_un_proche` vrai, passé dans le message utilisateur) : parler de la personne aidée à la 3e personne (« votre père peut… ») ; préciser qui doit faire la démarche et si l'aidant peut la faire pour elle (procuration, compte, mandat) quand la fiche le dit ; si un besoin de l'aidant apparaît (`besoin_aidant`), l'ajouter en piste complémentaire.
- **Question large** (plusieurs aides ou démarches possibles, ex. « quelles aides pour mon père de 85 ans ? ») : une piste principale traitée en détail, puis **2 ou 3 pistes complémentaires au plus**, chacune en une phrase avec sa source.
- **Ton** : sobre et bienveillant pour les décès, la maladie, les difficultés financières ; pas de formule creuse.
- Exemples dans le prompt : inventés, sur des thèmes absents du jeu de test.
- Interdits : inventer une URL, un numéro de téléphone, un formulaire ; citer une fiche absente du contexte ; donner un avis sur les chances de succès d'un litige.

## 5. Format de réponse (JSON demandé au modèle)

```json
{
  "type": "reponse",                      // "reponse" | "orientation"
  "reponse_courte": "…",                  // 1 à 2 phrases, la réponse directe
  "source_principale": "F1234",
  "etapes": [{"texte": "…", "source": "F1234"}],
  "pieces": [{"texte": "…", "source": "F1234"}],
  "cout": {"texte": "…", "source": "F1234"},      // ou null
  "delai": {"texte": "…", "source": "F1234"},     // ou null
  "ou_sadresser": {"texte": "mairie", "source": "F1234"},  // type de guichet, ou null (coordonnées au J14)
  "pistes": [{"titre": "…", "texte": "…", "source": "F5678"}],  // 0 à 3
  "a_savoir": [{"texte": "…", "source": "F1234"}],             // 0 à 2 (exceptions, conditions)
  "orientation": null                     // texte si type = "orientation"
}
```

Contrôles du code (dataclasses dans `models.py`) :
- champs obligatoires présents, types corrects, longueurs bornées (étapes ≤ 6, pistes ≤ 3) ;
- **chaque `source` fait partie des 5 fiches récupérées** ; un élément dont la source est inconnue est retiré et compté dans `elements_retires` (le contrôle de pertinence fin est au J12) ;
- si `source_principale` est inconnue, prendre la fiche n° 1 de la recherche et le signaler ;
- `type = "orientation"` → `orientation` non vide.

## 6. Urgences (filet de sécurité dès le J11)

Avant tout appel au modèle, une détection simple par mots-clés (liste dans le code, testée) des situations d'urgence vitale ou sociale : violences en cours, menace de suicide, personne sans abri ce soir, danger immédiat. Si détectée : la réponse commence par les numéros d'urgence de `docs/orientation.md` (17, 112, SMS 114, 115, 3919 ; ajouter 3114 pour le risque suicidaire), puis seulement la suite normale. Le J15 affinera (détection par le modèle).

## 7. CLI

```
uv run python -m agent_admin.agent "question"           # réponse lisible
uv run python -m agent_admin.agent "question" --json    # objet complet (Answer)
uv run python -m agent_admin.agent "question" --debug   # + fiches, contexte envoyé, durées, coût estimé
uv run python -m agent_admin.agent --aidant "question"  # force le mode aidant (sinon détecté par la reformulation)
```

Affichage lisible (gros texte simple, comme sur la PWA) : réponse courte en premier ; étapes numérotées ; « Pièces à fournir » ; « Coût » ; « Délai » ; « Où s'adresser » ; « Autres pistes » ; « Source : [titre] (lien) — mise à jour le … ».

Aucune question ni réponse n'est écrite sur disque par l'agent (pas de journal contenant la question en clair).

## 8. Mesure du J11 (manuelle + contrôles automatiques)

Commande `python -m agent_admin.evals answers --ids … --label …` (ajoutée au module F) : lance l'agent et écrit `evals/rapports/AAAA-MM-JJ_HHMM_answers.md` + `.json` avec, pour chaque question : la réponse lisible, les sources citées, et les contrôles automatiques :
- JSON valide du premier coup ;
- fiche attendue (ou acceptable) = `source_principale` ; sinon citée quelque part ;
- nombre d'éléments retirés (source inconnue) ;
- présence de chiffres (€, jours, mois, ans, %) dans un élément sans source → doit être 0 ;
- durée et coût estimé (tarifs Mistral en constantes dans `config.py`, à vérifier sur la page de tarifs Mistral).

Jeu du J11 (10 questions) : **Q001, Q005, Q010, Q017, Q026 (question large du père de 85 ans), Q027, Q029 (décès), Q030, Q041, Q045 (fautes)**. Pascal relit les 10 réponses et note pour chacune : juste / incomplète / fausse, et si le ton convient.

Budget : le jeu de 10 doit coûter moins de 0,10 $. Latence attendue de Mistral Large : quelques secondes ; la noter, l'optimisation (streaming) est au J16.

## 9. Tests (`tests/agent/`, aucun appel réseau)

- Contexte : fiche n° 1 développée, budget respecté, troncature des fiches 4-5, en-têtes `[Fxxxx] Titre — mise à jour le …`.
- Validation : JSON valide ; JSON invalide puis valide (nouvel essai) ; deux fois invalide → orientation ; source inconnue retirée ; `source_principale` inconnue remplacée ; bornes de longueur.
- Cas sans fiche / `aucune_pertinente` → pas d'appel au modèle.
- Urgence détectée → numéros en tête (et faux positifs évidents évités : « procédure d'urgence pour un passeport » n'est pas une urgence vitale).
- Rendu texte : ordre des sections, mention de source et de licence, URL venant de la base.
- Mode aidant transmis au modèle.
- CLI : `--json`, `--debug`, `--aidant`.

## 10. Aperçu J12 – citations vérifiées (ne pas coder au J11)

Contrôle de pertinence : chaque élément sourcé est-il bien dans l'extrait cité (vérification par Mistral Small ou par recouvrement de mots) ; fiche citée hors sujet → la retirer et le dire ; « aucun montant, délai ou date sans source » vérifié sur 10 questions ; si plus rien de fiable, l'agent dit qu'il ne sait pas et oriente. Prévoir dès maintenant que `Answer` garde, pour chaque élément, la fiche source et l'extrait (`chunk_id`) dont il vient si le modèle peut l'indiquer (champ facultatif `extrait` dans le JSON).

## 11. Aperçu J13 – clarification et conversation (ne pas coder au J11)

Au plus 2 questions de clarification quand la réponse dépend vraiment de la situation (`type: "clarification"`, champ `question`) ; conversation sur plusieurs tours ; France / étranger, zones, mode aidant affiné. Prévoir que `answer()` accepte un historique de messages (liste vide au J11).

## 12. Critères de fin du J11

- `uv run pytest` vert ; AGENTS.md et README (section module C) mis à jour.
- Rapport `answers` sur les 10 questions : JSON valide ≥ 9/10, source principale = fiche attendue ou acceptable ≥ 8/10, 0 chiffre sans source, coût < 0,10 $.
- Q026 : une piste principale (Apa) détaillée + 2 ou 3 pistes sourcées.
- Commit : « J11 : agent – première réponse sourcée ».
