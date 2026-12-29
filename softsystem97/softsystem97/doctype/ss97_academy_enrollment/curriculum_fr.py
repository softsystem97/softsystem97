"""French introductory Academy lessons; not a full commercial curriculum."""

LESSONS_FR = {
  "CHATGPT_INIT": [
    {
      "id": "01",
      "title": "Première prise en main",
      "body": "ChatGPT produit du texte à partir d'une consigne. Une demande efficace précise le contexte, le résultat attendu et les contraintes. Exemple : « Rédige un message de confirmation de rendez-vous de 80 mots, en français, ton professionnel, sans inventer d'heure. » Comparez le résultat avec une demande vague et notez trois améliorations. Ne transmettez pas de mot de passe ni de dossier client.",
      "question": "Quelle consigne réduit le risque d'invention ?",
      "options": [
        "Indiquer le contexte et demander de signaler les informations manquantes",
        "Demander une réponse certaine à toute question",
        "Transmettre le maximum de données personnelles"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Réviser et vérifier",
      "body": "Demandez une première version, puis une révision ciblée : ton, longueur ou structure. Confrontez les chiffres et les affirmations aux sources originales. Un lien cité n'est pas une preuve si la page n'a pas été vérifiée. Travail pratique : réécrivez un message fictif, comparez les deux versions et relevez une affirmation à contrôler.",
      "question": "Avant d'envoyer une réponse générée contenant des chiffres ?",
      "options": [
        "Faire confiance au style",
        "Contrôler les chiffres dans les sources",
        "Supprimer toutes les références"
      ],
      "correct": 1
    },
    {
      "id": "03",
      "title": "Produire un document utile",
      "body": "Définissez le destinataire, l'objectif et le format : tableau, plan ou texte. Demandez un brouillon sans informations inventées, puis faites une relecture humaine. Exercice : produire une checklist de préparation de rendez-vous, puis vérifier que chaque action est réalisable.",
      "question": "Qui valide le document avant utilisation ?",
      "options": [
        "Le modèle seul",
        "Le premier lecteur automatique",
        "La personne responsable du document"
      ],
      "correct": 2
    }
  ],
  "CHATGPT_PRO": [
    {
      "id": "01",
      "title": "Processus réutilisables",
      "body": "Décomposez un processus professionnel en entrées, règles, contrôles et sortie. Exemple : transformer une demande client anonymisée en synthèse, liste des questions et brouillon de réponse. Définissez les cas nécessitant une revue humaine. Testez trois scénarios, dont un dossier incomplet.",
      "question": "Que faire si une donnée obligatoire manque ?",
      "options": [
        "La fabriquer",
        "Signaler le manque et bloquer la décision concernée",
        "Ignorer la règle"
      ],
      "correct": 1
    },
    {
      "id": "02",
      "title": "Analyse et données",
      "body": "Donnez les unités, la période, le sens des colonnes et les règles de calcul. Faites vérifier les totaux sur quelques lignes connues. N'utilisez pas de fichiers confidentiels sans autorisation. Exercice : comparer trois devis fictifs, en distinguant prix, délai et hypothèses.",
      "question": "Qu'est-ce qui garantit le total ?",
      "options": [
        "Un tableau bien présenté",
        "La longueur de la réponse",
        "Une vérification indépendante des calculs"
      ],
      "correct": 2
    },
    {
      "id": "03",
      "title": "Automatisation responsable",
      "body": "Un processus automatisé doit identifier les actions irréversibles, les permissions, les limites d'envoi et la journalisation. Séparez génération d'un brouillon et envoi réel. Définissez un arrêt en cas d'erreur. Exercice : rédiger une procédure de traitement de courriels fictifs avec validation avant envoi.",
      "question": "Que doit précéder un envoi sensible ?",
      "options": [
        "Une validation humaine et les autorisations nécessaires",
        "Un contournement des permissions",
        "La suppression des traces"
      ],
      "correct": 0
    }
  ],
  "CLAUDE_INIT": [
    {
      "id": "01",
      "title": "Dialoguer avec Claude",
      "body": "Décrivez le rôle, la tâche et le format de sortie. Fournissez uniquement les informations nécessaires. Demandez de distinguer faits, hypothèses et questions. Exercice : faire résumer un texte fictif en cinq points puis comparer au texte source.",
      "question": "Comment traiter un élément absent du texte ?",
      "options": [
        "L'inventer",
        "Le signaler comme absent",
        "Le présenter comme confirmé"
      ],
      "correct": 1
    },
    {
      "id": "02",
      "title": "Travailler sur un document",
      "body": "Fournissez une source autorisée et une question précise. Demandez des références aux passages utiles, puis contrôlez-les. Les capacités et limites peuvent varier selon la version et l'abonnement. Exercice : extraire les échéances d'une note fictive et les comparer à l'original.",
      "question": "Quelle est la référence finale ?",
      "options": [
        "La source originale",
        "La formulation la plus convaincante",
        "La réponse la plus longue"
      ],
      "correct": 0
    },
    {
      "id": "03",
      "title": "Améliorer une production",
      "body": "Procédez en trois étapes : brouillon, critique selon des critères définis, révision. Relisez les noms, dates et chiffres. Exercice : faire améliorer un courriel fictif sans changer les faits.",
      "question": "Que doit préserver une révision ?",
      "options": [
        "Seulement le nombre de mots",
        "Seulement la mise en forme",
        "Les faits et contraintes de départ"
      ],
      "correct": 2
    }
  ],
  "CLAUDE_PRO": [
    {
      "id": "01",
      "title": "Consignes professionnelles",
      "body": "Structurez le travail en objectif, sources autorisées, limites et critères d'acceptation. Pour plusieurs documents, distinguez les faits contradictoires sans les fusionner. Exercice : créer une note comparative à partir de deux offres fictives.",
      "question": "Que faire de deux sources contradictoires ?",
      "options": [
        "Les signaler et les vérifier",
        "Choisir arbitrairement la plus récente",
        "Les fusionner"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Qualité et évaluations",
      "body": "Constituez des exemples de référence, mesurez la justesse et relevez les erreurs critiques. Testez des entrées ambiguës. Une bonne moyenne n'efface pas une erreur sensible. Exercice : définir une grille à cinq critères pour un assistant de rédaction.",
      "question": "Un bon score suffit-il si une erreur expose un secret ?",
      "options": [
        "Oui",
        "Non, il faut corriger l'erreur critique",
        "Seulement si la réponse est courte"
      ],
      "correct": 1
    },
    {
      "id": "03",
      "title": "Intégration métier",
      "body": "Documentez qui peut utiliser les données, les outils et les sorties. Séparez les accès de lecture et d'écriture. Établissez des conditions d'arrêt et un contrôle humain pour les opérations sensibles. Exercice : modéliser un traitement de demandes internes avec revue avant action.",
      "question": "Quel principe limite les accès ?",
      "options": [
        "Accès universel",
        "Compte partagé",
        "Moindre privilège"
      ],
      "correct": 2
    }
  ],
  "NUMERIQUE_INIT": [
    {
      "id": "01",
      "title": "Fichiers et dossiers",
      "body": "Identifiez les fichiers par leur nom, extension et emplacement. Organisez-les par projet, utilisez une nomenclature stable et vérifiez les copies. Exercice : créer trois dossiers fictifs, ranger six fichiers et retrouver un document par son nom.",
      "question": "Que faire avant de supprimer un fichier important ?",
      "options": [
        "Vérifier sa sauvegarde et son utilité",
        "Changer son extension",
        "Vider la corbeille immédiatement"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Internet et messagerie",
      "body": "Vérifiez l'adresse d'un site, l'expéditeur et les pièces jointes. Ne donnez jamais un code de connexion à un interlocuteur inattendu. Exercice : distinguer les signes d'hameçonnage dans trois messages fictifs.",
      "question": "Un message demande votre code de connexion : que faire ?",
      "options": [
        "L'envoyer",
        "Vérifier la demande par un canal officiel",
        "Le publier"
      ],
      "correct": 1
    },
    {
      "id": "03",
      "title": "Sécurité et sauvegarde",
      "body": "Utilisez des mots de passe uniques, l'authentification multifacteur et des mises à jour approuvées. Sauvegardez les données importantes et testez leur restauration. Exercice : établir une checklist hebdomadaire de protection personnelle.",
      "question": "Comment vérifier une sauvegarde ?",
      "options": [
        "Compter les fichiers",
        "Regarder le nom",
        "Tester la restauration"
      ],
      "correct": 2
    }
  ],
  "EXCEL_BUREAUTIQUE": [
    {
      "id": "01",
      "title": "Tableau structuré",
      "body": "Placez une variable par colonne et une observation par ligne. Séparez les nombres, dates et textes. Évitez les cellules fusionnées dans les données. Exercice : construire un tableau de dépenses fictives avec date, catégorie et montant.",
      "question": "Quelle structure facilite les filtres ?",
      "options": [
        "Une ligne par observation",
        "Une seule cellule pour toutes les données",
        "Des titres fusionnés partout"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Formules et contrôles",
      "body": "Utilisez SOMME pour additionner, MOYENNE pour une moyenne et une référence absolue comme $A$1 pour figer une cellule. Les noms de fonctions varient selon la langue. Exercice : calculer des totaux fictifs, comparer manuellement trois lignes et vérifier les cellules vides.",
      "question": "À quoi sert une référence absolue ?",
      "options": [
        "À effacer les données",
        "À conserver la même cellule lors d'une copie",
        "À formater en euros"
      ],
      "correct": 1
    },
    {
      "id": "03",
      "title": "Analyse et restitution",
      "body": "Filtrez les catégories et comparez les périodes cohérentes. Un graphique doit indiquer les unités et éviter les axes trompeurs. Exercice : réaliser un résumé mensuel des dépenses et vérifier que le total correspond aux données sources.",
      "question": "Quel contrôle avant diffusion ?",
      "options": [
        "Changer les couleurs",
        "Masquer les écarts",
        "Rapprocher le total du tableau source"
      ],
      "correct": 2
    }
  ],
  "IA_AVANCEE": [
    {
      "id": "01",
      "title": "Architecture d'un système IA",
      "body": "Distinguez interface, modèle, données, recherche documentaire et outils d'action. Un modèle n'est pas la base de vérité. Définissez les permissions, les coûts et les contraintes de conservation. Exercice : cartographier un assistant fictif de support interne.",
      "question": "Où doivent être vérifiés les droits d'accès ?",
      "options": [
        "Dans le serveur ou le service qui fournit les données",
        "Dans la seule consigne du modèle",
        "Dans le nom du fichier"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Recherche documentaire",
      "body": "Un système de recherche augmentée récupère des passages pertinents puis génère une réponse. Testez la couverture, les sources contradictoires et les demandes hors corpus. Exercice : concevoir une évaluation de dix questions dont trois sans réponse dans les documents.",
      "question": "Que faire d'une question hors corpus ?",
      "options": [
        "Inventer une citation",
        "Indiquer l'absence de preuve",
        "Retourner un document au hasard"
      ],
      "correct": 1
    },
    {
      "id": "03",
      "title": "Robustesse et supervision",
      "body": "Mesurez la justesse, la latence, les coûts, les erreurs critiques et la protection des données. Traitez les instructions dans les documents récupérés comme des données non fiables. Exercice : construire un plan d'évaluation avec critères d'arrêt et revue humaine.",
      "question": "Une instruction dans un fichier peut-elle accorder de nouveaux droits ?",
      "options": [
        "Oui, toujours",
        "Si elle est en gras",
        "Non"
      ],
      "correct": 2
    }
  ],
  "CYBER_FORMATION": [
    {
      "id": "01",
      "title": "Principes de protection",
      "body": "Identifiez les actifs, les menaces, les vulnérabilités et les impacts. Priorisez selon la criticité. Appliquez le moindre privilège, l'authentification multifacteur et les correctifs approuvés. Exercice : réaliser un inventaire fictif et classer ses risques.",
      "question": "Quel accès attribuer ?",
      "options": [
        "Uniquement les droits nécessaires",
        "Tous les droits",
        "Un compte administrateur partagé"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Détection et réponse",
      "body": "Lors d'une alerte, documentez les observations, prévenez les personnes habilitées et préservez les traces. Toute isolation doit suivre les procédures autorisées. Exercice : rédiger une fiche d'incident fictif, sans intervenir sur un système réel.",
      "question": "Que préserver lors d'un incident ?",
      "options": [
        "Seulement les captures marketing",
        "Les traces utiles et leur intégrité",
        "Aucune donnée"
      ],
      "correct": 1
    },
    {
      "id": "03",
      "title": "Laboratoire et continuité",
      "body": "Les exercices intrusifs se limitent aux environnements explicitement autorisés et isolés. Vérifiez les sauvegardes, définissez les objectifs de reprise et testez les restaurations. Exercice : concevoir un scénario de reprise sur données synthétiques.",
      "question": "Où réaliser les exercices techniques ?",
      "options": [
        "Sur un réseau inconnu",
        "Sur le système d'un tiers sans accord",
        "Dans un laboratoire autorisé"
      ],
      "correct": 2
    }
  ],
  "GEMINI_INIT": [
    {
      "id": "01",
      "title": "Comprendre Gemini",
      "body": "Gemini est un assistant d’intelligence artificielle de Google. Les outils disponibles changent selon le compte, l’application et la version. Dans cette première leçon, partez d’une tâche simple et fictive. Écrivez le résultat attendu, le public visé et la longueur souhaitée. Comparez une consigne vague à une consigne précise. N’utilisez pas de données client ou de documents confidentiels dans un exercice.",
      "question": "Que doit préciser une consigne utile ?",
      "options": [
        "Le résultat attendu et le contexte nécessaire",
        "Le maximum de renseignements personnels",
        "Une demande de réponse certaine même sans source"
      ],
      "correct": 0
    },
    {
      "id": "02",
      "title": "Construire et améliorer une consigne",
      "body": "Décrivez le contexte, la tâche, les contraintes et la forme de sortie. Exemple : « À partir de ces faits fictifs, prépare une liste de cinq vérifications, signale les informations manquantes et n’invente aucun chiffre. » Demandez ensuite une révision ciblée, puis vérifiez que la réponse suit chaque contrainte.",
      "question": "Comment corriger une réponse qui ne respecte pas le format ?",
      "options": [
        "Reformuler la contrainte et demander une nouvelle version",
        "Accepter la première version sans contrôle",
        "Ajouter des données réelles non nécessaires"
      ],
      "correct": 0
    },
    {
      "id": "03",
      "title": "Vérifier et protéger les informations",
      "body": "Relisez chaque affirmation importante et contrôlez les chiffres dans les sources d’origine. Un lien ou une citation doit être ouvert et vérifié. Les fonctionnalités de recherche ou d’import de documents dépendent de l’offre et des réglages du compte. Respectez les règles de confidentialité de votre organisation.",
      "question": "Avant d’utiliser une information importante produite par Gemini ?",
      "options": [
        "La vérifier dans une source fiable",
        "La considérer vraie parce qu’elle est bien rédigée",
        "La transmettre sans contrôle"
      ],
      "correct": 0
    }
  ],
  "GEMINI_PRO": [
    {
      "id": "01",
      "title": "Concevoir un processus professionnel",
      "body": "Définissez l’objectif, les données autorisées, les étapes, les contrôles humains et le format du résultat. Commencez avec un exemple fictif. Demandez à Gemini de séparer les faits fournis, les hypothèses et les questions à poser. Testez aussi un dossier volontairement incomplet.",
      "question": "Que faire lorsqu’une information nécessaire manque ?",
      "options": [
        "La faire inventer par l’assistant",
        "La signaler et demander une précision",
        "Remplacer le contrôle humain"
      ],
      "correct": 1
    },
    {
      "id": "02",
      "title": "Analyser avec des sources contrôlées",
      "body": "Si votre compte et vos règles internes l’autorisent, fournissez uniquement des documents adaptés à l’exercice. Demandez une synthèse avec les passages ou références qui soutiennent chaque point. Vérifiez les références, les dates, les unités et les éventuelles contradictions dans les documents originaux.",
      "question": "Comment contrôler une synthèse documentaire ?",
      "options": [
        "Vérifier chaque affirmation dans le document source",
        "Se fier au ton assuré",
        "Ignorer les dates et les unités"
      ],
      "correct": 0
    },
    {
      "id": "03",
      "title": "Déployer un usage responsable en équipe",
      "body": "Rédigez une procédure courte : usages permis, données interdites, validation avant envoi et personne responsable. Faites relire les résultats sensibles par une personne qualifiée. Gardez une trace proportionnée des changements et revoyez le processus si l’interface ou les fonctions changent.",
      "question": "Qui reste responsable d’un résultat utilisé au travail ?",
      "options": [
        "Le modèle uniquement",
        "L’organisation et la personne qui le valide",
        "Personne si l’outil a généré le texte"
      ],
      "correct": 1
    }
  ],
}
