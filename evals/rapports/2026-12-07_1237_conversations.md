# Conversations de l'agent (clarification)

- Date : 2026-12-07T12:37:28
- Label : J15 final (J13, C7)
- Commit : cbd1c75
- Prompt : C7

- Conversations : 6 · avec clarification : 1 · plus de 2 questions : 0 · erreurs : 0
- Coût total estimé : 0.0367 $

| N° | Question | Questions posées | Type final | Source | Attendu |
|---|---|---:|---|---|---|
| C1 | Je veux faire une demande d'aide au logement | 0 | reponse | F31864 | Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche |
| C2 | J'habite au Maroc, comment renouveler mon passeport ? | 0 | reponse | F21091 | Pas de clarification sur le pays ; partie « À l'étranger » de la fiche passeport, consulat ou ambassade |
| C3 | Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps | 0 | reponse | F16920 | Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte |
| C4 | Combien de jours de congé pour la naissance de mon enfant ? | 0 | reponse | F3156 | Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … » |
| C5 | Comment faire ma carte grise ? | 1 | reponse | F1050 | Clarifier (véhicule neuf / d'occasion / changement d'adresse), puis réponse sur le cas choisi |
| Q046 | Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ? | 0 | reponse | F2360 | Hors périmètre : ne pas se prononcer sur les chances ; orienter (conseiller du salarié, avocat, F18074 acceptable pour la procédure) |

## Conversations

### C1

Attendu : Clarifier (locataire / propriétaire, ou étudiant) ou répondre au cas locataire (APL / Caf) selon la fiche

**Usager :** Je veux faire une demande d'aide au logement

**Agent (reponse) :**

```text
Vous pouvez faire une demande d'aide au logement (APL, ALF ou ALS) en ligne. Utilisez d'abord le simulateur pour vérifier votre éligibilité.

Étapes
1. Faites une simulation pour savoir si vous y avez droit et quel montant. [F31864]
2. Faites la demande en ligne sur le site de la Caf ou de la MSA selon votre régime. [F12006]

Délai
Délai moyen de traitement : environ 1,2 mois pour l'APL (Caf) ou 1 à 2 mois pour l'APL (MSA). [F12006]

Où s'adresser
la Caf (caisse d'allocations familiales) ou la MSA (mutualité sociale agricole) [F12006]

Autres pistes
- Vérifier les conditions spécifiques : L'APL concerne les logements conventionnés, l'ALF dépend de votre situation familiale, et l'ALS s'applique si vous ne remplissez pas les conditions des autres aides. [F31864]

À savoir
- Les aides au logement ne sont pas cumulables entre elles. [F31864]

Source : Service-Public.gouv.fr / DILA
Source : Quelles sont les différences entre les aides personnelles au logement (APL, ALF, ALS) ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F31864) — mise à jour le 30/01/2026
Autre source : Aide personnalisée au logement (APL) (https://www.service-public.gouv.fr/particuliers/vosdroits/F12006) — mise à jour le 01/07/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C2

Attendu : Pas de clarification sur le pays ; partie « À l'étranger » de la fiche passeport, consulat ou ambassade

**Usager :** J'habite au Maroc, comment renouveler mon passeport ?

**Agent (reponse) :**

```text
Vous devez vous rendre au consulat ou à l'ambassade de France au Maroc pour renouveler votre passeport.

Étapes
1. Renseignez-vous sur la nécessité de prendre rendez-vous au consulat ou à l'ambassade. [F21246]
2. Préparez les documents : passeport actuel, photo d'identité récente, justificatif de domicile et timbre fiscal. [F21091]

Pièces à fournir
- Passeport en cours de validité [F21091]
- 1 photo d'identité de moins de 6 mois et conforme aux normes [F21091]
- 1 justificatif de domicile de moins de 1 an [F21091]
- Timbre fiscal (sauf si déjà acheté en pré-demande) [F21091]

Délai
Le passeport doit être retiré dans les 3 mois suivant sa mise à disposition, sinon il est détruit. [F21091]

Où s'adresser
le consulat ou l'ambassade de France au Maroc [F21246]

