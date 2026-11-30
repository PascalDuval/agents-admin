# Spec – Module A : ingestion des fiches Service-Public

À lire avec `AGENTS.md` et `docs/donnees.md` (analyse du flux, chemins XML, pièges).

## Objectif

Transformer l'archive officielle des fiches pratiques Particuliers (flux DILA v3.5) en un fichier JSONL propre, une fiche par ligne, qui garde la **structure** de chaque fiche (situations, chapitres, cas) et toutes les **métadonnées utiles aux citations**. Le découpage en morceaux et les embeddings ne font PAS partie de ce module (module B).

## Entrées

- Archive ZIP du flux : par défaut `data/raw/fiches_particuliers.download` (c'est un ZIP malgré l'extension).
- Option de téléchargement : ressource data.gouv `https://www.data.gouv.fr/api/1/datasets/r/0ed10f28-d197-4324-97b3-037f625095ac`, enregistrée dans `data/raw/fiches_particuliers_AAAAMMJJ.zip`.
- Lecture directe dans le ZIP (module `zipfile`), sans décompresser sur le disque.

## Sorties (dans `data/processed/`)

1. `fiches.jsonl` : une fiche par ligne (schéma ci-dessous), triée par ID.
2. `ressources.json` : dictionnaire `ID R -> {titre, url, type}` construit à partir des fichiers `R*.xml`, pour résoudre les liens.
3. `rapport_ingestion.json` : date et nom du fichier source, nombre de fichiers lus, nombre de fiches par type gardées et exclues, liste des fiches en erreur avec le message.

## Fiches à garder

Racine `Publication`, préfixe `F`, et `@type` parmi :
- Fiche d'information conditionnée
- Fiche Question-réponse conditionnée
- Fiche Comment faire si conditionné
- Fiche avec liens externes

Exclure : Recherche guidée, Dossiers et Thèmes (préfixe N), ressources R (lues seulement pour `ressources.json`), fichiers d'index (`arborescence.xml`, `redirections.xml`, `menu.xml`…). Résultat attendu : environ 2 900 fiches (1 497 + 1 376 + 22 + 15 au 30/11/2026).

## Schéma d'une fiche (`fiches.jsonl`)

```json
{
  "id": "F1341",
  "type": "Fiche d'information conditionnée",
  "titre": "Carte d'identité ...",
  "url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F1341",
  "date_maj": "2026-11-12",
  "date_modif_importante": "2026-09-01",
  "description": "...",
  "theme": {"id": "N19810", "titre": "Papiers - Citoyenneté - Élections"},
  "fil_ariane": ["Papiers - Citoyenneté - Élections", "Carte d'identité"],
  "avertissements": [{"date": "2026-10-01", "titre": "...", "texte": "..."}],
  "services_en_ligne": [{"titre": "...", "url": "...", "type": "Téléservice"}],
  "references": [{"titre": "Code civil : article ...", "url": "..."}],
  "liens_internes": ["F21089", "R1234"],
  "corps": [ /* liste de Noeud, voir ci-dessous */ ],
  "source": {"fichier": "F1341.xml", "archive": "fiches_particuliers_20261130.zip", "date_archive": "2026-11-30"}
}
```

Règles :
- `url` : `@spUrl` ; à défaut, `https://www.service-public.gouv.fr/particuliers/vosdroits/<ID>`.
- `date_maj` : `dc:date` sans le préfixe `modified `, au format ISO `AAAA-MM-JJ`. Champ obligatoire.
- `date_modif_importante` : `@dateDerniereModificationImportante`, ou `null`.
- `source` : nécessaire pour la mention de licence (nom et date du fichier).

## Le corps : un arbre de noeuds

```json
{"type": "introduction|situation|chapitre|souschapitre|cas|encadre|texte",
 "titre": "En France",
 "texte": "texte propre du noeud, sans celui des enfants",
 "condition": "libellé lisible de la condition, ou null",
 "enfants": [ ... ]}
```

