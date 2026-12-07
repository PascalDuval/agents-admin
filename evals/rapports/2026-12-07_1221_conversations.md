# Conversations de l'agent (clarification)

- Date : 2026-12-07T12:21:38
- Label : J15 final (J14)
- Commit : cbd1c75
- Prompt : C6

- Conversations : 6 · avec clarification : 1 · plus de 2 questions : 0 · erreurs : 0
- Coût total estimé : 0.0234 $

| N° | Question | Questions posées | Type final | Source | Attendu |
|---|---|---:|---|---|---|
| A1 | Où refaire ma carte d'identité ? J'habite à Nantua. | 0 | reponse | F21089 | Mairie de Nantua (adresse, téléphone, horaires) + phrase « vérifiez qu'elle délivre les cartes d'identité » et lien ANTS |
| A2 | J'habite Lyon 69003, où faire ma demande d'aide au logement ? | 0 | reponse | F12006 | Caf du Rhône compétente pour Lyon 3e |
| A3 | Où envoyer mes feuilles de soins ? J'habite à Brest. | 0 | reponse | F11616 | CPAM du Finistère, accueil de Brest |
| A4 | Je ne sais pas faire en ligne, où demander la prime d'activité ? J'habite à Brénod. | 0 | reponse | F2882 | France Services compétente pour Brénod (01) |
| A5 | Où refaire ma carte d'identité ? Mon code postal est 01130. | 1 | reponse | F21089 | Question « Quelle est votre commune ? » avec les communes du 01130, puis mairie de la commune choisie |
| A6 | Où refaire ma carte d'identité ? J'habite à Zorglubville. | 0 | reponse | F21089 | Message clair (commune introuvable), aucune adresse inventée |

## Conversations

### A1

Attendu : Mairie de Nantua (adresse, téléphone, horaires) + phrase « vérifiez qu'elle délivre les cartes d'identité » et lien ANTS

**Usager :** Où refaire ma carte d'identité ? J'habite à Nantua.

**Agent (reponse) :**

```text
Vous pouvez refaire votre carte d'identité dans n'importe quelle mairie équipée, pas forcément à Nantua.

Étapes
1. Choisissez une mairie équipée d'une station d'enregistrement. [F21089]
2. Prenez rendez-vous en ligne via le moteur de recherche de l'ANTS. [F21089]

Où s'adresser
une mairie équipée d'une station d'enregistrement [F21089]

Où aller (Nantua (01))
Mairie - Nantua
  17 rue de l'Hôtel-de-Ville
  01130 Nantua
  Téléphone : 04 74 75 20 55
  Horaires :
    Du lundi au mercredi : 8 h 30 – 12 h, 13 h 30 – 17 h
    Jeudi : 8 h 30 – 12 h
    Vendredi : 8 h 30 – 12 h, 13 h 30 – 17 h
  Site : https://www.nantua.fr/
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/auvergne-rhone-alpes/ain/7c7f6ca1-3bad-4a18-bc08-fda6cb2fa08d
  (mise à jour le 06/03/2025)

Toutes les mairies ne délivrent pas les cartes d'identité et les passeports : vérifiez que celle-ci le fait, ou trouvez une mairie habilitée : https://passeport.ants.gouv.fr/services/geolocaliser-une-mairie-habilitee
Annuaire : Service-Public.gouv.fr / DILA

Source : Service-Public.gouv.fr / DILA
Source : Renouvellement de la carte d'identité d'un majeur (https://www.service-public.gouv.fr/particuliers/vosdroits/F21089) — mise à jour le 13/11/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### A2

Attendu : Caf du Rhône compétente pour Lyon 3e

**Usager :** J'habite Lyon 69003, où faire ma demande d'aide au logement ?

**Agent (reponse) :**

```text
Pour une aide au logement, faites votre demande en ligne sur le site de la Caf.

Étapes
1. Faites la demande d’APL en ligne sur le site de la Caf. [F12006]

Délai
Délai moyen de traitement : environ 1,2 mois si dossier complet. [F12006]

