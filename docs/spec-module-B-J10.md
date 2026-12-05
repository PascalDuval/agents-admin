# Spec module B – J10 : améliorer la recherche (priorité aux aidants)

Rédigée le 04/12/2026. À donner à Claude Code avec AGENTS.md, `docs/spec-module-B.md` et `docs/spec-module-F.md`.

## 1. Point de départ et objectif

Référence J9 (`evals/rapports/2026-12-04_1918_retrieval.md`), sur 45 questions :

| | Top 5 attendue | Top 1 |
|---|---|---|
| Ensemble | 84,4 % | 55,6 % |
| Normales (26) | 96,2 % | 65,4 % |
| **Aidant (12)** | **66,7 %** | 33,3 % |
| Fautes (7) | 71,4 % | 57,1 % |

Les 7 échecs : Q002 (relevé de carrière, F17904), Q006 (passeport perdu, F21246), Q026 (père de 85 ans, F10009), Q027 (s'occuper de sa mère malade, F16920), Q029 (décès du père, F909), Q037 (rentrée au collège, F1878), Q042 (crédits de la mère, F134).

Deux causes observées :
1. **Questions d'aidant** : les mots de parenté (« mon père », « ma mère ») attirent des fiches hors sujet (filiation, obligation alimentaire, pages générales) ; et une question d'aidant mélange deux besoins, celui de la personne aidée et celui de l'aidant (Q027 : l'aidant veut un congé, la recherche sort l'arrêt maladie).
2. **Fiches proches ou générales** : les pages guides (« Un proche est décédé », « aides à la scolarité ») et les fiches voisines (passeport mineur, vol au lieu de perte) passent devant la fiche précise.

**Objectifs J10** : top 5 global ≥ 90 %, aidant ≥ 85 %, aucune baisse sur les normales, latence moyenne ≤ 3 s, coût du jeu complet ≤ 0,05 $.

## 2. Règles de travail

- Chaque amélioration est une **option activable** (voir § 7). On mesure après chaque étape, en cumulant, et on **ne garde que ce qui fait monter le score** sans dégrader les normales.
- **Interdit** : règles spécifiques à une question, identifiants de fiches ou exemples tirés du jeu de test dans les prompts. Les exemples des prompts doivent être inventés (autres thèmes que les 50 questions). Le jeu ne compte que 12 questions d'aidant : on cherche des règles générales, pas un score.
- Ne pas modifier `evals/questions.jsonl` sauf demande explicite de Pascal (cas Q029 : voir § 9).
- Pas de nouvel appel Mistral « de plus » s'il peut être fusionné dans un appel existant.
- Aucun appel réseau dans `uv run pytest` (fonctions simulées) ; le test d'intégration reste derrière `-m integration`.

## 3. Étape 1 – Reformulation v2 (un seul appel, plus de champs)

Dans `index/reformulate.py`, le JSON renvoyé par Mistral Small gagne trois champs **facultatifs** (si absents ou invalides → chaîne vide, pas d'erreur) :

- `"titre_ideal"` : le titre qu'aurait la fiche Service-Public qui répond le mieux, au style des vrais titres (« Congé de … », « Allocation … », « Passeport d'un majeur : … »), 3 à 12 mots.
- `"situation_personne"` : seulement si `pour_un_proche` est vrai. Mots-clés décrivant **la situation de la personne aidée, sans aucun mot de parenté** (père, mère, fils, fille, grand-père…), en la décrivant par son âge, son état ou son statut : « personne âgée 85 ans perte d'autonomie maintien à domicile aides ». Sinon `""`.
- `"besoin_aidant"` : seulement si la question laisse voir un besoin de l'aidant lui-même (s'absenter du travail, être indemnisé, être soutenu, faire les démarches à la place de la personne…). Mots-clés : « congé de proche aidant salarié ». Sinon `""`.

Règles à ajouter au prompt : la `requete_recherche` ne doit pas non plus contenir de mots de parenté ; préciser majeur / mineur, perte / vol, etc. quand la question le dit.
Exemples du prompt : inventés, sur d'autres sujets que le jeu de test.
Conserver le repli actuel (question brute) en cas d'échec.

## 4. Étape 2 – Recherche multi-requêtes

Dans `index/search.py` :
- **Vectoriel** : embedder en **un seul appel** la liste non vide parmi `question_corrigee`, `titre_ideal`, `situation_personne`, `besoin_aidant` ; une recherche vectorielle (top 30) par vecteur.
- **Plein texte** : une recherche (top 30) pour `requete_recherche`, et une pour chacun de `situation_personne` et `besoin_aidant` s'ils sont non vides.
- **Fusion** : RRF (k=60) sur toutes les listes, puis regroupement par fiche comme aujourd'hui.
- Garder la parallélisation (embedding pendant le plein texte) ; vérifier la latence.

