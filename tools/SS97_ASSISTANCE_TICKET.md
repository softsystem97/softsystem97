# Assistance par ticket — pilote local SS97

Le bouton Desk de la fiche Issue ouvre /assistance-ticket?ticket=… pour les rôles N2, N3 et N4. Le client ouvre /assistance-ticket après connexion. Ne jamais placer le code dans une URL.

1. Vérifier les profils actifs et la mission en cours, l’affectation approuvée et le paiement selon les règles existantes. L2 = N2, BANK = N3, CYBER = N4. Pour BANK et CYBER, le mandat indépendant est obligatoire. Le pont doit fonctionner en mode multi_track_enabled avec profils obligatoires.
2. Sur un ticket Open ou Replied, préparer l’invitation, transmettre le code au client du ticket par un canal privé. Le client rejoint puis accepte ou refuse. Vérifier le refus sur un premier essai.
3. Suivre SS97_MESH_PRESENCE.md pour associer la session approuvée à un seul appareil vérifié et au collecteur distinct. Après validation du certificat local, des droits MeshCentral limités à cet appareil et de la demande de consentement local obligatoire, ajouter console_enabled (booléen true) dans ss97_mesh_presence sur le site pilote uniquement.
4. Actualiser Mes interventions puis ouvrir la console depuis le réseau local. Le portail vérifie la présence récente et les droits à chaque clic. Le lien ouvre juste la racine locale, sans authentification automatique. Vérifier le poste avec le client avant toute demande. Tester le refus local puis l’accord et l’arrêt local. Ne jamais ignorer une alerte TLS.
5. Retirer l’accord dans Mes demandes et confirmer le refus d'une nouvelle ouverture via SS97. Retirer console_enabled pour désactiver le raccourci.

Limites : la console indépendante impose ses propres droits. Le portail ne bloque pas un accès direct à MeshCentral et ne termine pas une session de bureau. Un retour d’événements vérifié et une révocation côté moteur restent nécessaires avant une généralisation. Aucun changement de rôle, d’approbation, de configuration ni de session réelle à l’installation.
