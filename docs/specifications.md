# Spécifications – Agent administratif français

Copie locale du document de specs (original : Claude Doc https://claude.ai/artifact/B9G2XrvNvycyXhTkH9N1yA, compte Anthropic d'origine).
Version figée le 02/12/2026. **Ce fichier fait désormais référence** si le document en ligne n'est plus accessible.

## Vision et principes

Un assistant qui répond aux questions administratives françaises à partir des sources officielles, puis prépare et suit les démarches de l'utilisateur, sans jamais agir sans sa validation. Le produit se construit en trois paliers : répondre (MVP), préparer (moyen), agir et suivre (grand).

**Problème.** Une même situation de vie touche souvent plusieurs organismes (CAF, impôts, ANTS, France Travail, CPAM, mairie). Les pièces à fournir, les délais et le vocabulaire sont difficiles à comprendre. Résultat : des dossiers incomplets, des délais ratés et des droits non demandés.

**Utilisateurs cibles**

- Particuliers qui traversent un changement : déménagement, naissance, perte d'emploi, séparation, retraite.
- Étudiants et jeunes actifs : aide au logement, bourse, première déclaration de revenus.
- **Public prioritaire : personnes peu à l'aise avec le numérique, et les aidants ou travailleurs sociaux qui les accompagnent.** L'aidant est souvent celui qui utilise l'outil, pour le compte de la personne.
- Plus tard : indépendants et TPE (périmètre Entreprendre de Service-Public).

**Principes directeurs**

1. **Sourcé ou silencieux.** Chaque réponse cite une fiche officielle datée. Sans source, l'agent dit qu'il ne sait pas.
2. **L'utilisateur garde la main.** L'agent prépare, l'utilisateur valide et soumet. Toute action engageante (envoi, paiement, signature) demande une validation explicite.
3. **Information, pas conseil juridique.** L'agent explique les règles et les démarches. Il ne tranche pas un litige personnel.
4. **Minimum de données.** On ne collecte que ce qu'une démarche exige, et on supprime dès qu'elle est terminée.
5. **Savoir passer la main.** Quand un cas sort du cadre, l'agent oriente vers un humain : France Services, l'organisme concerné, une association ou un avocat.

## Les trois paliers en un coup d'œil

Chaque palier est utilisable seul et finance ou valide le suivant. Les durées et tailles d'équipe sont des ordres de grandeur.

| | Palier 1 – MVP | Palier 2 – Moyen | Palier 3 – Grand |
| --- | --- | --- | --- |
| Promesse | « Je comprends ce que je dois faire » | « Mon dossier est prêt, je n'ai plus qu'à l'envoyer » | « On s'occupe de mes démarches, je valide » |
| Ce que fait l'agent | Répond, cite, oriente, donne une checklist | Pré-remplit formulaires et courriers, vérifie les pièces, rappelle les échéances | Agit sur les sites officiels sous validation, suit les dossiers, enchaîne plusieurs démarches |
| Données utilisateur | Aucune conservée | Profil et coffre de documents chiffré | Plus : courriers reçus, journal d'actions, identité vérifiée |
| Périmètre | Fiches Service-Public Particuliers | 5 à 10 démarches outillées | Événements de vie complets, puis TPE |
| Canaux | PWA mobile, Android d'abord | PWA et appli Google Play (même code) | Plus : messagerie, voix, version pour accompagnants |
| Équipe | 1 à 2 personnes | 3 à 5 personnes | 8 à 15 personnes |
| Durée | 4 à 6 semaines | 3 à 6 mois | 12 à 18 mois |
| Modèle économique | Gratuit, pour apprendre | Freemium ou paiement par démarche | Abonnement et licences B2B2C |
| Condition pour passer au suivant | Réponses fiables et sourcées sur le jeu de test, usage récurrent | Taux de dossiers complets mesurable, volonté de payer | — |

## Palier 1 – MVP : l'agent qui répond

Un agent conversationnel qui répond aux questions sur les droits et démarches des particuliers, avec une source officielle datée pour chaque affirmation. Aucun compte, aucune donnée personnelle conservée.

**Fonctionnalités**

1. **Questions-réponses sourcées.** Format de réponse fixe : réponse courte, étapes, pièces à fournir, coût, délai, lien vers la fiche et date de mise à jour de la fiche.
2. **Questions de clarification.** Avant de répondre, l'agent demande ce qui change la réponse (locataire ou propriétaire, âge, nationalité, département). Au plus deux questions.
3. **Trouver le bon guichet.** Adresse et horaires de la mairie, de la France Services ou de la CAF, via les deux API Annuaire de la DILA : la compétence géographique donne le guichet compétent pour la commune (pas seulement le plus proche), l'annuaire donne ses coordonnées. Le type de guichet vient du bloc « Où s'adresser » de la fiche.
4. **Checklist exportable.** La démarche résumée en liste à cocher, téléchargeable en PDF.
5. **Renvoi vers les simulateurs officiels.** Pour les montants (aides au logement, impôt, prime d'activité), l'agent renvoie vers le simulateur de l'organisme au lieu de calculer lui-même.
6. **Hors périmètre assumé.** Litige personnel, question juridique pointue ou situation d'urgence : l'agent le dit et oriente.
7. **Retour utilisateur.** Pouce haut ou bas et bouton « signaler une erreur » sur chaque réponse.

**Adapté au public prioritaire** : phrases courtes et vocabulaire simple, lecture à voix haute, saisie vocale, affichage en grands caractères. Un mode « j'aide quelqu'un » adapte les réponses à un aidant qui pose la question pour une autre personne. Conformité au RGAA (accessibilité numérique) visée dès le MVP.

**Sources**

- Les fiches pratiques Service-Public Particuliers, publiées en open data sous licence ouverte 2.0 (flux v3.5 ; la v3.3 a été supprimée le 4 mai 2026). Jeu de données : https://www.data.gouv.fr/datasets/fiches-pratiques-et-ressources-de-service-public-gouv-fr-particuliers
- Une version découpée et vectorisée de ces fiches existe (https://www.data.gouv.fr/datasets/fiches-pratiques-service-public-fr-vectorisees), non retenue (vecteurs non Mistral, fraîcheur), utile comme référence.
- Les API Annuaire de l'administration et Compétence géographique des services locaux (accès libre et gratuit, sans clé), plus l'API Découpage administratif (geo.api.gouv.fr) pour passer d'un nom de commune ou d'un code postal au code INSEE. https://api.gouv.fr/les-api/api-annuaire-administration-services-publics
- En option : Légifrance pour citer l'article de loi derrière une règle.

**Hors périmètre du MVP** : remplir des formulaires, se connecter aux comptes de l'utilisateur, lire ses documents, calculer des montants d'aides.

**Critères d'acceptation**

- Un jeu de test d'environ 200 vraies questions, annotées avec la bonne fiche et la bonne réponse.
- Au moins 90 % des réponses citent la bonne fiche.
- Aucun montant, délai ou date limite donné sans source.
- Sur les questions hors périmètre du jeu de test, l'agent oriente au lieu d'inventer.
- Le jeu de test est relancé automatiquement à chaque mise à jour des fiches.

## Interface du palier 1 : une PWA mobile

L'interface est une application web progressive (PWA) pensée d'abord pour les téléphones Android. Elle s'ouvre dans Chrome et s'installe sur l'écran d'accueil sans passer par le Play Store. Un emballage Google Play viendra au palier 2, avec le même code.

**Maquette (trois écrans)** — voir `docs/reprise/maquette_pwa.md` pour la description détaillée :
1. **Choisir** (accueil) : titre « Mes démarches », interrupteur « J'aide quelqu'un », question « Que voulez-vous faire ? », 6 tuiles (Je déménage, J'ai perdu mon emploi, Mes papiers, La CAF, Je m'occupe d'un proche, Autre sujet), gros bouton micro « Appuyez pour parler », champ « Écrire ma question ».
2. **Comprendre** (réponse) : bulle de la question, réponse en une phrase en gras, bouton « Écouter », étapes numérotées, « Plus de détails ▾ », « Source : Service-Public.fr — mise à jour le jj/mm/aaaa », boutons « Ma checklist » et « Envoyer », « Utile ? Oui / Non », « Signaler une erreur ».
3. **Agir** (checklist) : cases à cocher, bloc « Où aller ? » (mairie la plus proche, adresse et horaires, Appeler · Itinéraire), « Télécharger en PDF », « Envoyer à quelqu'un » (SMS, WhatsApp ou mail via le partage Android).

**Indications de conception**

- **La voix d'abord.** Le bouton micro est le plus gros élément de l'accueil. Reconnaissance vocale du navigateur pour commencer, Voxtral en secours.
- **Des tuiles plutôt qu'un champ vide.** Six situations de vie au plus sur l'accueil ; le champ texte reste disponible en bas.
- **Réponse en couches.** Une phrase en gras, trois à cinq étapes numérotées, puis « Plus de détails » replié. Bouton « Écouter » toujours visible.
- **Source toujours affichée** sous la réponse : nom de la fiche et date de mise à jour.
- **Partage natif du téléphone.** « Envoyer à quelqu'un » ouvre le menu de partage Android (SMS, WhatsApp, mail) : rien ne passe par un serveur tiers.
- **Sans compte.** Les dernières réponses et checklists restent sur le téléphone, lisibles hors connexion.
- **Lisible pour tous.** Texte de 18 px minimum, zones tactiles de 48 px, contrastes conformes au RGAA, aucune information portée par la seule couleur, deux niveaux de navigation au plus.
- **Légère.** Pas de framework lourd ; la page doit rester rapide en 4G faible et sur un téléphone ancien.
- **Transparente.** Mention « vous parlez à une IA » et lien vers les conditions d'utilisation sur chaque écran.

## Palier 2 – Moyen : l'agent qui prépare

L'agent prépare un dossier complet et vérifié pour une liste fermée de démarches. L'utilisateur l'envoie lui-même sur le site officiel ou au guichet.

**Démarches outillées au lancement (à choisir parmi)**

| Démarche | Ce que l'agent produit | Organisme |
| --- | --- | --- |
| Changement d'adresse | Liste des organismes à prévenir, textes prêts à coller | Service-Public, CAF, impôts, banques |
| Aide au logement | Dossier préparé, pièces vérifiées, renvoi vers le simulateur | CAF ou MSA |
| Carte d'identité ou passeport | Aide à la pré-demande, liste des pièces, mairies avec rendez-vous | ANTS, mairie |
| Contestation d'amende | Courrier de contestation structuré, délais rappelés | ANTAI |
| Recours gracieux ou réclamation | Courrier argumenté à partir des faits donnés par l'utilisateur | Tout organisme |
| Complémentaire santé solidaire | Dossier et pièces | Assurance maladie |
| Inscription demandeur d'emploi | Préparation et pièces | France Travail |

**Choix lié au public prioritaire** : on commence par les démarches les plus fréquentes chez les personnes accompagnées (aide au logement, complémentaire santé solidaire, changement d'adresse, inscription France Travail, carte d'identité). Le mode aidant (point 7) est livré dès le début du palier 2. À confirmer avec les questions les plus posées pendant le MVP.

**Fonctionnalités**

1. **Compte et profil de situation.** Foyer, logement, statut professionnel, département.
2. **Coffre de documents chiffré.** Suppression en un clic, effacement automatique après une durée choisie.
3. **Pré-remplissage.** Formulaires Cerfa en PDF et courriers types.
4. **Vérification des pièces.** OCR (Mistral OCR) pour détecter une pièce manquante, périmée ou au mauvais nom.
5. **Détection de droits.** OpenFisca signale les aides probables (estimation, renvoi vers le simulateur officiel).
6. **Échéancier et rappels.**
7. **Mode aidant.** Un proche ou un travailleur social invité sur un dossier, droits limités et révocables.
8. **Preuve d'envoi.** Empreinte horodatée du dossier envoyé : on garde les deux options. L'horodatage eIDAS par défaut, pour sa valeur juridique reconnue. L'ancrage blockchain en complément, pour une preuve publique que n'importe qui peut vérifier. Seule l'empreinte du dossier est publiée, jamais son contenu.

**Hors périmètre du palier 2** : se connecter aux comptes de l'utilisateur, soumettre à sa place, payer.

**Critères de succès** : dossiers acceptés du premier coup, temps moyen de préparation, retour pour une deuxième démarche, volonté de payer.

## Palier 3 – Grand : l'agent qui agit et suit

L'agent réalise les démarches sur les sites officiels, sous les yeux de l'utilisateur et avec sa validation, puis suit les dossiers. Il raisonne en événements de vie.

1. Action sur les sites officiels (session ouverte par l'utilisateur, jamais d'identifiants stockés, pause avant toute action engageante).
2. Mandat explicite (ce que l'agent peut faire, sur quels sites, jusqu'à quand).
3. Journal d'actions infalsifiable.
4. Événements de vie (déménagement, naissance, perte d'emploi) : plan complet exécuté étape par étape.
5. Boîte aux lettres administrative (courriels et courriers scannés, échéances).
6. Identité vérifiée (EUDI Wallet / France Identité, conditions d'accès pour un acteur privé à vérifier).
7. Nouveaux canaux (mobile, messagerie, voix, langues).
8. Version pour accompagnants (B2B2C : France Services, CCAS, associations, RH, mutuelles).
9. Extension aux professionnels (fiches Entreprendre).
10. Option paiement au résultat (séquestre classique ou stablecoin).

**Critères de succès** : démarches menées à terme, zéro action hors mandat, délai moyen par événement de vie, structures partenaires actives.

## Architecture technique

Un orchestrateur d'agent unique (LLM avec outils, questions de clarification, citations ; mandat contrôlé dans le code) et des outils ajoutés palier par palier :

| Outil | Contenu | Palier |
| --- | --- | --- |
| Recherche sourcée | Fiches Service-Public, Légifrance en option | P1 |
| Annuaire | API Annuaire et Compétence géographique (DILA) | P1 |
| Moteur de règles | OpenFisca, estimation des droits | P2 |
| Documents | Cerfa et courriers remplis, lecture des pièces (OCR) | P2 |
| Coffre et profil | Documents chiffrés, effacement automatique | P2 |
| Navigateur piloté | Session de l'utilisateur, pause avant chaque envoi | P3 |

Interfaces : PWA mobile au palier 1 · appli Google Play au palier 2 · voix, messagerie et accompagnants au palier 3. Socle transverse : ingestion quotidienne des sources · jeu de test relancé à chaque mise à jour · journal d'actions signé.

**Stack**

- **Modèle** : Mistral via l'API (Mistral Large pour répondre, Mistral Small pour les tâches simples), format de réponse imposé, citations obligatoires.
- **Recherche** : PostgreSQL avec pgvector (Neon, offre gratuite, Francfort), embeddings mistral-embed, recherche hybride (mots-clés et vecteurs), ingestion quotidienne du flux DILA.
- **Backend** : Python (FastAPI), qui sert aussi la PWA (HTML, CSS et JavaScript légers, manifeste et service worker).
- **Règles** : OpenFisca (palier 2).
- **Documents** : Cerfa, Mistral OCR, stockage chiffré dans l'UE (palier 2).
- **Navigateur** : extension ou application de bureau (palier 3).
- **Évaluation** : jeu de test versionné, lancé en intégration continue et à chaque mise à jour des sources.

**Choix : uniquement Mistral pour l'IA de l'application.** Texte, embeddings, OCR, voix en option (Voxtral). La bibliothèque de documents de l'API Agents de Mistral (RAG clé en main, bêta) n'est pas retenue : on garde notre propre index pour contrôler les citations et mesurer la qualité. FastAPI reste nécessaire pour cacher la clé API et faire tourner la recherche côté serveur. (Outil de développement : Claude Code ou Mistral Vibe ; AGENTS.md sert de référence aux deux.)

## Cadre juridique, RGPD et sécurité

| Sujet | Ce qu'il implique | Palier |
| --- | --- | --- |
| Réutilisation des fiches et de l'annuaire | Licence ouverte 2.0. Mentions : Service-Public.gouv.fr / DILA, URL de téléchargement, nom et date du fichier. Une page Service-Public mentionne qu'un usage commercial requiert l'accord de la DILA : à confirmer (donnees-dila@dila.gouv.fr) avant toute monétisation. | 1 |
| Consultation juridique réglementée | Loi du 31 décembre 1971 : rester sur de l'information et de l'aide aux démarches, le dire dans les CGU. | 1 à 3 |
| RGPD | Données sensibles. AIPD probable, hébergement UE, conservation courte, effacement, contrat avec le fournisseur du modèle excluant l'entraînement (option désactivée côté Mistral). | 2 et 3 |
| AI Act | Informer l'utilisateur qu'il parle à une IA ; vérifier le classement de la version B2B2C. | 1 à 3 |
| API de données de l'État | API Particulier réservée aux administrations / missions de service public. | 2 et 3 |
| Identifiants FranceConnect | Ne jamais les demander ni les stocker. | 3 |
| Sécurité | Chiffrement, cloisonnement, protection contre l'injection de consignes, tests d'intrusion. | 2 et 3 |
| Responsabilité | CGU, assurance RC pro, correction rapide des erreurs. | 2 et 3 |

## Risques, métriques et prochaines étapes

| Risque | Conséquence | Parade |
| --- | --- | --- |
| Réponse fausse ou obsolète | Droit perdu, délai raté | Sources obligatoires, jeu de test relancé, date de mise à jour affichée |
| Sites officiels qui changent | Pilotage du navigateur cassé | Palier 3 limité aux démarches stables |
| Fuite de documents | Atteinte à la vie privée | Chiffrement, effacement, aucun identifiant stocké |
| Injection de consignes | Action non voulue | Mandat appliqué par le code, validation humaine |
| Concurrence de l'État | Assistant public gratuit | Se différencier sur les paliers 2 et 3 |
| Requalification en conseil juridique | Risque pénal et commercial | Périmètre clair, avis juridique avant le palier 2 |

**Métriques dès le MVP** : bonne source, erreurs signalées, questions hors périmètre, utilisateurs récurrents, démarches les plus demandées.