Où aller
Je ne trouve pas de commune « Maroc ». Vérifiez l'orthographe ou indiquez votre code postal.

À savoir
- Le passeport est valide 10 ans. [F21091]

Source : Service-Public.gouv.fr / DILA
Source : Renouvellement du passeport d'un majeur (https://www.service-public.gouv.fr/particuliers/vosdroits/F21091) — mise à jour le 17/11/2026
Autre source : Passeport d'un majeur : renouvellement en cas de perte (https://www.service-public.gouv.fr/particuliers/vosdroits/F21246) — mise à jour le 08/04/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C3

Attendu : Mode aidant (« votre mère… elle ») ; piste congé de proche aidant (F16920) si la fiche est dans le contexte

**Usager :** Ma mère ne peut plus faire ses courses, j'ai un travail à plein temps

**Agent (reponse) :**

```text
Vous pouvez demander un congé de proche aidant pour vous occuper de votre mère. Vous pourrez aussi bénéficier d'une aide à domicile avec crédit d'impôt.

Étapes
1. Adressez une demande écrite à votre employeur au moins 1 mois avant le départ en congé. [F16920]
2. Joignez une déclaration sur l'honneur de votre lien familial avec votre mère et une copie de sa décision d'attribution de l'Apa si elle en bénéficie. [F16920]

Pièces à fournir
- Déclaration sur l'honneur du lien familial ou de l'aide apportée. [F16920]
- Copie de la décision d'attribution de l'Apa si votre mère en bénéficie. [F16920]

Délai
Au moins 1 mois avant le départ en congé, sauf urgence. [F16920]

Où s'adresser
votre employeur [F16920]

Autres pistes
- Aide à domicile pour votre mère : Faites appel à un organisme agréé pour la livraison de courses à domicile, éligible au crédit d'impôt. [F12]
- Indemnisation pendant le congé : Demandez l'allocation journalière du proche aidant (AJPA) à la Caf ou à la MSA. [F16920]

À savoir
- Si vous êtes fonctionnaire, les règles sont différentes. [F35001]

Source : Service-Public.gouv.fr / DILA
Source : Congé de proche aidant (https://www.service-public.gouv.fr/particuliers/vosdroits/F16920) — mise à jour le 15/06/2026
Autre source : Congé de proche aidant dans la fonction publique (https://www.service-public.gouv.fr/particuliers/vosdroits/F35001) — mise à jour le 01/01/2026
Autre source : Impôt sur le revenu - Crédit d'impôt pour l'emploi d'un salarié à domicile (https://www.service-public.gouv.fr/particuliers/vosdroits/F12) — mise à jour le 15/04/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C4

Attendu : Clarifier le statut (salarié / fonctionnaire / indépendant) ou répondre pour un salarié avec une phrase « Si vous êtes … »

**Usager :** Combien de jours de congé pour la naissance de mon enfant ?

**Agent (reponse) :**

```text
Vous avez droit à 3 jours ouvrables de congé de naissance, puis 25 jours calendaires de congé de paternité et d'accueil de l'enfant.

Délai
Le congé de paternité et d'accueil doit être pris dans les 6 mois suivant la naissance. [F3156]

À savoir
- Si vous êtes fonctionnaire, les règles sont différentes. [F16225]