## 5. Étape 3 – Reclassement par Mistral Small (et signal « aucune fiche pertinente »)

Nouveau fichier `index/rerank.py` :
- Entrée : la question corrigée, `pour_un_proche`, et les **20 premières fiches** issues de la fusion (id, titre, description tronquée à 300 caractères).
- Appel Mistral Small, `json_mode`, température 0, délai maximal 8 s. Réponse attendue :
  `{"classement": ["F…", "F…", …], "aucune_pertinente": false}` (au plus 10 identifiants, du plus pertinent au moins pertinent).
- Consignes du prompt : préférer la fiche qui traite **précisément** la situation à une page guide générale ; respecter les précisions de la question (majeur / mineur, perte / vol, salarié / fonctionnaire, France par défaut) ; pour une question d'aidant, garder en tête la fiche qui répond au besoin de la personne aidée et, s'il y en a un, celle qui répond au besoin de l'aidant ; `aucune_pertinente` vrai seulement si aucune fiche de la liste ne répond à la question.
- Robustesse : ignorer les identifiants inconnus et les doublons ; compléter avec les fiches non citées dans l'ordre d'origine ; en cas d'erreur, de délai dépassé ou de JSON invalide → ordre d'origine, `aucune_pertinente = None`, avertissement dans le journal.
- `search()` renvoie les `k` premières fiches après reclassement. Ajouter `aucune_pertinente` au résultat (par exemple un champ de `Reformulation` ou un petit objet de retour, au choix, sans casser les appels existants) : il servira au J12 et au J15.

## 6. Étape 4 – Petits réglages plein texte

À tester un par un :
- **Poids du titre** : nouvelle colonne générée `tsv_w = setweight(to_tsvector('french', chemin), 'A') || setweight(to_tsvector('french', texte), 'D')` + index GIN, ajoutée de façon idempotente dans `schema.sql` (ALTER TABLE … ADD COLUMN IF NOT EXISTS). Pas de nouvel embedding. Mesurer la taille de la base avant / après (`index stats`) : rester loin de 1 Go.
- **Sigles** : petit dictionnaire dans le code (APL, ALS, ALF, Caf, MSA, RSA, AAH, Apa, ASH, ARS, CMI, C2S, IJ, CPAM, MDPH, Ehpad…) qui ajoute la forme développée à la requête plein texte quand le sigle apparaît (et inversement si utile).
- **Morceaux vides** : exclure des deux recherches les morceaux sans contenu utile (chapitres « Infographie », vidéo, morceaux de moins de N mots hors résumé ; choisir N après avoir regardé la distribution).

## 7. Options et évaluation

- Options dans un petit objet de configuration de la recherche (par exemple `SearchOptions` : `multi_requetes`, `titre_ideal`, `rerank`, `poids_titre`, `sigles`, `filtre_vides`), toutes désactivables, avec des valeurs par défaut.
- `python -m agent_admin.evals retrieval --options rerank,multi_requetes --label "J10 étape 3"` : les options actives et le label sont notés dans le rapport (JSON et Markdown).
- Le rapport affiche aussi, pour chaque échec, les nouveaux champs de reformulation (`titre_ideal`, `situation_personne`, `besoin_aidant`) et, si le reclassement est actif, l'ordre avant / après.
- Mesurer aussi `aucune_pertinente` : combien de fois il est vrai sur les 45 questions à réponse (doit être proche de 0) et sur les 5 hors périmètre (pour info).
- Ordre des mesures (cumulatif) : référence J9 → étape 1+2 → + étape 3 → + chaque réglage de l'étape 4. Noter chaque ligne dans un tableau (score global, aidant, normales, fautes, top 1, latence, coût).
- À la fin, mettre comme options par défaut la meilleure combinaison.

## 8. Tests

- Reformulation : nouveaux champs présents, absents, invalides (→ vides) ; repli inchangé.
- Multi-requêtes : nombre de recherches lancées selon les champs non vides ; un seul appel d'embedding ; fusion RRF correcte (fonctions de base de données et d'embedding simulées).
- Reclassement : ordre appliqué ; identifiants inconnus et doublons ignorés ; fiches manquantes complétées ; JSON invalide / exception / délai → ordre d'origine ; `aucune_pertinente` transmis.
- Options : lecture de `--options`, option inconnue → erreur claire ; options notées dans le rapport.
- Sigles : expansion de la requête.
- Tous les tests existants restent verts.

## 9. Décision d'annotation en attente

Q029 (décès du père) : F16507 « Un proche est décédé » arrive 1re. Claude (pilotage) recommande de l'ajouter aux fiches **acceptables** (F909 reste attendue). **Ne le faire que si Pascal le confirme** ; si c'est fait, relancer d'abord la référence pour que les comparaisons restent justes.

