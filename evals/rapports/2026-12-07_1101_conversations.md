# Conversations de l'agent (clarification)

- Date : 2026-12-07T11:01:40
- Label : J14 annuaire : A2, A3, A5 rejoués (code postal, MSA)
- Commit : 8480cbd
- Prompt : C5

- Conversations : 3 · avec clarification : 1 · plus de 2 questions : 0 · erreurs : 0
- Coût total estimé : 0.0117 $

| N° | Question | Questions posées | Type final | Source | Attendu |
|---|---|---:|---|---|---|
| A2 | J'habite Lyon 69003, où faire ma demande d'aide au logement ? | 0 | reponse | F12006 | Caf du Rhône compétente pour Lyon 3e |
| A3 | Où envoyer mes feuilles de soins ? J'habite à Brest. | 0 | reponse | F11616 | CPAM du Finistère, accueil de Brest |
| A5 | Où refaire ma carte d'identité ? Mon code postal est 01130. | 1 | reponse | F21089 | Question « Quelle est votre commune ? » avec les communes du 01130, puis mairie de la commune choisie |

## Conversations

### A2

Attendu : Caf du Rhône compétente pour Lyon 3e

**Usager :** J'habite Lyon 69003, où faire ma demande d'aide au logement ?

**Agent (reponse) :**

```text
Pour une aide au logement à Lyon, faites votre demande en ligne sur le site de la Caf.

Étapes
1. Faites la demande en ligne sur le site de la Caf. [F12006]

Où s'adresser
la Caf (caisse d'allocations familiales) [F12006]

Où aller (Lyon 3e Arrondissement (69))
Caisse d'allocations familiales (Caf) du Rhône - siège de Lyon
  67 boulevard Vivier-Merle
  69409 Lyon Cedex 3
  Téléphone : 32 30 ou 0 969 32 52 52
  Horaires :
    Du lundi au mercredi : 8 h – 16 h
    Jeudi : 8 h – 13 h
    Vendredi : 8 h – 16 h
  Site : https://www.caf.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/auvergne-rhone-alpes/rhone/c3ae7e56-65d4-4a31-b053-cb1192f534c2
  (mise à jour le 23/10/2026)

Annuaire : Service-Public.gouv.fr / DILA

Autres pistes
- Si vous dépendez du régime agricole : Faites la demande en ligne ou par courrier auprès de la MSA. [F12006]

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
- Joignez l'ordonnance si les soins nécessitent une prescription médicale. [F11616]

Délai
2 ans maximum à partir de la date du soin. [F11616]

Où s'adresser
votre CPAM [F11616]

Où aller (Brest (29))
Caisse primaire d'assurance maladie (CPAM) du Finistère - siège de Brest - Bellevue
  1 rue de Savoie
  29282 Brest
  Téléphone : 36 46 ou +33 184 90 36 46
  Horaires :
    Du lundi au vendredi : 8 h 30 – 12 h 30, 13 h 30 – 17 h
  Uniquement sur rendez-vous en accueil ou téléphonique.
  Site : https://www.ameli.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/bretagne/finistere/d084cd42-3bb0-4c48-a4c3-6f25c0f20e16
  (mise à jour le 08/10/2025)

Caisse primaire d'assurance maladie (CPAM) du Finistère - accueil de Brest - Square Marc-Sangnier
  8 square Marc-Sangnier
  29200 Brest
  Téléphone : 36 46 ou +33 184 90 36 46
  Horaires :
    Du lundi au vendredi : 8 h 30 – 12 h 30, 13 h 30 – 17 h
  Uniquement sur rendez-vous en accueil ou téléphonique.
  Site : https://www.ameli.fr
  Fiche de l'annuaire : https://lannuaire.service-public.gouv.fr/bretagne/finistere/d59c7343-bc7b-4ea1-8896-9a8f7715f2de
  (mise à jour le 07/10/2025)

Annuaire : Service-Public.gouv.fr / DILA

À savoir
- Si le montant est inférieur à 100 €, vous pouvez l'envoyer via l'application Compte ameli sur smartphone. [F11616]

Source : Service-Public.gouv.fr / DILA
Source : Feuille de soins (https://www.service-public.gouv.fr/particuliers/vosdroits/F11616) — mise à jour le 01/10/2026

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
Vous pouvez refaire votre carte d'identité dans n'importe quelle mairie équipée, avec ou sans rendez-vous selon la mairie.

Étapes
1. Choisissez une mairie équipée d'une station d'enregistrement. [F21089]
2. Préparez une pré-demande en ligne pour gagner du temps (facultatif). [F21089]

Coût
Gratuit si vous présentez votre ancienne carte. [F21089]

Où s'adresser
une mairie équipée [F21089]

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

