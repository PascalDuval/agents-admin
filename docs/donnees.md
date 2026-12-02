# Données Service-Public : fiches pratiques Particuliers (flux v3.5)

Source : Service-Public.gouv.fr / DILA. Fichier analysé : `fiches_particuliers.download`, une **archive ZIP** malgré son extension (fichiers datés du 30/11/2026). Les schémas XSD sont fournis à part (`schemas.zip`, dossier `3.5/`).

## Contenu de l'archive

5 555 fichiers XML à plat, nommés `<ID>.xml`, plus 9 fichiers d'index (`arborescence.xml`, `redirections.xml`, `menu.xml`…).

| Préfixe | Racine | `@type` | Nb | Pour nous |
|---|---|---|---|---|
| F | `Publication` | Fiche d'information conditionnée | 1 497 | **à indexer** |
| F | `Publication` | Fiche Question-réponse conditionnée | 1 376 | **à indexer** |
| F | `Publication` | Fiche Comment faire si conditionné | 22 | à indexer (très longues) |
| F | `Publication` | Fiche avec liens externes | 15 | à indexer (quelques lignes) |
| F | `Publication` | Recherche guidée | 87 | ignorer (corps vide, simple aiguillage) |
| N | `Publication` | Dossier / Theme | 232 / 11 | navigation (fil d'Ariane) |
| R | `ServiceComplementaire` | Formulaire, Téléservice, Simulateur, Modèle… | 2 306 | résoudre les liens (titre, URL) |

## Champs utiles (fiche F, racine `/Publication`)

| Champ | Chemin XML |
|---|---|
| Identifiant | `@ID` (= `dc:identifier`) |
| Type | `@type` |
| Titre | `dc:title` |
| URL publique | `@spUrl` |
| Date de mise à jour | `dc:date`, au format `modified AAAA-MM-JJ` (toujours présent) ; `@dateDerniereModificationImportante` (58 % des fiches) |
| Résumé | `dc:description` |
| Thème, fil d'Ariane | `Theme/@ID` + `Theme/Titre`, `FilDAriane/Niveau`, `DossierPere/@ID` |
| Corps | `Introduction`, `Questionnaire`, `Texte`, `ListeSituations` (enfants directs de la racine) |
| Sections | `Chapitre/Titre/Paragraphe` > `SousChapitre` ; encadrés `ASavoir`, `Attention`, `ANoter`, `Exemple` |
| Liens vers d'autres fiches | `LienInterne/@LienPublication` (ID F/N/R) ; glossaire : `LienIntra/@LienID` → `Definition` en racine |
| Services en ligne | `ServiceEnLigne/@URL`, `@type`, `Titre` (dans le corps et en racine) |
| Où s'adresser | `OuSAdresser` (`@type` Local/National, `RessourceWeb/@URL`), `QuiPeutMAider/PivotLocal` (utile au module D) |
| Textes de loi | `Reference/@URL` + `Titre` ; doublés en vrac dans `dc:source` (séparés par des virgules) |
| Alerte d'actualité | `Avertissement/@date` + `Titre` |
| Voir aussi | `QuestionReponse/@ID`, `VoirAussi`, `PourEnSavoirPlus` |

## Contenu conditionnel : 4 mécanismes

1. **`ListeSituations/Situation`** (898 fiches) : grands onglets (`@affichage="onglet"` ou `"sequentiel"`), par exemple « En France » / « À l'étranger ».
2. **`BlocCas/Cas`** : choix exclusifs (`@affichage="radio"` ou `"onglet"`), imbriqués jusqu'à 3 niveaux (exemple : passeport valide / périmé > moins de 5 ans / plus de 5 ans).
3. **`Questionnaire/Question/Choix`** (113 fiches) : chaque choix positionne des variables opaques (`SiSelectionne/affecteVrai|affecteFaux @var="T11724"`).
4. **`Condition`**, posée sur un `Chapitre`, `SousChapitre`, `Cas`, `Situation`, `FragmentConditionne` (bout de liste ou de paragraphe), `ServiceEnLigne`… Elle contient `estVrai`, `estFaux` ou `estIndefini @var`, éventuellement combinés avec `ou` / `et`.

Le titre du `Cas` ou de la `Situation` est la seule information lisible : **90 % des `Cas` n'ont aucune `Condition`**, et les variables `T…` ne sont définies nulle part dans le flux.

## Différences entre les fiches observées

- **F1341** (carte d'identité) : onglets France / étranger, puis 5 chapitres numérotés (`@numerote`), avec des `BlocCas` sur 2 niveaux. Les mêmes chapitres sont **dupliqués** dans les deux onglets.
- **F12006** (APL, 109 Ko) : `Questionnaire` + `ListeSituations` + 16 `BlocCas` (3 niveaux) + 12 définitions. Presque tout le texte est dans les cas.
- **F1225** (impôt sur les salaires) : aucun onglet ni cas. Un `Questionnaire` à cases multiples affiche ou masque des **chapitres entiers** via `Chapitre/Condition`.
- **F1636** (inscription à France Travail) : structure simple (2 situations, 4 cas). Pas de `dateDerniereModificationImportante`.
- **F265** (carte Vitale) : `Texte` direct avec 19 chapitres, des `SousChapitre` et 7 `BlocCas`.
- **Questions-réponses** (exemple : F11601) : un `Texte` court, sans chapitre. **Dossiers N** : pas de contenu, seulement des listes de fiches.

## Pièges

- Racine **sans namespace**, mais les métadonnées sont en `dc:` (`http://purl.org/dc/elements/1.1/`). Une balise accentuée existe (`Rangée`, dans les tableaux).
- Titres avec saut de ligne initial (`<Titre>\nEn France`), espaces insécables (U+00A0, U+202F) avant `:` et `?` : normaliser.
- Pas de date « vérifié le » dans le XML : on n'a que `dc:date` (préfixe `modified ` à retirer).
- Les liens `LienInterne` ne contiennent qu'un ID. URL d'une fiche : `https://www.service-public.gouv.fr/particuliers/vosdroits/<ID>` ; pour une ressource R, lire `R*.xml/@spUrl` ou `ServiceEnLigne/@URL`. Les anciens ID sont listés dans `redirections.xml`. Les images (`I*.jpg`) ne sont pas fournies.
- Tailles très variables : médiane de 1 090 mots par fiche, mais **178 fiches dépassent 5 000 mots** (au-delà de la limite de ~8 000 tokens de `mistral-embed`). Le maximum est de 61 000 mots (une fiche « Comment faire si »), et un seul chapitre atteint 24 000 mots.
- Console Windows en cp1252 : les lignes de commande du projet forcent la sortie en UTF-8 (`agent_admin.console.use_utf8_output()`). Pour un script ponctuel, lancer Python avec `PYTHONUTF8=1`.

## Recommandation de découpage

- **Unité de base : le `Chapitre`** (médiane de 121 mots, 90 % des chapitres sous 510 mots), dans son contexte de `Situation`.
- **Si un chapitre dépasse ~600 mots, on le découpe par `Cas`** (récursivement pour les cas imbriqués), puis, en dernier recours, par paragraphes. On vise 150 à 800 mots par morceau, sans dépasser ~1 500 tokens.
- **Chaque morceau commence par un en-tête de contexte** reprenant le chemin lisible : `Titre fiche > Situation > Chapitre > Cas`. C'est lui qui transporte la condition (« Vous avez un passeport périmé »), y compris pour un chapitre conditionné par un `Questionnaire` : on y ajoute alors le libellé `IntituleSiSelectionne` du choix concerné.
- **Un morceau « résumé » par fiche** (`dc:title` + `dc:description` + `Introduction`). Une question-réponse de moins de ~800 mots forme **un seul morceau**.
- **Métadonnées de chaque morceau** : ID de la fiche, `spUrl`, `dc:date`, thème, chemin de sections, liens (`ServiceEnLigne`, `Reference`) présents dans le morceau. Elles servent aux citations sans réinjecter le XML.
- **Exclure** les Recherches guidées, les Dossiers et Thèmes (qu'on garde pour la navigation), ainsi que les fichiers R (servant seulement à résoudre les liens). Garder les doublons entre onglets : l'en-tête les rend distincts.

## Contrôle manuel (J4)

Contrôle manuel du 02/12/2026 : **F1341, F12006, F265 conformes au site** (titre, URL, `date_maj`, arbre situations / chapitres / cas de `fiches.jsonl` comparés à la page Service-Public).

- **F1341** (`date_maj` 2026-04-08) : situations France / étranger, 5 chapitres chacune, cas passeport sur 2 niveaux. La coquille « Date d’expration » (branche France) vient du flux DILA, pas de l'ingestion.
- **F12006** (`date_maj` 2026-07-01) : situations Caf / MSA presque identiques (seul « Comment demander l'APL ? » diffère côté MSA, avec un niveau de cas en plus). Pour la recherche, les morceaux ne seront distingués que par l'en-tête de chemin.
- **F265** (`date_maj` 2026-08-29) : pas de situation, chapitres directement à la racine, deux `SousChapitre` (appels et courriels frauduleux).
