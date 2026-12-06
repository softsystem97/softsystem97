# Outils d’intervention privés dans SS97 Remote Assist

## Parcours

Le technicien habilité ouvre l’assistance depuis une mission en cours. SS97
vérifie l’affectation du ticket pour charger la demande. Le client ouvre
l’assistance depuis ses interventions et saisit le code communiqué par le
technicien. Un Ticket libre doit d’abord être associé à un compte client
vérifié et affecté au technicien.

Le catalogue des outils restera fermé jusqu’à la confirmation par MeshCentral
d’un consentement local et d’une connexion à l’appareil prévu. La fin de
session, le retrait de l’affectation ou la perte de liaison doivent retirer
l’accès aux outils côté serveur et interrompre les demandes en attente.

## Dépôt et exécution

- Dans Drive, réserver les installateurs et leurs éventuelles licences aux
  personnes chargées du déploiement. Aucun partage public, lien Drive,
  serveur de téléchargement ou droit sur le dépôt pour le compte technicien.
- Pour le premier essai, utiliser un outil intégré à Windows sur le poste de
  test. Pour ajouter CCleaner, valider la licence applicable aux prestations
  client, récupérer l’édition autorisée auprès de l’éditeur et vérifier sa
  signature. Le dossier portable existant ne vaut pas validation.
- L’administrateur du poste client installe l’outil autorisé. Le technicien
  intervient dans la session supervisée. Une demande de nettoyage doit
  afficher le périmètre et laisser le client confirmer les suppressions.
- Pour les outils qui doivent rester sous contrôle de SS97, publier l’interface
  d’un outil sur un environnement Windows géré, sans accès au bureau
  d’administration. L’opération qui doit agir sur le poste client exige un
  composant local approuvé pour ce poste. Ouvrir un utilitaire sur un serveur
  d’applications ne lui donne pas accès aux fichiers du client.
- Pour un usage sans téléchargement, bloquer les canaux de transfert de
  fichiers du service distant et les redirections de presse-papiers, de
  lecteurs et d’impression de l’hôte géré. Restreindre l’accès aux dossiers et
  les sorties réseau au niveau de l’environnement d’exécution. Un bureau
  Windows complet avec accès à un navigateur et aux fichiers ne permet pas
  de garantir l’impossibilité de récupérer un fichier.

## Recette

1. Sur deux réseaux distincts, vérifier le ticket, l’identité du client,
   l’accord local et l’appareil contrôlé.
2. Vérifier depuis un compte technicien que le dépôt Drive et les fichiers
   de l’outil sont inaccessibles. Vérifier les restrictions de transfert avec
   un fichier de test sans données client.
3. Vérifier qu’une intervention peut utiliser l’outil autorisé sur le bon
   poste et seulement durant la session. Vérifier cessation d’accès, refus
   et expiration, puis le compte rendu du ticket.

La branche de production dispose du parcours de préparation. La liaison avec
le moteur MeshCentral et la publication d’un outil Windows nécessitent une
recette sur l’instance réellement accessible.