## 10. Règle d'orientation (conception, branchement au J15)

Écrire `docs/orientation.md` (une page) : quand l'agent doit orienter plutôt que répondre :
- `aucune_pertinente` vrai, ou meilleure fiche jugée hors sujet ;
- question hors périmètre (litige personnel, urgence, question juridique pointue, demande de faire la démarche à la place de l'usager) ;
- urgence : numéros d'urgence d'abord (17, 112, SMS 114, 115, 3919) ;
- sinon, orienter vers le service compétent trouvé avec les API Annuaire / Compétence géographique (J14), et France Services en dernier recours.
Pas de code d'orientation au J10.

## 11. Critères de fin du J10

- Rapport final dans `evals/rapports/` avec la meilleure combinaison par défaut ; objectifs du § 1 atteints ou écart expliqué.
- Tableau des étapes dans `docs/reprise/journal_sessions.md` ; README (score de référence) et `docs/spec-module-B.md` (section « J10 – mesures ») mis à jour ; `docs/orientation.md` écrit.
- `uv run pytest` vert.
- Commit : « J10 : recherche améliorée (xx % top 5, aidant yy %) ».

## 12. Reprise après les premières mesures (05/12, 10 h)

Constats sur les rapports 2026-12-05_0941 à 0952 :
- **Le reclassement n'a jamais tourné** : `rerank.py` existe mais `search.py` ne l'appelle pas, et `--options` n'existe pas. Les runs « étape 2+3 » (0950, 0952) sont donc des étape 2 seule, comme 0951. Même configuration, trois résultats : 88,9 / 88,9 / 91,1 % global et 66,7 / 75 / 75 % aidant → **les écarts observés entre étapes 2 et 3 sont du bruit**, dû à la reformulation Mistral qui varie d'un run à l'autre. Avec 12 questions d'aidant, une question = 8,3 points.
- Le « Référence J9 » du tableau de synthèse est faux (normales 96,2 %, fautes 71,4 % au J9, pas 92,3 / 85,7).
- Étape 1 révisée : 3 des 10 succès aidant sont aux rangs 4-5 (Q026, Q041, Q042) : succès fragiles.
- Étape 2 : la requête `besoin_aidant` règle Q027 (F16920 1re), mais la requête `situation_personne` (« personne âgée mobilité réduite… ») est trop générale et fait remonter des fiches sur l'âge (Ehpad, cumul emploi-retraite, travaux d'adaptation) devant la démarche demandée (Q041 vote par procuration, Q017 complémentaire santé).

À faire, dans cet ordre :
1. **Fiabiliser la mesure**
   - Implémenter `--options` et noter les options actives dans le rapport (§ 7), ainsi que les champs `titre_ideal`, `situation_personne`, `besoin_aidant` et l'ordre avant / après reclassement.
   - **Cache de reformulation** : `--cache-reformulation <fichier>` enregistre / relit la reformulation de chaque question (clé : question + version du prompt). Pour comparer des options de recherche (étapes 2 à 4), utiliser le même cache : seules les options changent.
   - Pour un changement de prompt de reformulation : `--repetitions 3`, rapport avec moyenne, minimum et maximum, et liste des questions instables (qui passent dans certains runs seulement).
   - Ajouter au rapport le **rang jusqu'à 20** de la fiche attendue (« rappel@20 ») : le reclassement ne peut remonter une fiche que si elle est dans les 20 premières.
   - Diff par question avec la référence : une option est gardée seulement si elle ne fait perdre **aucune** question normale (sur le même cache).
2. **Corriger les requêtes d'aidant**
   - RRF pondérée : poids 1 pour `question_corrigee`, `requete_recherche`, `titre_ideal`, `besoin_aidant` ; poids réglable (essayer 0, 0,3, 0,5) pour `situation_personne`.
   - Modifier le prompt : `situation_personne` doit décrire **la démarche demandée appliquée à la situation de la personne** (« procuration de vote personne ne pouvant pas se déplacer »), pas seulement la personne (« personne âgée mobilité réduite »). Si la démarche ne dépend pas de la situation, renvoyer `""`.
   - Mesurer séparément : + `besoin_aidant` seul ; + `titre_ideal` seul ; + `situation_personne` (avec le nouveau prompt et les poids).
3. **Brancher vraiment le reclassement** dans `search()` (option `rerank`), compter ses appels dans le coût, puis le mesurer sur le même cache. Ajouter au prompt : « pour une question posée pour un proche, classer d'abord la fiche de la démarche demandée, pas les fiches générales sur l'âge, le handicap ou l'hébergement de la personne ».
4. Seulement ensuite, l'étape 4 (poids du titre, sigles, morceaux vides).

Indicateur de décision : top 5 global et aidant, **plus** le nombre de succès aux rangs 1-3 (moins fragiles que les rangs 4-5).
