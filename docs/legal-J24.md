# J24 – Pages légales : sources, points à faire valider, emplacements à remplir

Séance du 14/12/2026. Claude Code n'est pas juriste : les 4 pages (`web/static/mentions-legales.html`,
`conditions.html`, `donnees-personnelles.html`, `accessibilite.html`) sont des **brouillons sérieux**, appuyés sur les
sources ci-dessous. Les points incertains sont à faire valider par un juriste avant le palier 2.

## 1. Sources consultées (le 14/12/2026)

| Sujet | Source | Ce qu'elle dit (pour nous) |
|---|---|---|
| Licence des fiches | [data.gouv.fr – fiches Particuliers](https://www.data.gouv.fr/fr/datasets/service-public-fr-guide-vos-droits-et-demarches-particuliers/) | Licence « Licence Ouverte / Open Licence » ; le texte de la page parle de la **version 2.0** et renvoie au [PDF Etalab v2.0](https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf). Producteur : Premier ministre (DILA). Mention exigée : paternité « Service-Public.gouv.fr / DILA », URL complète de téléchargement, nom du fichier, date du fichier. Mise à jour quotidienne. Contact : donnees-dila@dila.gouv.fr. |
| Licence de l'Annuaire | [data.gouv.fr – Annuaire de l'administration](https://www.data.gouv.fr/fr/datasets/service-public-fr-annuaire-de-l-administration-base-de-donnees-locales/) | Même licence, même mention. |
| Réutilisation | [service-public.gouv.fr/P10004](https://www.service-public.gouv.fr/P10004) | « Licence Ouverte / Open Licence » ; mentionner la source et la date de mise à jour (« Source : Service Public / DILA », « Mise à jour : JJ/MM/AAAA ») ; les logos de la DILA ne peuvent pas être utilisés (notamment commercialement) sans accord. |
| Mentions légales (LCEN) | [entreprendre.service-public.gouv.fr/vosdroits/F37351](https://entreprendre.service-public.gouv.fr/vosdroits/F37351) | Pour un site professionnel : directeur de la publication, nom, adresse et téléphone de l'hébergeur, etc. (loi 2004-575). Le cas du **particulier non professionnel** (possibilité de ne donner que l'identité de l'hébergeur) n'a **pas pu être vérifié** : Légifrance a refusé la lecture automatique. |
| Réclamation CNIL | [cnil.fr/fr/adresser-une-plainte](https://www.cnil.fr/fr/adresser-une-plainte) ; formulaire [cnil.fr/fr/plaintes](https://www.cnil.fr/fr/plaintes) | S'adresser d'abord à l'organisme ; adresse postale : 3 place de Fontenoy, 75007 Paris. |
| IA Act, art. 50(1) | [artificialintelligenceact.eu/article/50](https://artificialintelligenceact.eu/article/50/) et [/article/113](https://artificialintelligenceact.eu/article/113/) | Informer les personnes qu'elles parlent à un système d'IA, au plus tard à la première interaction ; applicable depuis le 2 août 2026. En place : « Vous parlez à une IA » sur chaque écran et chaque page. |
| Déclaration d'accessibilité | [accessibilite.numerique.gouv.fr – déclaration](https://accessibilite.numerique.gouv.fr/obligations/declaration-accessibilite/) | « Partiellement conforme » si au moins 50 % des critères RGAA sont respectés **selon un audit** ; « non conforme » sans audit valide ou sous 50 %. Mention du Défenseur des droits (Libre réponse 71120, 75342 Paris CEDEX 07). RGAA 5 attendu fin 2026. → **« non conforme »** retenu (aucun audit). |
| Mistral AI, sous-traitance | [legal.mistral.ai – Data Processing Addendum](https://legal.mistral.ai/terms/data-processing-addendum) (en vigueur au 27/07/2026) | Mistral est sous-traitant pour les données des clients ; responsable de traitement pour la surveillance des abus (sauf « zero data retention »). |
| Mistral AI, entraînement | Conditions commerciales, § 4.2 ; aide Mistral, article 347617 | Pas d'entraînement sur les données clients, sauf cas d'opt-in / opt-out ; pour le paiement à l'usage, « droit de refuser à tout moment » (pas écrit « désactivé par défaut »). |
| Mistral AI, ZDR | Aide Mistral, article 347612 | « Zero data retention » : seulement pour des appels sans état, sur demande, à la discrétion de Mistral. |
| Mistral AI, conservation | [legal.mistral.ai/terms/privacy-policy](https://legal.mistral.ai/terms/privacy-policy/?lang=en), § 5 « How long do we keep your personal data? » (lu le 14/12/2026 dans le code source de la page : le texte est chargé par JavaScript) | « Data we use to provide our APIs to you: Except for specific APIs, we keep your Input and Output for the period necessary to generate the Output and then for thirty (30) rolling days to monitor abuse (unless zero data retention is activated). » Exceptions : Agents API (jusqu'à la fermeture du compte) et Fine-Tuning API ; nous utilisons seulement `chat/completions` et `embeddings` → **30 jours**. Version française : « … puis pour trente (30) jours additionnels pour des raisons de modération. » Contact données personnelles : privacy@mistral.ai (DPA, annexe 1). |
| Mistral AI, société et sous-traitants | trust.mistral.ai | Siège : 15 rue des Halles, 75001 Paris. Sous-traitants : Mistral Compute France, Azure (Suède, Norvège), Google (Pays-Bas, Belgique ; États-Unis pour le point d'accès US), CoreWeave (EEE). **Pas de garantie « tout dans l'UE »** : la page le dit. |
| Voix (Web Speech API) | MDN, `SpeechRecognition` | « Sur certains navigateurs… la reconnaissance passe par un serveur : l'audio est envoyé à un service web. » Que Chrome Android envoie la voix à Google **n'est pas écrit** dans une source officielle consultée : la page dit « peut être envoyée… (avec Chrome : Google) ». |

## 2. Points à faire valider par un juriste (avant le palier 2)

1. **Anonymat de l'éditeur non professionnel** (LCEN, art. 6) : peut-on ne publier que l'hébergeur ? Texte non lu.
2. **Version de la licence** : le champ de data.gouv.fr renvoie au PDF de 2014, le texte de la page à la v2.0 ; la
   page de mentions indique v2.0. → question posée dans le courriel à la DILA.
3. **Usage commercial futur** (palier 2) et **usage par une IA** (extraits reformulés) → courriel à la DILA.
4. **Base légale** des traitements (intérêt légitime ou consentement) : non tranchée, emplacement à remplir.
5. **Durée de conservation chez Mistral** : 30 jours après la réponse (politique de confidentialité, § 5) ; question
   envoyée à privacy@mistral.ai le 14/12 (confirmation, et « zero data retention » possible ?).
6. **Transferts hors UE** possibles par les sous-traitants de Mistral : faut-il une mention plus précise ?
7. **Voix dans Chrome** : formulation prudente (« peut être envoyée ») faute de source officielle.
8. **Responsabilité limitée** (« fourni tel quel ») : portée réelle pour un service gratuit à des particuliers.
9. **IA Act** : l'information « Vous parlez à une IA » suffit-elle (art. 50) ? Aucune autre obligation identifiée pour
   ce cas, à confirmer.
10. **Téléphone de l'hébergeur** (J25) : la LCEN le demande ; Koyeb n'en publie aucun (contrat, site) : la page
   donne « non publié » et l'adresse dpo@koyeb.com. Suffisant ?
11. **Durée des journaux de l'hébergeur** (J25) : non publiée par Koyeb (son proxy voit l'IP de chaque visite) ;
   la demander à dpo@koyeb.com ?

## 3. Emplacements `[À COMPLÉTER : …]` à remplir au J25 – **tous remplis le 15/12/2026**

Le serveur **refuse de démarrer** avec `ENV=production` tant qu'il en reste (`check_production_pages`, test).

| Page | Emplacement |
|---|---|
| ~~`mentions-legales.html`~~ | ~~Éditeur~~ : **Pascal Duval** (choix de Pascal le 15/12/2026, plutôt que l'anonymat de la LCEN, art. 1-1, II) |
| ~~`mentions-legales.html`~~ | ~~Directeur de la publication~~ : **Pascal Duval** (15/12/2026) |
| ~~`mentions-legales.html`~~ | ~~Contact~~ : **dao-zest@proton.me**, rempli le 14/12/2026 |
| ~~`mentions-legales.html`~~ | ~~Hébergeur~~ : Koyeb SAS, RCS Nanterre 850 183 948, 9 rue des Longs Prés, 92100 Boulogne-Billancourt (contrat MSA) ; **téléphone non publié** par Koyeb → « non publié ; contact dpo@koyeb.com » (15/12/2026) |
| ~~`donnees-personnelles.html`~~ | ~~Durée des journaux~~ : **non publiée par Koyeb** → « selon ses conditions » avec lien ; ligne IP : « l'hébergeur la voit passer à chaque visite » (15/12/2026) |
| ~~`donnees-personnelles.html`~~ | ~~Durée de conservation chez Mistral~~ : **30 jours**, rempli le 14/12/2026 |
| ~~`donnees-personnelles.html`~~ | ~~Refus de l'entraînement revérifié~~ : **fait le 14/12/2026** (voir ci-dessous) |
| ~~`donnees-personnelles.html`~~ | ~~Base légale~~ : « Intérêt légitime (article 6.1.f du RGPD) : fournir l'information demandée et protéger le service (limites, coût) », validée par Pascal le 15/12/2026, **à faire valider par un juriste avant le palier 2** |
| ~~`donnees-personnelles.html`~~ | ~~Contact~~ : **dao-zest@proton.me**, rempli le 14/12/2026 |
| ~~`accessibilite.html`~~ | ~~Contact~~ : **dao-zest@proton.me**, rempli le 14/12/2026 |

**Refus de l'entraînement chez Mistral (14/12/2026)** : dans l'administration Mistral, menu « Confidentialité »,
« Autoriser l'utilisation de vos appels API pour entraîner les modèles d'IA de Mistral » est **désactivé**, ainsi
qu'« Activer les modèles Labs ». Capture : `docs/captures/J24/mistral-confidentialite-2026-12-14.png`.
Pascal a constaté que le premier réglage **n'avait pas été désactivé avant ce jour** (l'opt-out noté au J1 n'avait
pas été fait) : les appels API envoyés jusqu'au 14/12 (essais de développement et jeux de test, aucun usager réel,
service pas encore en ligne) ont pu servir à l'entraînement. Selon le texte de Mistral, la désactivation vaut pour
les **nouvelles** interactions. **Ne jamais activer les modèles Labs** : Mistral écrit que leurs données peuvent servir
à l'entraînement « quel que soit [le] paramètre de désinscription ».

Hébergeur choisi par Pascal (14/12/2026) : **Koyeb**, instance gratuite (512 Mo), région Frankfurt (comme Neon) ;
nom, adresse, téléphone et durée des journaux à remplir au J25 depuis les pages de Koyeb.

Commande pour les retrouver : `grep -n "À COMPLÉTER" src/agent_admin/web/static/*.html`.

## 4. Ce qui a été vérifié (J24)

- **Relecture croisée page ↔ code** (tests `tests/web/test_legal.py`) : sessions 30 min (`SessionStore.ttl`),
  limites 10/min et 100/jour (`RateLimiter`), IP jamais écrite, `retours` 12 mois (`RETENTION_MONTHS`), historique
  30 jours sur le téléphone, journaux sans question / réponse / commune / IP, modèles Mistral = `config.py`, URL de
  téléchargement = `DILA_DOWNLOAD_URL`, licence avec lien.
- **Purge des retours** de plus de 12 mois : chaque jour dans `agent_admin.maj` (hors `--dry-run`), une erreur de
  purge n'est qu'un avertissement (tests sans Neon).
- **Date des fiches** dans les mentions : lue dans `/api/health?complet=1` (`fiches_du`), nom du fichier déduit de
  cette date (`fiches_particuliers_AAAAMMJJ.zip`) ; texte inséré avec `textContent` ; hors connexion : « date
  inconnue pour le moment » (tests JavaScript).
- **Contrôle automatique rapide** (script local, non exhaustif) des 4 pages : un seul `h1`, pas de saut de niveau de
  titre, liens explicites, identifiants uniques, tous les `<th>` avec `scope` (10 dans le tableau), `<caption>`.
- **Contrastes** : mêmes couleurs que l'appli (texte #1a1a1a, liens #1d3f8c 10,4:1, bordures du tableau #5c6370
  6,1:1 sur blanc) ; liens soulignés (pas seulement la couleur) ; liens du pied à 48 px de haut.
- **Texte sans CSS** : ordre logique (en-tête, titre, contenu, pied), aucune information portée par la mise en forme.
- Aucun script ni style en ligne (CSP inchangée) ; aucune image, Marianne ou logo ; titre des pages « … – Mes
  démarches ».
- Service worker : 4 pages en pré-cache, `CACHE = "mes-demarches-v2"`. Poids : **99 923 octets** hors icônes
  (< 102 400) : **la marge n'était plus que de 2,5 Ko** (voir § 6, décision prise).

## 5. Vérification par Pascal (PC, démo, 14/12) : ✅ tout est OK

Résultat : les 6 points ci-dessous sont conformes ; **Lighthouse Accessibilité 100 sur les 4 pages** (navigation
privée, mobile) ; clavier seul, zoom 200 %, Narrateur de Windows sur le tableau et hors connexion (case « Offline »
du service worker) sans défaut.

Avec la démo gratuite (`uv run python -m agent_admin.web.demo`, puis `http://localhost:8000`) :

1. Ouvrir les 4 pages depuis le pied de l'accueil, de la réponse et de la checklist ; retour accueil.
2. Mentions légales : la date affichée = `fiches_du` de `/api/health?complet=1` (en démo : date du rapport
   d'ingestion local).
3. Lighthouse Accessibilité (navigation privée) sur les 4 pages ; lecteur d'écran (TalkBack ou Narrateur de
   Windows) sur le tableau de `donnees-personnelles.html` : chaque cellule annoncée avec son en-tête.
4. Clavier seul (Tab) et zoom 200 % sur les 4 pages.
5. Appli installée, mode avion : les pages légales s'ouvrent (nouvelle version `v2` du cache).

## 6. Décision prise : poids de la PWA

Le budget de 100 Ko (fixé au J17 pour le premier affichage) comptait aussi les pages légales, qui ne sont pas
chargées à l'ouverture : marge tombée à 2,5 Ko. **Décision de Pascal (14/12)** : seuls les fichiers de l'ouverture
(`index.html`, `app.css`, `app.js`, `manifest.webmanifest`) comptent dans la limite de 100 Ko (≈ 80 Ko, marge
≈ 20 Ko) ; chaque autre page (pages légales) est limitée à 6 Ko (la plus grosse : 4,6 Ko). Tests dans
`tests/web/test_pwa.py`.