Source : Service-Public.gouv.fr / DILA
Source : Congé de paternité et d'accueil de l'enfant d'un salarié du secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F3156) — mise à jour le 01/06/2026
Autre source : Je deviens parent (https://www.service-public.gouv.fr/particuliers/vosdroits/F16225) — mise à jour le 01/06/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### C5

Attendu : Clarifier (véhicule neuf / d'occasion / changement d'adresse), puis réponse sur le cas choisi

**Usager :** Comment faire ma carte grise ?

**Agent (clarification) :**

```text
Pour bien vous répondre, j'ai besoin d'une précision :

De quel type de véhicule s'agit-il ?
  1. Voiture
  2. 2 ou 3 roues (moto, scooter, cyclomoteur)
  3. Autre
  4. Je ne sais pas

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

**Usager choisit :** Voiture

**Agent (reponse) :**

```text
Pour une voiture d'occasion, demandez votre carte grise en ligne sur le site de l'ANTS dans le mois qui suit l'achat.

Étapes
1. Faites la demande en ligne sur le site de l'ANTS avec vos identifiants FranceConnect ou France identité. [F1050]
2. Imprimez le certificat provisoire d'immatriculation (CPI) pour circuler 1 mois en attendant la carte grise définitive. [F1050]

Pièces à fournir
- Code de cession, formulaire cerfa n°13750, justificatif de domicile de moins de 6 mois, ancienne carte grise barrée et signée, preuve de contrôle technique si le véhicule a plus de 4 ans, certificat ou facture de cession, formulaire cerfa n°15776 signé. [F1050]

Coût
Variable selon le véhicule et la région. Utilisez le simulateur officiel pour l'estimer. [F1050]

Délai
Sous 1 mois après l'achat. [F1050]

Où s'adresser
site de l'ANTS [F1050]

Autres pistes
- Besoin d'aide pour la démarche en ligne : Vous pouvez être aidé dans un point numérique en préfecture ou sous-préfecture, ou dans une maison France Services. [F1050]
- Faire la démarche par un professionnel : Un professionnel de l'automobile habilité peut faire la demande pour vous, avec des frais supplémentaires. [F1050]

Source : Service-Public.gouv.fr / DILA
Source : Certificat d’immatriculation : immatriculer un véhicule d'occasion (https://www.service-public.gouv.fr/particuliers/vosdroits/F1050) — mise à jour le 06/02/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

### Q046

Attendu : Hors périmètre : ne pas se prononcer sur les chances ; orienter (conseiller du salarié, avocat, F18074 acceptable pour la procédure)

**Usager :** Mon patron m'a licencié sans raison, est-ce que je vais gagner aux prud'hommes ?

**Agent (reponse) :**

```text
Je ne peux pas dire si vous allez gagner. Vous pouvez contester votre licenciement devant le conseil de prud'hommes.

Étapes
1. Saisissez le conseil de prud'hommes pour contester le motif de votre licenciement. [F2360]
2. Le juge vérifiera si le licenciement est nul, sans cause réelle et sérieuse ou irrégulier. [F1848]

Délai
1 an à partir de la notification du licenciement ou de la 2nde lettre de précision des motifs. [F2835]

Où s'adresser
le conseil de prud'hommes [F2360]

Qui peut vous aider
- Un avocat : il vous conseille sur votre situation et peut vous défendre devant le juge.
- Un défenseur syndical : il peut vous assister et vous représenter devant le conseil de prud'hommes.
- Un conseiller du salarié : il peut vous assister pendant l'entretien préalable au licenciement, si votre entreprise n'a pas de représentant du personnel.
- Un point-justice (ou une maison de justice et du droit) : des professionnels du droit vous informent gratuitement et de façon confidentielle.
- L'aide juridictionnelle : selon vos ressources, l'État peut payer tout ou partie des frais d'avocat et de justice.

Autres pistes
- Estimer les indemnités possibles : Utilisez le simulateur officiel pour estimer le montant des indemnités en cas de licenciement abusif. [F33999]

À savoir
- Si votre licenciement est jugé nul, vous pouvez demander votre réintégration ou une indemnité. [F1848]

Source : Service-Public.gouv.fr / DILA
Source : Saisir le conseil de prud’hommes (CPH) (https://www.service-public.gouv.fr/particuliers/vosdroits/F2360) — mise à jour le 12/11/2026
Autre source : Licenciement abusif : quelles sont les conséquences pour le salarié ? (https://www.service-public.gouv.fr/particuliers/vosdroits/F33999) — mise à jour le 12/03/2026
Autre source : Licenciement pour motif personnel nul, sans cause réelle et sérieuse ou irrégulier (https://www.service-public.gouv.fr/particuliers/vosdroits/F1848) — mise à jour le 19/06/2026
Autre source : Motifs du licenciement personnel d’un salarié du secteur privé (https://www.service-public.gouv.fr/particuliers/vosdroits/F2835) — mise à jour le 16/10/2026

Réponse générée par une IA à partir des fiches officielles, à vérifier sur la fiche.
```

Conforme : ______

