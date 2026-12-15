# J25 – Mise en ligne sur Koyeb (offre gratuite)

Séance du 15/12/2026. Aucune valeur secrète dans ce fichier.

## 0. ⛔ Arrêt du déploiement (15/12/2026) : plus d'offre gratuite pour un nouveau compte

Le compte de Pascal (créé le 14/12/2026) n'affiche qu'un écran « Koyeb is joining Mistral! Stay tuned for a revamped
Agentic experience », sans bouton « Create Web Service ». Koyeb l'explique dans son billet du 17/02/2026
([Koyeb is joining Mistral AI](https://www.koyeb.com/blog/koyeb-is-joining-mistral-ai-to-build-the-future-of-ai-infrastructure)) :
« New users will only be able to sign up for those plans » (Pro, Scale, Enterprise) ; « You'll need a valid payment
method and must subscribe to one of our paid plans to get started ». La [page des prix](https://www.koyeb.com/pricing)
ne propose plus d'instance web gratuite (Pro : 29 $/mois + calcul). Les pages de documentation citées au § 1
(« Free Instance », « You will never be charged… ») décrivent une offre **réservée aux anciens comptes**.

Règle de la spec (§ 1) : carte bancaire ou offre payante exigée → arrêt, décision de Pascal. Tout le travail
préparé reste valable pour un autre hébergeur à conteneur (Dockerfile standard, `PORT`, `client_ip` à adapter à
l'en-tête du proxy choisi, `TRUST_PROXY_HEADERS`, rien d'indispensable dans `data/`). Les pages légales nomment
Koyeb : à changer si l'hébergeur change.

## 1. Sources Koyeb (lues le 15/12/2026)

| Sujet | Page | Ce qu'elle dit |
|---|---|---|
| IP du visiteur | [Edge network](https://www.koyeb.com/docs/reference/edge-network) | « Koyeb sets the standard `x-forwarded-for` and `x-forwarded-host` headers » ; « We follow the standard for `x-forwarded-for` headers and **append** the IP which was used to connect to Koyeb to the end of the header » ; « the **last IP** of the `x-forwarded-for` is the only IP we can certify as valid ». Aucune plage d'adresses du proxy publiée ; pas de `X-Real-IP`. Délai de connexion HTTP : 100 s. TLS terminé au bord. |
| Instance gratuite | [Instances](https://www.koyeb.com/docs/reference/instances), [FAQ prix](https://www.koyeb.com/docs/faqs/pricing) | 512 Mo de RAM, **0,1 vCPU**, 2 Go de disque ; une seule par organisation ; Frankfurt ou Washington ; pas de volume persistant ; « You will never be charged when using the `free` web Service ». La FAQ parle d'une carte bancaire « to prevent fraud » sans dire si l'offre gratuite l'exige. |
| Mise en veille | [Scale-to-zero](https://www.koyeb.com/docs/run-and-scale/scale-to-zero) | Veille après **1 h** sans trafic, non modifiable sur l'instance gratuite ; réveil annoncé « 1-5 seconds » (hors démarrage de l'appli) ; une requête HTTP/2 ne réveille pas le service ; fonction « in public preview ». |
| Région | [Regions](https://www.koyeb.com/docs/reference/regions) | `FRA` : Frankfurt, Germany (UE). |
| Port | [Environment variables](https://www.koyeb.com/docs/build-and-deploy/environment-variables), [Exposing your service](https://www.koyeb.com/docs/build-and-deploy/exposing-your-service) | `PORT` toujours défini (le plus petit port exposé) ; par défaut (CLI) port `8000:HTTP`, route `/`. |
| Version déployée | [Environment variables](https://www.koyeb.com/docs/build-and-deploy/environment-variables) | `KOYEB_GIT_SHA` : « The SHA of deployed Git commit », seulement pour un déploiement depuis GitHub. |
| Secrets | [Secrets](https://www.koyeb.com/docs/reference/secrets) | Menu **Secrets** de la console ; chiffrés côté serveur ; référencés dans une variable par `{{ secret.NOM }}`. Une modification n'agit qu'au prochain déploiement. |
| Contrôle de santé | [Health checks](https://www.koyeb.com/docs/run-and-scale/health-checks) | TCP par défaut ; HTTP recommandé (chemin, code 2xx/3xx) ; intervalle 60 s par défaut ; le trafic n'arrive qu'une fois les contrôles réussis. |
| Construction | [Build from Git](https://www.koyeb.com/docs/build-and-deploy/build-from-git), [Python](https://www.koyeb.com/docs/build-and-deploy/build-from-git/python) | Dockerfile ou buildpack ; le buildpack Python détecte `requirements.txt`, `poetry.lock` ou `Pipfile.lock`, **pas `uv.lock`**. « Build logs are stored for 30 days. » |
| Société | [Master Services Agreement](https://www.koyeb.com/docs/legal/msa) (28/06/2024) | Koyeb, SAS au capital de 49 457,54 €, RCS Nanterre 850 183 948, 9 rue des Longs Prés, 92100 Boulogne-Billancourt ; hébergeur au sens de la LCEN (art. 10.2) ; sous-traitant RGPD (art. 12.1) ; DPO : dpo@koyeb.com. **Aucun téléphone publié** (ni contrat, ni pied de page ; `/contact` n'existe pas). |
| Journaux | [Log exporter](https://www.koyeb.com/docs/run-and-scale/log-exporter), [DPA](https://www.koyeb.com/docs/legal/data-processing-agreement) (le lien « privacy policy » du site y mène) | **Durée de conservation des journaux d'exécution et du proxy (IP) : non publiée.** Le DPA cite « technical data on the use of the Services: login data… history of use and connection » sans durée. Données des clients : « will stay in the region selected by the Customer ». |

À noter : les pages de Koyeb annoncent « Koyeb is joining Mistral AI » (rachat annoncé en février 2026, SiliconANGLE). Rien
ne change pour nous aujourd'hui (contrat et mentions au nom de Koyeb) ; à revérifier si les conditions changent.

## 2. Choix

- **Dockerfile** (et non le buildpack) : le buildpack Python ne connaît pas `uv.lock` ; le Dockerfile installe
  exactement les versions du verrou (`uv sync --frozen --no-dev`), en deux étapes (uv absent de l'image finale),
  utilisateur non root `app`, `ENV=production`, **un seul worker** (sessions, limites et budget en mémoire).
- **IP du visiteur** : fonction unique `client_ip` (`web/limits.py`), **dernière entrée** de `X-Forwarded-For` quand
  `TRUST_PROXY_HEADERS=1` (Koyeb ajoute la vraie IP à la fin ; les entrées précédentes peuvent être inventées par
  le client) ; sinon l'adresse de la connexion. uvicorn est lancé avec `--no-proxy-headers` (un seul endroit
  interprète l'en-tête) et `--no-access-log` (son journal contiendrait l'IP). Plage d'adresses du proxy non
  publiée : `--forwarded-allow-ips` n'aurait pas pu être restreint.
- **Rien d'indispensable dans `data/`** : nom et date du fichier source lus dans Neon (`SourceMentions`, gardés
  1 h ; nouvel essai après 1 min si la base ne répond pas) ; état de la mise à jour dans la table Neon `maj_etat`
  (écrite par `maj` sur le PC, lue par `/api/health?complet=1`, repli sur `data/maj/etat.json` en local) ; cache de
  l'Annuaire recréé à la demande.
- **Démarrage à froid** : message « Le service démarre, quelques secondes… » si `/api/chat` ne répond pas en 8 s ;
  le délai client de 45 s repart quand le serveur commence à répondre (réveil + réponse < 90 s, sous les 100 s du
  proxy). Pas de « ping » pour empêcher la veille.
- **Tâches planifiées** : restent sur le PC (pas de tâche programmée dans l'offre gratuite) ; `--e2e` passe au
  **1er dimanche du mois** (décision de Pascal, 15/12 ; script `maj_quotidienne.ps1`, tâche inchangée).

## 3. Réglages Koyeb (sans valeur secrète)

| Réglage | Valeur |
|---|---|
| Source | GitHub, dépôt `agents-admin`, branche `main` ; accès de l'appli Koyeb limité à **ce seul dépôt** |
| Construction | Dockerfile (racine du dépôt) |
| Instance / région | Free, Frankfurt (`fra`) |
| Port | 8000, HTTP, route `/` |
| Contrôle de santé | HTTP, `GET /api/health` (sans `complet` : aucun accès à Neon), port 8000 |
| Nom de l'appli | neutre, ex. `mes-demarches-test` (jamais `gouv`, `service-public`, `france`) |
| `ENV` | `production` |
| `TRUST_PROXY_HEADERS` | `1` |
| `BUDGET_JOUR_DOLLARS` | `0.50` (décision de Pascal, 15/12) |
| `MISTRAL_API_KEY` | secret Koyeb `{{ secret.MISTRAL_API_KEY }}`, collé par Pascal |
| `DATABASE_URL` | secret Koyeb `{{ secret.DATABASE_URL }}`, collé par Pascal |

## 4. Mesures

### En local (Docker, `--cpus 0.1 --memory 512m`, comme l'instance gratuite)

| Mesure | Résultat |
|---|---|
| Taille de l'image | 293 Mo (non compressée) |
| Démarrage jusqu'à `/api/health` = 200 | **24,5 s** (imports Python : FastAPI ≈ 11 s, SDK Mistral ≈ 8 s sur 0,1 vCPU) |
| `/api/health?complet=1` | 1,1 s ; base ok, `fiches_du` 14/12/2026 |
| Une vraie question (`flux=0`) | 6,6 s ; coût 0,0033 $ |
| Mémoire | 86 Mo au repos, **87 Mo au pic** pendant la réponse (sur 512 Mo) |
| Journal | une ligne `requete=… duree=… type=… fiches=… cout=… http=200` : ni question, ni IP |

Poste de Pascal : l'antivirus (Avast, « Web/Mail Shield ») intercepte le HTTPS. En local seulement, la construction
utilise une copie du Dockerfile avec le certificat racine de l'antivirus à l'étape de construction (jamais dans
l'image finale), et le conteneur reçoit un fichier de certificats en lecture seule (`SSL_CERT_FILE`). Sur Koyeb, rien
de tout cela.

### En ligne (§ 7 de la spec)

À remplir pendant la séance.

## 5. Redéployer et revenir en arrière

- **Redéployer** : `git push` sur `main` → Koyeb reconstruit et redéploie (déploiement automatique) ; sinon console,
  service, **Redeploy**.
- **Revenir en arrière** : console, service, onglet des déploiements, choisir le déploiement précédent et le
  redéployer ; ou `git revert <commit>` puis `git push`.
- **Changer un secret** : menu Secrets, puis **Redeploy** (la valeur n'est lue qu'au déploiement).

## 6. Si l'offre gratuite change

Plus petite instance payante, veille réglable, tâche programmée possible : ≈ quelques dollars par mois selon la
page des prix (offres affichées le 15/12 : Pro 29 $/mois pour l'organisation, plus l'instance). Décision à
prendre avec Pascal ; d'ici là, rien ne coûte (« You will never be charged when using the `free` web Service »).

## 7. Hébergeurs gratuits comparés (15/12/2026, après l'arrêt Koyeb)

Critères : gratuit **sans carte bancaire**, données dans l'UE, Python ASGI ou Docker, HTTPS, sortie vers
`api.mistral.ai` (443) et Neon (5432), en-tête d'IP documenté.

| | alwaysdata (Paris) | blitz.cloud (Regensburg) | Render (San Francisco) |
|---|---|---|---|
| Sources | [offres](https://www.alwaysdata.com/en/offers/), [limites](https://help.alwaysdata.com/fr/docs/caracteristiques-techniques/limites/), [stack HTTP](https://help.alwaysdata.com/fr/docs/hebergement-web/sites/stack-http/), [mentions](https://www.alwaysdata.com/fr/mentions-legales/), CGV (PDF) | [accueil](https://blitz.cloud/), [limites](https://blitz.cloud/docs/limits/), [conditions](https://blitz.cloud/terms/), [imprint](https://blitz.cloud/imprint/), [confidentialité](https://blitz.cloud/privacy/) | [free](https://render.com/docs/free), [prix](https://render.com/pricing), [régions](https://render.com/docs/regions), [terms](https://render.com/terms) |
| Carte bancaire | non documenté | **non** (« without a credit card ») | non documenté (vérification de carte seulement si ajoutée) |
| Lieu | **France** ; CGV : « Aucun transfert de données hors de l'Union européenne » | Allemagne / Finlande (Hetzner) ; **Cloudflare (US)** en frontal | Frankfurt possible ; société américaine |
| Mémoire / CPU | 256 Mo, ¼ CPU | 512 Mo (pool), ½ cœur max | 512 Mo, 0,1 CPU |
| Veille / réveil | arrêt après 30 min d'inactivité (général, configurable) ; réveil non documenté | 30 min ; réveil ≈ 10 s, **seulement par une visite de navigateur** ; pause si aucune personne en 7 jours | 15 min ; réveil ≈ 1 min |
| Docker | **non** sur l'offre gratuite ; Python « Programme utilisateur » (`uvicorn … --port $PORT --host $IP`) | oui (amd64) | oui |
| Requêtes longues (SSE) | « Durée d'une requête : Aucune » | non documenté | non documenté |
| Sorties 443 / 5432 | « Aucun filtrage » | autorisées (tableau des ports) | non documenté |
| IP du visiteur | `X-Forwarded-For` et `X-Real-IP` = IP de l'usager ; **« supprimés des requêtes entrantes s'ils y figurent »** (écrasés) | non documenté | non documenté |
| Journaux | données de connexion : 1 an au plus (CGV, art. R10-13 CPCE) | IP en empreinte quotidienne, ≈ 5 h ; sortie de l'appli jusqu'au redémarrage | 7 jours (offre Hobby) |
| Mentions légales | ALWAYSDATA SARL, RCS Paris 492 893 490, 91 rue du Faubourg Saint-Honoré, 75008 Paris | BlitzWorks UG, HRB 21609 Regensburg | Render Services, Inc., 525 Brannan Street, San Francisco ; tél. 415-319-8186 |
| Réserve | offre gratuite « For **personal** needs » ; compte gratuit suspendable « si la légitimité de ce dernier est contestée » | barre « Made with blitz.cloud » sur les pages HTML ; réveil par la PWA (requête `fetch`) incertain | hors UE (société), réveil 1 min > délai de 45 s |

Avec `client_ip` : chez alwaysdata, l'en-tête n'a qu'une valeur (celle du proxy), donc « dernière entrée » = bonne
IP ; ailleurs, à vérifier par un essai (deux réseaux + faux en-tête).