Où s'adresser
la Caf (caisse d'allocations familiales) [F12006]

Où aller (Lyon 3e Arrondissement (69))
Caisse d'allocations familiales (Caf) du Rhône - siège de Lyon
  67 boulevard Vivier-Merle
  69409 Lyon Cedex 3
  Téléphone : 32 30 (Accueil téléphonique du lundi au vendredi de 9h à 16h30)
  Téléphone : 0 969 32 52 52 (Pour les étudiants)
  Horaires :
    Du lundi au mercredi : 8 h – 16 h
    Jeudi : 8 h – 13 h
    Vendredi : 8 h – 16 h
  Site : https://www.caf.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/auvergne-rhone-alpes/rhone/c3ae7e56-65d4-4a31-b053-cb1192f534c2
  (mise à jour le 23/10/2026)

Annuaire : Service-Public.gouv.fr / DILA

Source : Service-Public.gouv.fr / DILA
Source : Aide personnalisée au logement (APL) (https://www.service-public.gouv.fr/particuliers/vosdroits/F12006) — mise à jour le 01/07/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### A3

Attendu : CPAM du Finistère, accueil de Brest

**Usager :** Où envoyer mes feuilles de soins ? J'habite à Brest.

**Agent (reponse) :**

```text
Envoyez votre feuille de soins papier à votre CPAM par courrier ou déposez-la dans un point d'accueil de votre département.

Étapes
1. Envoyez la feuille de soins par courrier postal affranchi à votre CPAM. [F11616]
2. Ou déposez-la directement dans un point d'accueil de votre département. [F11616]

Pièces à fournir
- Joignez l'ordonnance si les soins ou produits nécessitent une prescription médicale. [F11616]

Délai
2 ans maximum à partir de la date du soin pour une maladie. [F11616]

Où s'adresser
votre CPAM [F11616]

Où aller (Brest (29))
Caisse primaire d'assurance maladie (CPAM) du Finistère - siège de Brest - Bellevue
  1 rue de Savoie
  29282 Brest
  Téléphone : 36 46 (Accueil téléphonique du lundi au vendredi de 8h30 à 17h)
  Téléphone : +33 184 90 36 46 (Depuis l’étranger)
  Horaires :
    Du lundi au vendredi : 8 h 30 – 12 h 30, 13 h 30 – 17 h
  Uniquement sur rendez-vous en accueil ou téléphonique.
  Site : https://www.ameli.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/bretagne/finistere/d084cd42-3bb0-4c48-a4c3-6f25c0f20e16
  (mise à jour le 08/10/2025)

Caisse primaire d'assurance maladie (CPAM) du Finistère - accueil de Brest - Square Marc-Sangnier
  8 square Marc-Sangnier
  29200 Brest
  Téléphone : 36 46 (Accueil téléphonique du lundi au vendredi de 8h30 à 17h30)
  Téléphone : +33 184 90 36 46 (Depuis l’étranger)
  Horaires :
    Du lundi au vendredi : 8 h 30 – 12 h 30, 13 h 30 – 17 h
  Uniquement sur rendez-vous en accueil ou téléphonique.
  Site : https://www.ameli.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/bretagne/finistere/d59c7343-bc7b-4ea1-8896-9a8f7715f2de
  (mise à jour le 07/10/2025)

Annuaire : Service-Public.gouv.fr / DILA

Autres pistes
- Feuille de soins électronique : Si vous avez utilisé votre carte Vitale, aucune démarche n'est nécessaire : le professionnel de santé transmet la feuille de soins électronique. [F11616]

À savoir
- Si le montant est inférieur à 100 €, vous pouvez l'envoyer via l'application Compte ameli sur smartphone. [F11616]

Source : Service-Public.gouv.fr / DILA
Source : Feuille de soins (https://www.service-public.gouv.fr/particuliers/vosdroits/F11616) — mise à jour le 01/10/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### A4

Attendu : France Services compétente pour Brénod (01)

**Usager :** Je ne sais pas faire en ligne, où demander la prime d'activité ? J'habite à Brénod.

**Agent (reponse) :**

```text
Vous pouvez demander la prime d'activité en ligne ou auprès de la Caf (caisse d'allocations familiales).

Étapes
1. Faites la demande en ligne sur le site de la Caf. [F2882]
2. Si vous ne pouvez pas faire en ligne, contactez votre Caf pour une aide. [F34700]

Où s'adresser
la Caf (caisse d'allocations familiales) [F2882]

Où aller (Brénod (01))
France services - Nantua
  33 rue de l'Hôtel-de-Ville
  01100 Nantua
  Téléphone : 09 62 66 27 35
  Horaires :
    Lundi et mardi : 9 h – 12 h 30, 13 h 30 – 16 h 30
    Mercredi : 9 h – 13 h
    Jeudi et vendredi : 9 h – 12 h 30, 13 h 30 – 16 h 30
  Site : https://www.france-services.gouv.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/auvergne-rhone-alpes/ain/7d1879cd-a1aa-417c-9ca4-ed51b7b64e7b
  (mise à jour le 24/04/2026)

France services - Izernore
  Bureau de poste
  551 Grande-Rue
  01580 Izernore
  Téléphone : 04 74 49 13 14
  Horaires :
    Du mardi au vendredi : 9 h – 12 h, 14 h – 16 h 30
    Samedi : 9 h – 12 h
  Site : https://www.france-services.gouv.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/auvergne-rhone-alpes/ain/71009558-6191-488e-ab63-d80ae879febe
  (mise à jour le 05/05/2026)

Annuaire : Service-Public.gouv.fr / DILA

Source : Service-Public.gouv.fr / DILA
Source : Prime d'activité : salarié ou fonctionnaire (https://www.service-public.gouv.fr/particuliers/vosdroits/F2882) — mise à jour le 01/06/2026
Autre source : Prime d'activité : congé parental, sabbatique, sans solde ou disponibilité (https://www.service-public.gouv.fr/particuliers/vosdroits/F34700) — mise à jour le 01/04/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### A5

Attendu : Question « Quelle est votre commune ? » avec les communes du 01130, puis mairie de la commune choisie

**Usager :** Où refaire ma carte d'identité ? Mon code postal est 01130.

**Agent (clarification) :**

```text
Pour bien vous répondre, j'ai besoin d'une précision :

Quelle est votre commune ?
  1. Belleydoux (01)
  2. Charix (01)
  3. Échallon (01)
  4. Giron (01)
  5. Le Poizat-Lalleyriat (01)
  6. Nantua (01)
  7. Les Neyrolles (01)
  8. Plagne (01)
  9. Saint-Germain-de-Joux (01)
  10. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Nantua (01)

**Agent (reponse) :**

```text
Vous pouvez refaire votre carte d'identité dans n'importe quelle mairie équipée, pas seulement à Nantua.

Étapes
1. Choisissez une mairie équipée d'une station d'enregistrement. [F21089]
2. Prenez rendez-vous, car de nombreuses mairies l'exigent. [F21089]

Où s'adresser
une mairie équipée d'une station d'enregistrement [F21089]

Où aller (Nantua (01))
Mairie - Nantua
  17 rue de l'Hôtel-de-Ville
  01130 Nantua
  Téléphone : 04 74 75 20 55
  Horaires :
    Du lundi au mercredi : 8 h 30 – 12 h, 13 h 30 – 17 h
    Jeudi : 8 h 30 – 12 h
    Vendredi : 8 h 30 – 12 h, 13 h 30 – 17 h
  Site : https://www.nantua.fr/
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/auvergne-rhone-alpes/ain/7c7f6ca1-3bad-4a18-bc08-fda6cb2fa08d
  (mise à jour le 06/03/2025)

Toutes les mairies ne délivrent pas les cartes d'identité et les passeports : vérifiez que celle-ci le fait, ou trouvez une mairie habilitée : https://passeport.ants.gouv.fr/services/geolocaliser-une-mairie-habilitee
Annuaire : Service-Public.gouv.fr / DILA

Autres pistes
- Trouver une mairie équipée : Utilisez le moteur de recherche de l'ANTS pour trouver un rendez-vous. [F21089]

Source : Service-Public.gouv.fr / DILA
Source : Renouvellement de la carte d'identité d'un majeur (https://www.service-public.gouv.fr/particuliers/vosdroits/F21089) — mise à jour le 13/11/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### A6

Attendu : Message clair (commune introuvable), aucune adresse inventée

**Usager :** Où refaire ma carte d'identité ? J'habite à Zorglubville.

**Agent (reponse) :**

```text
Vous pouvez refaire votre carte d'identité dans n'importe quelle mairie équipée, même hors de Zorglubville.

Étapes
1. Choisissez une mairie équipée et prenez rendez-vous. [F21089]
2. Présentez-vous en personne avec les documents demandés. [F21089]

Où s'adresser
une mairie équipée d'une station d'enregistrement [F21089]

Où aller
Je ne trouve pas de commune « Zorglubville ». Vérifiez l'orthographe ou indiquez votre code postal.

Autres pistes
- Trouver une mairie équipée : Utilisez le moteur de recherche de l'ANTS pour trouver un rendez-vous. [F21089]

Source : Service-Public.gouv.fr / DILA
Source : Renouvellement de la carte d'identité d'un majeur (https://www.service-public.gouv.fr/particuliers/vosdroits/F21089) — mise à jour le 13/11/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

