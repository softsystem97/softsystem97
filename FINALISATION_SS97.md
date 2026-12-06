# Finalisation SOFT SYSTEM 97

Rapport local du 6 décembre 2026. Branche `fix/ss97-final-20261206-120243-3611`, base `27d3395` de la release N4. Cible prévue après validation humaine : Frappe Cloud, bench `bench-44150`, portail `app.softsystem97.com`. Le code est livré dans le worktree dédié. Les tests utilisent une base vierge et des données synthétiques.

## Code et chantiers

| Chantier | Résultat local |
| --- | --- |
| 1 — Reprise | La base de release contient l’app Frappe, les hooks, DocTypes, migrations et portails. TECH OS orchestre les profils, évaluations, preuves, notifications et missions. Ticket Bridge encapsule les droits sur Issue, Remote Assist gère les invitations et les événements, Stripe dispose de son propre registre et du rapprochement ERPNext. Les PR [76](https://github.com/softsystem97/softsystem97/pull/76) et [77](https://github.com/softsystem97/softsystem97/pull/77) sont ouvertes et ciblent cette release. Diffs appliqués depuis `b3f1867`, `7801b23` et `38416e0`. La branche dédiée conserve l’historique de la release. |
| 2 — Inscriptions | Reproduction locale de deux blocages : liste historique sans N2 et refus 403 sur la création de File par le Web Form public. La migration conserve les anciennes valeurs et ajoute les filières courantes. Le stockage privé est fixé avant écriture. L’enregistrement de chaque pièce est limité au contenu validé et au dossier de la soumission courante. Une candidature ERPNext peut être rattachée de façon idempotente par un responsable à un compte candidat actif et distinct. Le choix indépendant ou salarié reste accessible dans TECH OS. |
| 3 — Fondateur | Demande administrative préparée ci-dessous. L’existence du compte cible, la maîtrise de la boîte et l’identité du titulaire restent à vérifier dans le circuit autorisé. |
| 4 — N2 | Filière `L2`. Inscription et rattachement, connexion et retour du profil dans le workspace vérifiés. Évaluation généraliste et seuil testés hors ligne. Les tests couvrent permissions sur tickets, missions, notifications et éligibilité à la rémunération. |
| 5 — N3 | Filière `BANK`. Inscription et workspace vérifiés séparément. Évaluation dédiée et seuil testés hors ligne. Les tests de politique couvrent le cloisonnement des spécialités, l’affectation aux tickets et l’autorisation requise. |
| 6 — N4 | Filière `CYBER`. Inscription et workspace vérifiés séparément. Évaluation dédiée, contrôle du profil actif, privilèges et approbation indépendante des missions sensibles couverts par les suites locales. La banque d’examen privée et les missions du site cible restent à recetter. |
| 7 — Assistance distante | Depuis les espaces de mission, accès au parcours Remote Assist lié au ticket. Code à usage unique, accord explicite, affichage de l’expiration, fin de l’invitation, révocation après perte d’affectation ou clôture, et journal d’événements vérifiés dans la suite locale. Le parcours V1 prépare l’intervention. La connexion et l’arrêt effectifs du bureau restent à vérifier sur l’instance MeshCentral autorisée. [Documentation](docs/ss97-assistance-outils-prives.md) |
| 8 — Entreprise | Sirene confirme l’activité, la forme juridique, les identifiants et l’adresse d’établissement. Les valeurs sont réservées au dossier de revue juridique. L’attestation RNE primaire reste à obtenir. [Brouillons et intégration](docs/ss97-textes-juridiques.md) |
| 9 — Paiements | Vérification locale des signatures, rejeux, conditions facture-règlement, allocations et écritures de simulation. Le rapprochement des factures et règlements LIVE du site cible reste à effectuer en lecture seule. La configuration et les clés LIVE n’ont subi aucune modification. |
| 10 — Validation | Frappe 16.60.2, ERPNext 16.60.0, site jetable, migration locale exécutée. Voir la recette, les limites et le retour arrière ci-dessous. |

## Dossier fondateur à traiter en administration

1. Rechercher la boîte fournie dans `User`, le dossier de recrutement et les profils TECH OS. Vérifier le lien entre le compte, l’adresse confirmée par le parcours Frappe et les justificatifs d’identité du titulaire. En cas de doublon ou de compte déjà doté de rôles client ou internes, conserver les données existantes et résoudre la correspondance avec le responsable de l’accès avant tout rattachement.
2. Préparer l’examen de la filière choisie, un entretien et la revue des pièces dans l’espace privé. En cas de diplôme perdu, rechercher un duplicata ou une attestation de réussite auprès de l’organisme émetteur. Pour démontrer une compétence, recueillir une attestation employeur vérifiable, une certification valide ou une évaluation pratique documentée. Qualifier chaque preuve d’après sa nature réelle et consigner le contrôle de l’émetteur.
3. Faire valider le dossier et la compétence par un responsable distinct. Le rattachement ouvre un dossier au statut `APPLIED`. Pour un salarié, le contrat et l’habilitation suivent le circuit RH. Pour un indépendant, vérifier les pièces, l’examen et le contrat dans le circuit existant avant l’activation et l’attribution des droits. Conserver la décision et sa traçabilité dans ERPNext. Le compte fondateur n’a reçu aucune activation.

## Validation et limites

- **Hors ligne** — `python -m unittest discover -s tools` recense 367 cas, 364 réussis et 3 ignorés. Les suites JavaScript Node et la vérification de syntaxe des scripts passent. La compilation Python, le détecteur de secrets Stripe suivis et `git diff --check` passent.
- **HTTP local, N2, N3 et N4 séparément** — dépôt du dossier par un invité, stockage privé du PDF, téléchargement invité refusé, absence d’une copie publique, création native du compte, refus du mauvais mot de passe, authentification valide, rattachement répété, profil de la bonne filière et refus de l’API administrateur. Le banc de test a fourni un DocType Job Applicant synthétique car ERPNext seul ne l’expose pas. L’étape de définition de mot de passe a utilisé un mot de passe généré pour chaque compte de test, SMTP étant neutralisé.
- **Intégration native V16** — 121 tests réussis, notamment stockage réellement privé, permissions, notifications, révocation d’invitations et écritures comptables. Les tests Stripe ont utilisé des événements signés avec une clé fictive et des factures de simulation. Une première exécution a été bloquée sur trois tests du fait que les requêtes HTTP et les threads rechargeaient la configuration du site sans le marqueur TEST. La relance réussie a enregistré ce marqueur uniquement sur le site jetable.
- **Migration locale** — synchronisation des DocTypes et exécution des patches sur une installation V16 jetable. Le patch de recrutement a également été exécuté avec un champ Select historique et un Web Form synthétique. Le champ `job_applicant` du profil et les pièces natives ont été exercés par la recette HTTP.
- **À recetter sur l’environnement autorisé** — formulaire et enregistrements historiques du site cible, rôle par défaut des nouveaux comptes et réception de courriel, identité du fondateur, filières complètes avec banques réelles et missions affectées, notification SMTP de bout en bout, arrêt de MeshCentral, attestation RNE et revue juridique. Les trois parcours navigateur dépendant d’un serveur dédié ne font pas partie des cas réussis hors ligne.
- **Stripe LIVE en lecture seule** — rapprocher par référence les factures ERPNext, Payment Entry et règlements Stripe existants. Vérifier dans Stripe Workbench les livraisons historiques, la signature active côté serveur, les doublons, les erreurs, le montant, la devise et le lettrage. Aucun envoi de webhook vers la production ni création de paiement réel pendant cette recette.

## Sauvegarde et retour arrière

1. Sur autorisation de mise en production, relever la révision effectivement déployée et la version des apps. Générer dans Frappe Cloud une sauvegarde de la base et des fichiers publics et privés. Conserver les paramètres et secrets dans leur stockage autorisé. Vérifier l’horodatage, la complétude et la restauration sur un site isolé.
2. Rejouer la migration sur une copie de préproduction. Exporter un bilan agrégé des candidatures historiques par filière et par état, puis rapprocher les rattachements existants en lecture seule. Vérifier séparément la cohérence de `File.is_private`, de l’URL, de l’emplacement réel du blob et des permissions sur les anciens justificatifs. Si une ancienne pièce est servie publiquement, traiter son exposition par le circuit d’incident et une remédiation ciblée qui préserve la pièce et le dossier.
3. Vérifier les migrations et formulaires existants, les notifications, les refus d’accès et le rapprochement des paiements simulés avant tout changement du site public. Conserver les réglages de paiement, les secrets et les contrôles d’accès en place. Faire valider les tests et la version de déploiement.
4. Si anomalie après mise en service, suspendre uniquement le parcours nouvellement introduit concerné et revenir à la dernière révision validée, en conservant les écritures. En cas d’incompatibilité de schéma, valider une restauration sur clone et préparer la réconciliation des nouveaux tickets, dossiers, règlements et événements Stripe depuis la sauvegarde avant toute restauration de production. Vérifier les droits, la file de notifications et le rapprochement comptable après retour arrière.

## Phase finale de livraison locale

| Périmètre | État après reprise |
| --- | --- |
| Correctifs | Intégration de la candidature ERPNext, enregistrement privé des pièces et compatibilité des filières historiques. Rattachement administratif, invitation d’assistance liée au ticket et état expiré. Textes juridiques internes enrichis avec l’adresse professionnelle diffusée par Sirene. |
| Tests locaux ajoutés | Les trois tests natifs historiquement ignorés passent sur le site jetable : refus d’une écriture GET, invitée ou avec compte désactivé, acceptation d’un POST authentifié admissible, persistance du commentaire natif et refus pour un utilisateur extérieur. Les 485 réussites précédentes ont été conservées. |
| Navigateur | 13 scénarios Chromium Ticket Bridge réussis avec HTTP intercepté. Sur le site local de recette N2 existant, connexion effective, accès et refus, rapport technique, approbation administrative et clôture en base réussis. Ce test a utilisé des comptes fictifs, un paiement de simulation et l’envoi de courriels neutralisé. |
| Fondateur | **Activation non effectuée.** Le certificat SSH existant pour le bench a expiré le 26 novembre 2026. Aucune session administrateur utilisable n’a été établie sur le site cible. L’adresse de compte, son statut, les rôles, le rattachement et la connexion restent à vérifier dans ERPNext. |
| N2 généraliste | Recette navigateur locale complète du cockpit commercial, avec clôture confirmée et zéro affectation ouverte résiduelle. L’inscription et le profil TECH OS avaient été validés localement. Recette authentifiée de production à faire. |
| N3 bancaire | Candidature, authentification et rattachement HTTP synthétiques réussis à la phase précédente. Évaluation et règles de séparation couvertes hors ligne. Cycle authentifié de missions sur serveur, courrier et rémunération réelle restent à vérifier. |
| N4 cybersécurité | Candidature, authentification et rattachement HTTP synthétiques réussis à la phase précédente. Contrôles de profil et de double approbation couverts localement. Banque privée, cycle de mission sur serveur et rémunération réelle restent à vérifier. |
| MeshCentral | La route publique Remote Assist répond. Consentement, invitation, expiration et révocation du parcours préparatoire vérifiés localement. L’instance MeshCentral et la paire de machines autorisées n’ont pas été confirmées. Le partage d’écran, la prise en main et l’arrêt effectif restent à recetter. |
| Stripe | Vérification externe reportée à la demande du responsable. Les résultats des simulations locales sont conservés. Configuration LIVE préservée. |
| Frappe Cloud | Contrôles serveur anonymes du 6 décembre : accueil, connexion, candidature, TECH OS et Remote Assist répondent HTTP 200 sur le domaine public. Le site Frappe Cloud répond HTTP 308. L’API d’identité refuse l’invité avec HTTP 403. Ces réponses attestent l’accessibilité des routes et le refus invité. Version, révision réellement déployée et sauvegardes côté fournisseur restent à confirmer via un accès autorisé. |
| Notifications | Les preuves de file et d’isolation des destinataires sont locales. SMTP, livraison de liens réels et état SMS du site cible restent à vérifier. |
| Avertissements Codex | Les deux libellés demandés n’apparaissent ni dans le rapport de départ ni dans les éléments de session disponibles. Leur examen précis reste en attente de leur texte. L’erreur de démarrage Chromium liée au sandbox a été résolue par une exécution autorisée, avec 13 scénarios réussis. |

### Validation administrative du fondateur

- Dans une session ERPNext autorisée, rapprocher une seule fiche User de la boîte demandée, vérifier le statut et les rôles effectifs, puis rechercher le Job Applicant et le SS97 Technician Profile correspondants. Faire confirmer le contrôle de la boîte via la procédure native du compte. Examiner les affectations et les autorisations de la spécialité cible avant toute activation.
- Consigner les pièces dans le dossier privé. Pour un diplôme perdu, rechercher en priorité un duplicata ou une attestation officielle de l’établissement. Pour prouver une compétence, recueillir une attestation professionnelle vérifiable ou une évaluation pratique réalisée et signée par un évaluateur. Enregistrer nature de la preuve, émetteur, date de vérification, filière, critères vérifiés et décision motivée. Les pièces insuffisantes laissent le dossier en attente.
- Confier la validation à un responsable distinct. Le rattachement doit conserver les données existantes et respecter le circuit salarié ou indépendant. Après validation, vérifier le rôle exact de la seule filière autorisée, le tableau de bord, puis le refus des autres filières. Vérifier la connexion native avec le titulaire, sans partager son mot de passe.

### Sauvegarde et déroulé à approuver

Une sauvegarde complète du site jetable a été produite et ses quatre fichiers ont été contrôlés : base, fichiers publics, fichiers privés et configuration. La sauvegarde du site de production reste à générer ou à confirmer depuis Frappe Cloud. Le dump SQL local historique ne constitue pas un jeu complet de sauvegarde du site cible. [Sauvegardes Frappe Cloud](https://docs.frappe.io/cloud/sites/backups)

1. Renouveler l’accès SSH temporaire du bench ou utiliser le tableau de bord Frappe Cloud. Y relever les apps, leurs versions, la révision de référence, l’existence d’une recette distante et la date du dernier jeu complet. Vérifier aussi la présence du module qui fournit Job Applicant. [Accès SSH Frappe Cloud](https://docs.frappe.io/cloud/benches/ssh)
2. Sur autorisation, générer une sauvegarde complète sur le site cible avant modification des paramètres ou du code. Garder les fichiers et la configuration en stockage privé. Tester la restauration sur une recette isolée, avec messages et paiements LIVE désactivés. Vérifier le nombre de dossiers et les pièces accessibles avant d’engager la migration.
3. Déployer la révision de la branche locale de livraison dans la recette via le flux Frappe Cloud, puis migrer. Confirmer le champ Job Applicant, les anciens choix du Web Form, la confidentialité des fichiers, le rattachement, les missions des trois filières et les refus croisés. Réconcilier la fiche Company et les factures types avec les données officielles. Publier les textes juridiques seulement après validation des mentions restantes.
4. Avant toute intervention de production, présenter la révision, le jeu de sauvegarde vérifié, les résultats de recette et les écarts restants. Appliquer la mise à jour et la migration via Frappe Cloud après accord explicite. Pour un bench administré en SSH, utiliser uniquement les commandes admises par le fournisseur et vérifier le site ciblé avant exécution.

```bash
# Inventaire en lecture seule après renouvellement de l’accès
bench --site erpnext-xyq-hym.v.frappe.cloud list-apps
git -C apps/softsystem97 rev-parse HEAD

# À exécuter seulement après validation du site et de la procédure
bench --site erpnext-xyq-hym.v.frappe.cloud backup --with-files
bench --site erpnext-xyq-hym.v.frappe.cloud migrate

# Restaurer sur un site de recette isolé et déjà préparé
bench --site "$SS97_SITE_RECETTE" restore "$SS97_BACKUP_DB" \
  --with-public-files "$SS97_BACKUP_PUBLIC" \
  --with-private-files "$SS97_BACKUP_PRIVATE"
```

Utiliser le tableau de bord pour la restauration gérée et faire vérifier les paramètres sensibles par l’administrateur. Pour une restauration de production exceptionnelle, réconcilier d’abord les écritures postérieures à la sauvegarde, notamment tickets, dossiers, règlements et événements. [Restauration Frappe Cloud](https://docs.frappe.io/cloud/sites/migrate-an-existing-site) · [Commande Bench Restore](https://docs.frappe.io/framework/user/en/bench/reference/restore)

## Contrôle avant publication GitHub

La branche `release/ss97-final-20261206` est locale. `git ls-remote --heads origin` confirme son absence sur GitHub au contrôle. Le commit de travail `e0a895c` contient des données identifiantes dans deux fichiers de documentation et reste sur sa branche de travail. La branche de livraison reprend les mêmes fichiers applicatifs depuis la base `27d3395` et retire ces données de sa documentation. Les tests applicatifs acquis restent valables.

Le certificat public `ss97-frappe-cloud-corrected-cert.pub`, principal `bench-44150`, a expiré le 26 novembre 2026 à 15 h 46 min 55 s selon l’heure locale de la machine. Son empreinte correspond à `ss97-frappe-cloud-corrected.pub`. Dans le tableau de bord Frappe Cloud, ouvrir **SSH Access** pour la version déployée du bench et générer un certificat avec cette clé publique. Télécharger le certificat, puis utiliser le nom de proxy et le port affichés dans cette même fenêtre. Les commandes suivantes conservent les clés et l’ancien certificat. [Accès SSH Frappe Cloud](https://docs.frappe.io/cloud/benches/ssh)

```bash
read -r -p 'Chemin du certificat public téléchargé : ' SS97_CERT_SOURCE
read -r -p 'Hôte SSH affiché par Frappe Cloud : ' SS97_SSH_HOST
read -r -p 'Port SSH affiché par Frappe Cloud : ' SS97_SSH_PORT
ssh-keygen -L -f "$SS97_CERT_SOURCE"
# Vérifier le principal, la validité et la correspondance avec cette empreinte.
ssh-keygen -lf "$HOME/.ssh/ss97-frappe-cloud-corrected.pub"
SS97_CERT_PATH=$(mktemp "$HOME/.ssh/bench-44150-cert.XXXXXX.pub")
install -m 600 -- "$SS97_CERT_SOURCE" "$SS97_CERT_PATH"
ssh -p "$SS97_SSH_PORT" -o IdentitiesOnly=yes \
  -i "$HOME/.ssh/ss97-frappe-cloud-corrected" \
  -o "CertificateFile=$SS97_CERT_PATH" "bench-44150@$SS97_SSH_HOST"
```

Publier uniquement la branche de livraison après validation de la publication. Le push et la mise à jour Frappe Cloud sont deux opérations distinctes.

```bash
git push -u origin release/ss97-final-20261206:release/ss97-final-20261206
```

La connexion authentifiée au site, le compte fondateur, les dossiers historiques, les validations serveur N2/N3/N4, la sauvegarde et la configuration de déploiement de production restent en attente d’un accès valide. La validation MeshCentral exige aussi une instance et une machine de recette autorisées. Le connecteur Stripe reste suspendu.
