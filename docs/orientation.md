# Règle d'orientation (branchée au J15)

Quand l'agent doit orienter l'usager plutôt que répondre à partir d'une fiche, et ce que fait le code.
Code : `src/agent_admin/agent/orientation.py` (liste fixe, messages) et `agent/answer.py` (branchement).

## Quand orienter

- **Aucune fiche pertinente** : `aucune_pertinente` vrai (reclassement), aucune fiche trouvée, ou le modèle
  renvoie `"type": "orientation"`, ou plus rien n'est vérifié après le contrôle des citations.
- **Hors périmètre** : litige personnel, question juridique pointue, urgence, demande de faire la démarche à la
  place de l'usager. La réponse peut rester informative (la démarche, avec sa fiche) ; le code ajoute alors les
  interlocuteurs humains.

## Ordre de la réponse

1. **Urgence** : numéros d'urgence d'abord, avant toute autre information. Depuis le J15, le bandeau ne
   donne que les numéros utiles au cas repéré (`URGENCE_CAS` dans `agent/answer.py`) :
   - urgence médicale (J23) : « Urgence médicale : appelez le 15 (Samu) ou le 112. » (numéros vérifiés dans F33954 :
     « Urgence médicale : le 15 (Samu) », « le 112 Europe »). Seulement une **situation en cours** : ne respire
     plus / pas, n'arrive plus à respirer, est inconscient(e), perd / vient de perdre connaissance, ne réagit plus,
     il / elle s'est effondré(e), s'étouffe, en arrêt cardiaque, malaise grave, « fait / vient de faire / est en
     train de faire » un malaise, un AVC, une crise cardiaque (Q066). **Pas de bandeau** pour un événement passé
     raconté pour une démarche (« a fait un AVC », « aide après un AVC », « décédé d'un arrêt cardiaque »), pour
     « arrêt maladie », « malaise vagal » ou un objet qui s'effondre (« le plafond s'est effondré ») : décision du
     J23, testée dans les deux sens (`tests/agent/test_orientation.py`). Non reconnus pour l'instant (candidates
     J23, à décider) : « a avalé » un produit, « ne répond plus », « se jeter par la fenêtre », enfance en danger (119) ;
   - violences : 17 ou 112, SMS au 114 si on ne peut pas parler, puis 3919 (écoute gratuite et anonyme) ;
   - sans-abri : 115, puis 17 ou 112 en cas de danger ;
   - suicide : 3114, puis 112 en cas de danger immédiat ;
   - plusieurs cas dans la question : les bandeaux bout à bout.
   - Déclenché par des expressions, pas par un mot isolé ; J15 : « nulle part où dormir », « où dormir ce
     soir » (Q048).
   - Avertissements fixes juste après (`notices_for`) : « Je ne peux pas faire la démarche à votre place… »
     si l'usager le demande ; « Ne communiquez pas vos numéros personnels ici… » s'il propose de donner son
     numéro de sécurité sociale, son IBAN ou un mot de passe (Q050).
2. **Aucune fiche** : message fixe « Je n'ai pas trouvé de fiche officielle qui répond à votre question. » puis
   France Services (`ORIENTATION_TEXT`). Le texte d'orientation du modèle, s'il y en a un, suit ce message.
3. **Service compétent (Annuaire)** :
   - réponse avec fiche : bloc « Où aller » du J14 (code pivot de la fiche, guichet de la commune) ;
   - orientation : **France Services** de la commune ;
   - commune connue par l'option `--commune`, par la question, ou par un tour précédent de la conversation ;
   - commune inconnue : simple proposition « Indiquez votre commune pour avoir l'adresse d'un France Services
     près de chez vous. » ; ce n'est **pas** une question de clarification (aucun tour bloqué).
4. **Interlocuteurs humains** (section « Qui peut vous aider ») : liste fixe validée dans le code, jamais
   rédigée ni choisie par le modèle, ajoutée après la réponse.

## Liste fixe des interlocuteurs

| Situation (repérée dans la question) | Interlocuteurs, dans l'ordre |
|---|---|
| Licenciement contesté, prud'hommes | avocat, défenseur syndical, conseiller du salarié, point-justice, aide juridictionnelle |
| Succession, testament, héritage, donation | notaire, point-justice |
| Procès, tribunal, litige, « vais-je gagner » | avocat, point-justice, aide juridictionnelle |
| « Faites-le à ma place » | France Services (aide, mais ne fait pas sans l'usager) |

Les descriptions ne contiennent ni montant, ni délai, ni adresse, ni lien : les adresses viennent de l'Annuaire.
Une question ordinaire (« Quelles indemnités de licenciement ? ») ne déclenche aucun interlocuteur.

## Ce que l'agent ne fait pas

- Pas d'avis sur les chances d'un litige (« Je ne peux pas dire si vous allez gagner. »).
- Pas de conseil juridique personnalisé.
- Pas de démarche effectuée à la place de l'usager ; aucune donnée personnelle demandée ni conservée.