Correspondances XML :
- `Introduction` -> `introduction` ; `Texte` (enfant direct) -> `texte` ; `ListeSituations/Situation` -> `situation` ; `Chapitre` -> `chapitre` ; `SousChapitre` -> `souschapitre` ; `BlocCas/Cas` -> `cas` (imbrication conservée, jusqu'à 3 niveaux) ; `ASavoir`, `Attention`, `ANoter`, `Exemple` -> `encadre` avec le titre « À savoir », « Attention », « À noter », « Exemple ».
- `condition` : pour un noeud portant un `Condition` lié à un `Questionnaire`, mettre le libellé `IntituleSiSelectionne` du choix correspondant quand on peut le retrouver ; sinon `null`. Ne jamais exposer les variables `T…`.

Rendu du texte (`texte`) :
- `Paragraphe` -> une ligne ; `Liste` -> lignes `- élément` ; `Tableau` -> tableau Markdown simple (en-tête + lignes, balise `Rangée` comprise).
- `LienInterne`, `LienIntra`, `ServiceEnLigne` dans le texte : garder le texte visible du lien (pas d'URL dans le texte).
- `FragmentConditionne` : garder son texte.
- Normalisation : supprimer les sauts de ligne et espaces en début et fin de titre, remplacer U+00A0 et U+202F par une espace normale, réduire les espaces multiples.

## Interface en ligne de commande

```
uv run python -m agent_admin.ingestion                 # lit data/raw/fiches_particuliers.download
uv run python -m agent_admin.ingestion --zip <chemin>  # autre archive
uv run python -m agent_admin.ingestion --download      # télécharge d'abord la dernière archive
```

Affiche à la fin un résumé : nombre de fiches écrites par type, nombre d'exclusions, nombre d'erreurs.

## Découpage du code

- `ingestion/download.py` : téléchargement (bibliothèque standard ou `httpx`), nom de fichier daté.
- `ingestion/parse.py` : une fonction pure `parse_fiche(xml_bytes, nom_fichier) -> Fiche | None` (None si type exclu), plus `parse_ressource`.
- `ingestion/text.py` : normalisation et rendu du texte (paragraphes, listes, tableaux).
- `ingestion/models.py` : dataclasses `Fiche`, `Noeud`, `Avertissement`, `Lien`, avec sérialisation JSON.
- `ingestion/__main__.py` : orchestration, rapport, CLI (`argparse`).
- Parseur : `xml.etree.ElementTree` de la bibliothèque standard, avec le namespace `dc` = `http://purl.org/dc/elements/1.1/`. Pas de nouvelle dépendance sauf besoin démontré.
- Encodage : écrire tous les fichiers en UTF-8 explicite (`encoding="utf-8"`, `ensure_ascii=False`), indépendamment de la console Windows.

## Robustesse

- Une fiche illisible ou inattendue ne fait jamais planter le traitement : elle est consignée dans le rapport avec son nom de fichier et l'erreur, et on passe à la suivante.
- Une fiche sans `dc:date` ou sans titre est rejetée et consignée.

## Tests (`tests/ingestion/`)

Fixtures : copier dans `tests/fixtures/xml/` trois fiches réelles issues de l'archive (licence ouverte, mentionner la source dans un `README` du dossier) : **F11601** (question-réponse courte), **F1341** (carte d'identité, situations + cas), **F1225** (questionnaire + chapitres conditionnés), plus une fiche « Recherche guidée » et un fichier XML volontairement cassé.

Cas à couvrir :
1. F1341 : ID, titre, URL, `date_maj` sans « modified », deux situations (France / étranger), chapitres présents dans chacune, titres de cas lisibles.
2. F11601 : un seul noeud `texte`, pas de chapitre.
3. F1225 : les chapitres conditionnés existent et leur `condition` contient un libellé lisible ou `null`, jamais une variable `T…`.
4. La Recherche guidée renvoie `None`.
5. Le fichier cassé est consigné en erreur sans exception non rattrapée.
6. Normalisation : U+00A0 et U+202F remplacés, titre avec saut de ligne initial nettoyé.
7. Tableau rendu en Markdown, liste rendue avec des tirets.
8. Sérialisation JSON aller-retour d'une fiche sans perte.

Les tests n'utilisent pas le réseau.

## Critères d'acceptation (J3 et J4)

- `uv run pytest` passe.
- Sur l'archive complète : environ 2 900 fiches écrites, 0 plantage, erreurs listées dans le rapport (objectif : moins de 1 %).
- Contrôle manuel de 3 fiches contre le site service-public.fr (titre, date de mise à jour, sections) : fait au J4.

## Hors périmètre

Découpage en morceaux, embeddings, base de données (module B et J4), dossiers N pour la navigation (plus tard si besoin).
