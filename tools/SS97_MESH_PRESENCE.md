# MeshCentral et SS97 · Présence du poste

Pilote désactivé par défaut. Une seule session approuvée à la fois.
La présence de l’agent ne prouve ni le consentement local ni une prise en main.
Le module ne change aucun état de session. Il ne contient aucune commande de contrôle.

## Essai local sans transmission

Sur la machine autorisée à consulter MeshCentral, utiliser MeshCtrl avec le compte
de lecture et la méthode de connexion existante. Ne pas mettre de secret dans la
commande. Exemple Bash dans le dépôt après configuration de MeshCtrl, en adaptant
le chemin. SS97_NODE contient l’identifiant complet _id du poste choisi localement.

    set -o pipefail
    node /chemin/meshctrl.js listdevices --json | python3 tools/ss97_mesh_presence.py --check

Vérifier le format sur la version installée avant publication. Le collecteur accepte
une liste JSON ou un dictionnaire de groupes de listes, éventuellement sous nodes.
Il lit le bit 1 de conn. Les données absentes ou ambiguës restent inconnues.
Documentation https://docs.meshcentral.com/meshctrl/

## Essai sur site isolé

Installer la branche sur un site de recette. Garder les contrôles SS97 existants.
Créer une session par le parcours normal du ticket et attendre l’accord du client.
Configurer uniquement sur ce site la clé ss97_mesh_presence avec les valeurs réelles.

    {"enabled":true,"reporter":"<compte API dédié>","session_id":"<session>",
     "ticket":"<ticket>","customer":"<client>","binding":"<alias aléatoire unique>"}

Le collecteur est un compte dédié sans rôle métier, distinct du technicien et du client.
Vérifier manuellement la correspondance client, ticket et poste avant chaque liaison.
Le site fait confiance au collecteur pour cette correspondance. Ne jamais réutiliser
l’alias pour une autre machine. Conserver SS97_NODE uniquement chez le collecteur.
Fournir au processus local via un gestionnaire de secrets SS97_TOKEN (clé:secret),
SS97_ORIGIN (origine HTTPS exacte du site de recette), SS97_SESSION et SS97_BINDING.
Utiliser Python avec requests. Remplacer --check par --publish sur une collecte
fraîche toutes les 20 secondes. Ne jamais rejouer un fichier enregistré.
Le serveur conserve la mesure en cache pendant 60 secondes. Les horloges doivent
être synchronisées. Aucune adresse IP du poste ni inventaire envoyé dans le rapport.

Depuis la session du technicien affecté, lire avec GET
/api/method/softsystem97.remote.mesh_presence.presence?session_id=<session>
Le champ message.agent_status vaut online, offline ou unknown. Vérifier le refus
pour un autre technicien et après révocation. Arrêter la collecte et confirmer
unknown après 60 secondes. Désactiver enabled et révoquer le jeton à la fin.
Aucun bouton de prise en main ou lancement automatique dans cette étape.

Tests hors ligne depuis la racine du dépôt

    python3 -m unittest tools.test_ss97_mesh_presence

## Fiche locale du pilote Dell

Pour --check dans PowerShell, copier la barre d’adresse de la fiche du poste puis utiliser
`$env:SS97_DEVICE_URL = (Get-Clipboard -Raw).Trim()` dans le terminal du collecteur.
Seule la fiche racine https://ss97.test:8443/ avec gotonode est reconnue.
Le collecteur interprète cette adresse hors ligne et exige le même identifiant complet
dans la sortie MeshCtrl du serveur pilote. Vérifier séparément le serveur et son certificat.
Une URL ne prouve ni l’identité du serveur ni le consentement du client.
La publication exige toujours SS97_NODE validé indépendamment. Retirer ensuite la
variable temporaire avec `Remove-Item Env:SS97_DEVICE_URL`.
