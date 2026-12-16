**Français** | [English](../en/JARVIS_Commandes.md)

# Commandes vocales

```text
+----------------------------------------------------------+
          J.A.R.V.I.S - Guide Complet des Commandes
+----------------------------------------------------------+

Les commandes ci-dessous sont écrites en français. JARVIS comprend aussi l'anglais : voir la section « LANGUE » en fin de document
(« passe en anglais » / « switch to English »). Les crochets [ ] désignent une partie variable de la phrase.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  COMMANDES LOCALES & SYSTÈME (Instantané)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Heure & Date ]
  - Quelle heure est-il ? -> Donne l'heure locale actuelle de votre système
  - On est quel jour ? / Quelle date ? / Quel jour sommes-nous ? -> Date complète du jour
  - C'est quel mois ? / Quelle année ? -> Mois ou année en cours
  - J'ai quel âge ? -> Calcule automatiquement votre âge actuel basé sur votre date de naissance (21 mai 1988)

[ Système PC ]
  - État de la batterie / Niveau de charge / Autonomie -> Niveau de charge et si le PC est branché
  - CPU / Charge du processeur / Utilisation RAM / Mémoire vive -> État de santé matériel du PC en temps réel
  - Allumé depuis combien de temps ? / Uptime -> Temps écoulé depuis le dernier démarrage du PC
  - Volume monte / baisse / coupe (Mute) -> Contrôle matériel pas-à-pas du volume Windows
  - Volume à [X]% / Son à [X]% -> Règle précisément le volume Windows au pourcentage demandé
  - Remets le son / Unmute -> Réactive le volume système s'il était coupé
  - Prends un screenshot / Capture d'écran -> Capture l'écran et sauvegarde automatiquement le fichier image sur votre Bureau
  - Éteins le PC / Arrête le PC / Shutdown [dans X secondes/minutes] -> Éteint proprement votre PC (avec option de délai)
  - Redémarre le PC / Reboot [dans X secondes/minutes] -> Redémarre le PC (avec option de délai)
  - Mets le PC en veille / Mode veille / Sleep [dans X secondes/minutes] -> Suspend l'activité du PC (avec option de délai)
  - Verrouille le PC / Verrouille la session / Lock le PC -> Verrouille instantanément la session utilisateur Windows (délai de 5s)
  - Annule l'arrêt / Annule le redémarrage / Annule la veille -> Annule immédiatement une commande de mise hors tension ou veille planifiée
  - Vide la corbeille / Nettoie la corbeille -> Efface définitivement tous les fichiers de la corbeille Windows de façon silencieuse

[ Gestion des Fichiers & Dossiers ]
  - Ouvre mon [Bureau / Documents / Téléchargements / Images / Musique / Vidéos] -> Accès direct aux dossiers système
  - Ouvre le dossier [Nom] / Ouvre le fichier [Nom] -> Recherche et ouverture intelligente d'un répertoire ou d'un document local
  - Range mes dossiers / Mosaïque dossiers -> Organisation spatiale des fenêtres d'explorateur
  - Trie mes fichiers par [Type / Date] -> Classement des fichiers du dossier actif par catégorie ou chronologie
  - Trie complet -> Range tous les fichiers par type puis par date à l'intérieur de chaque répertoire
  - Crée le dossier [Nom] / Renomme [Ancien] en [Nouveau] -> Gestion à chaud de l'arborescence locale
  - Déplace [Fichier] vers [Destination] -> Déplacement physique de fichiers
  - Analyse le fichier [Nom] -> Lecture, extraction et résumé intelligent du contenu textuel par l'IA

[ Applications & Jeux ]
  - Ouvre / Lance [Calculatrice / Notepad / Paint / Chrome / Firefox / Edge / Opera] -> Lancement d'applications courantes
  - Ouvre / Lance [Steam / Origin / EA App / Gestionnaire de tâches] -> Lancement de plateformes de jeux ou d'utilitaires
  - Ferme / Quitte [Nom de l'application] -> Fermeture propre de la fenêtre ciblée par son processus
  - Mode Boulot ! -> Lance votre environnement complet de travail (Claude, Outlook, Chrome, Spotify)
  - Mode Gaming / On joue ! -> Optimise le système et lance la plateforme de jeu préférée
  - On joue à Rocket League -> Lance directement le jeu Rocket League sur votre PC

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  DIVERTISSEMENT, INTERFACES HUD, VUES 3D & AR
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Contrôle de l'Interface Graphique (HUD) ]
  - Ouvre les paramètres / Ferme les paramètres -> Configuration et profilage à chaud de JARVIS
  - Active / Désactive l'accélération graphique / Boost le GPU -> Performance 3D Three.js
  - Active les sous-titres / Désactive le texte -> Bascule l'affichage textuel de la parole sur le HUD
  - Active le clavier / Ferme le clavier -> Module de saisie de commandes écrites
  - Ferme la recette / Masque la recette -> Fermeture des fiches cuisine actives
  - Ferme le panneau température / Masque la température -> Masque le volet des capteurs domotiques
  - Ferme la météo / Masque la météo -> Fermeture du panneau météo latéral
  - Montre / Cache le widget [Calendrier / Météo / Musique] -> Affichage dynamique des modules de bureau
  - Active / Désactive le mode AR -> Hand-tracking webcam et contrôle gestuel à distance sans contact
  - Active / Désactive le miroir AR -> Commutation d'orientation caméra (direct vs miroir) pour le tracking des mains

[ Minuteurs Interactifs (HUD) ]
  - Mets un minuteur de [X] minutes / Lance un timer de [X] minutes -> Démarre un compte à rebours et l'affiche sur le HUD
  - Ajoute [X] minutes au minuteur / Rallonge le timer de [X] minutes -> Augmente dynamiquement la durée du minuteur actif
  - Retire [X] minutes au minuteur / Diminue le timer de [X] minutes -> Réduit la durée du minuteur en cours d'exécution
  - Annule le minuteur / Arrête le minuteur / Stop le chrono -> Arrête immédiatement le compte à rebours et l'efface du HUD
  - Combien de minuteurs actifs ? / Combien de temps reste-t-il ? -> Affiche l'état et le nombre de minuteurs en cours

[ Vues 3D plein écran - Généralités ]
  - Les vues 3D (explorateur, maison, cortex, échecs, radar réseau) s'ouvrent directement à la voix, une seule à la fois
  - Ferme le cortex / Ferme la maison / Ferme l'explorateur spatial / Ferme le radar / Ferme la vue 3D / Retour Jarvis -> Referme la vue 3D ouverte et revient à l'interface JARVIS
  - *Bouton "⌂ RETOUR JARVIS"* -> Même effet, à la souris
  - *Contrôle par les mains (webcam)* -> Pincer (index + pouce) pour attraper ou déplacer, deux mains pincées pour tourner ; un pincement sur un bouton le clique
  - *Geste circulaire de l'index* -> Coupe / réactive le micro de JARVIS

[ Explorateur de Fichiers Spatial 3D ]
  - Explorateur 3D / Explorateur spatial / Affiche l'explorateur spatial / Mode explorer -> Déploie l'explorateur de fichiers spatial 3D (« mes dossiers » / « mes fichiers » ouvrent l'Explorateur Windows)
  - *Clic Gauche / Pincement Main sur un Dossier (Cube)* -> Entre dans le dossier et l'affiche au centre en 3D concentrique
  - *Clic Gauche / Pincement Main sur un Fichier (Sphère)* -> Ouvre le fichier avec son application par défaut sur le PC
  - *Clic Gauche / Pincement Main sur la Pyramide Jaune (Retour)* -> Dépile l'arborescence et remonte au dossier parent en 3D
  - *Clic Gauche / Pincement Main sur la Corbeille (Tore Rouge)* -> Ouvre le dossier de la Corbeille Windows en 3D concentrique
  - *Glisser-Déposer (Drag & Drop) Souris ou Main* :
    - Fichier/Dossier sur un dossier -> Déplace l'élément dans ce sous-dossier (avec indexation intelligente et sans doublon)
    - Fichier/Dossier sur le bouton RETOUR (ou sur le parent en périphérie) -> Remonte l'élément d'un niveau dans l'arborescence
    - Fichier/Dossier sur la Corbeille -> Envoie l'élément à la Corbeille Windows native (ou le supprime définitivement si déjà dans la Corbeille)
    - Déplacer un élément hors de la Corbeille vers le dossier parent -> Restaure le fichier avec son nom et son extension d'origine préservés
  - *Glisser Clic Gauche en zone vide (Souris)* -> Translation (panning) de toute la scène 3D pour naviguer confortablement
  - *Glisser Clic Droit (Souris)* -> Rotation orbitale tridimensionnelle complète (spin) pour observer la scène sous tous les angles

[ Carte Domotique 3D de la Maison ]
  - Jarvis, affiche ma maison / Carte domotique / Mode carte 3D / Affiche la carte 3D / Ma maison 3D -> Déploie la maquette 3D interactive et dynamique de la maison
  - *Interaction tactile ou geste* -> Permet d'allumer/éteindre ou changer l'intensité/couleur des lumières et prises connectées directement en 3D
  - *Glisser Clic Gauche en zone vide (Souris)* -> Déplacement latéral (translation) dans l'environnement 3D de la maquette
  - *Glisser Clic Droit (Souris)* -> Rotation orbitale complète de la structure de la maison 3D

[ Cortex Neuronal 3D - Constellation de la Mémoire ]
  - Cortex / Affiche ton cortex / Mode cortex / Ouvre le cortex / Connexions neuronales -> Déploie la double constellation synaptique 3D interactive (mémoires vectorielles et faits)
  - *Lobe Gauche (Cyan)* -> Constellation des souvenirs conversationnels sémantiques (ChromaDB)
  - *Lobe Droit (Magenta)* -> Constellation des faits et informations statiques (jarvis_memoire.json)
  - *Clic Gauche / Pincement Main sur un Noeud* -> Ouvre la bulle de détail cybernétique holographique du souvenir (Date, Type, Contenu textuel complet de l'utilisateur et de l'assistant)
  - *Bouton "SUPPRIMER" du Panel* -> Supprime définitivement le souvenir à chaud de la base de données (ChromaDB ou jarvis_memoire.json) avec effet de désintégration 3D et de propagation d'onde lumineuse (Ripple)
  - *Sparks & Synapses* -> Visualisation dynamique de signaux électriques circulant à travers les connexions synaptiques actives
  - *Glisser Clic Gauche en zone vide (Souris)* -> Déplacement de la constellation dans l'espace 3D
  - *Glisser Clic Droit (Souris)* -> Rotation de la structure neuronale tridimensionnelle

[ Jeu d'Échecs 3D ]
  - On joue aux échecs / Lance une partie d'échecs / Partie d'échecs -> Ouvre le plateau d'échecs 3D sur le HUD
  - Lance la partie avec les [blancs/noirs] [facile/moyen/difficile] [avec/sans] chrono -> Lance et configure une nouvelle partie
  - Recommence la partie / Réinitialise le jeu -> Réinitialise le jeu à chaud sans message de confirmation et revient à l'écran de configuration du plateau
  - Quitte les échecs / Arrête la partie / Ferme le jeu -> Ferme proprement le plateau 3D d'échecs
  - *Interaction tactile ou geste (Hands Interaction)* :
    - Pincer une pièce (Index + Pouce) et la déplacer sur une case pour jouer un coup
    - Pincer/Cliquer les boutons 3D flottants à gauche de l'échiquier (DÉMARRER, RECOMMENCER, QUITTER) pour piloter le jeu à distance (boutons orientés automatiquement face à la caméra)

[ Globe Terrestre 3D ]
  - Affiche la Terre / Globe terrestre / Vue depuis l'espace -> Affiche le globe terrestre 3D, recentré, en rotation lente
  - Zoome / Rapproche-toi / Plus près (globe ouvert) -> Rapproche la caméra ; en dessous d'une certaine altitude, bascule sur la carte satellite 2D
  - Dézoome / Éloigne-toi / Plus loin (globe ouvert) -> Éloigne la caméra (et quitte la carte 2D)
  - Montre-moi / Survole / Vol vers / Zoome sur [Lieu, ville, pays] -> Vol vers la destination (plus haut pour un pays, plus bas pour une ville)
  - Affiche ma position / Où suis-je ? / Localise-moi -> Vole au-dessus de la ville réglée dans JARVIS (sinon, géolocalisation du navigateur)
  - Trace un itinéraire de [Ville A] à [Ville B] / Trajet de [A] à [B] -> Trace la route (grand cercle) entre deux villes et la cadre
  - Ferme la carte / Ferme le globe / Retour à JARVIS -> Ferme le globe et revient à l'interface principale

[ Vue de Dieu (God's Eye View) ]
  - Active la vue de Dieu / Lance la vue de Dieu / Ouvre la vue de Dieu -> Lance God's Eye View (globe 3D avec avions, bateaux, satellites, séismes, caméras publiques en direct) en plein écran. Pas encore installé : JARVIS demande s'il doit l'installer depuis la dernière release GitHub (oui / non, à la voix ou au clic) ; une nouvelle version existe : il propose la mise à jour
  - Mets à jour la vue de Dieu -> Installe la dernière release si elle est plus récente que la version installée
  - Va à Tokyo / Montre-moi Paris / Survole le Mont Blanc (vue de Dieu ouverte) -> Déplace la caméra sur ce lieu
  - Ferme la vue de Dieu (ou la croix, ou Échap) -> Referme la vue et arrête son serveur local
  - Active / Désactive les parkings (ou « la couche parkings en direct ») -> Allume la couche « Parkings · France » : environ 1 460 parkings, places libres en direct à Nantes, Aix-Marseille, Tours et Clermont-Ferrand (boutons Tous / En direct / Places libres / Gratuit / Payants)
  - Trouve-moi un parking ouvert à Saint-Étienne / Où me garer près de la gare de Nantes / Cherche un parking gratuit à [Ville] -> Donne les 3 parkings les plus proches avec leur distance et leurs places libres (jamais plus que les données : sans comptage en direct, JARVIS le dit), et allume la couche sur la zone si la Vue de Dieu est ouverte ou demandée dans la phrase (« ouvre la vue de Dieu et trouve-moi… »)
  - Active / Désactive [une autre couche : carburants, bornes de recharge, radars, crues, séismes, qualité de l'air, radar de pluie…] -> Allume ou éteint la couche France correspondante

[ Télévision (Philips / Android TV) ]
  - Allume la télé / Éteins la télé -> Contrôle électrique de votre téléviseur par Wake-on-LAN et ADB
  - Lance [Netflix / YouTube / Disney+ / Prime Video / Deezer / Crunchyroll / Twitch / Apple TV] sur la télé -> Lancement d'applications
  - Mets [Titre] sur YouTube (Télé) -> Recherche automatique et lecture directe de la première vidéo correspondante
  - Pause la télé / Reprends la télé / Stop la télé -> Contrôle de lecture multimédia par signaux ADB
  - Monte le son de la télé / Baisse le son de la télé -> Ajustement du volume (avec option "un peu" = 3 pts ou "beaucoup" = 25 pts)
  - Quitte l'application sur la télé / Retour à l'accueil -> Retour à l'écran d'accueil Android TV

[ Musique - Spotify ]
  - Lance Spotify / Mets de la musique -> Ouvre l'application Spotify et met en lecture la dernière piste
  - Joue [Titre] / Mets du [Artiste] sur Spotify -> Recherche et lance automatiquement la chanson ou l'artiste ciblé
  - Pause / Reprends / Suivant / Précédent -> Commandes de lecture globales
  - Monte le volume Spotify / Baisse le volume Spotify -> Contrôle du volume de l'application Spotify par raccourcis système
  - Mets de la musique sur YouTube (PC) -> Lance votre playlist musicale de secours sur YouTube en plein écran

[ Musique - Deezer ]
  - Ouvre Deezer / Mets de la musique sur Deezer -> Ouvre l'application Deezer et lance la lecture
  - Lance ma playlist Deezer / Ma musique personnalisée -> Ouvre l'URL de playlist ou le lien personnalisé configuré dans votre profil
  - Recherche [Titre/Artiste] sur Deezer -> Recherche via l'API Deezer et lance la lecture du meilleur résultat correspondant
  - Pause / Suivant / Précédent / Stop -> Commandes multimédia Deezer
  - Volume Deezer monte / baisse -> Ajustement du volume système pas-à-pas lors de l'écoute sur Deezer

[ HomePod Mini & Audio Casque ]
  - Passe ta voix sur le HomePod / Utilise le HomePod -> Bascule le flux audio de synthèse vocale (TTS) sur le HomePod Mini à chaud
  - Repasse sur le casque / Bascule sur le casque -> Réactive instantanément la sortie audio de votre PC
  - Règle le volume du HomePod à [X]% -> Ajustement précis du volume du HomePod de 0 à 100% via l'API AirPlay (pyatv)
  - Pause le HomePod / Reprends le HomePod -> Contrôle de lecture multimédia directe sur le HomePod Mini
  - Musique suivante / précédente sur le HomePod -> Navigation dans la playlist active du HomePod

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  AUTOPILOTE & CURSEUR VIRTUEL SUR LE WEB (Extension Chrome)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Recherche & Navigation Autonomes (Amazon & Web) ]
  - Ouvre Amazon, cherche [Produit], et clique sur le premier/troisième/cinquième article -> Simulation complète de navigation d'achat
  - Ouvre Amazon, saisis [Texte] dans la barre de recherche, clique sur le bouton de recherche et ouvre le premier article
  - Va sur [URL], tape [Texte] dans [Sélecteur/Champ] et clique sur [Bouton] -> Commande d'automatisation web universelle
  - Ouvre YouTube et recherche [Artiste/Sujet] -> Autopilote complet sur le site YouTube
  
[ Capacités Spéciales de l'Autopilote ]
  - *Filtrage Anti-Publicité* -> JARVIS filtre automatiquement les annonces sponsorisées et carrousels publicitaires sur Amazon pour ne cliquer que sur de vrais articles organiques.
  - *Sélection par Index Visuel* -> Utilise un sélecteur universel `[item-number=N]` pour repérer de manière infaillible le Nième article réellement visible à l'écran, sans se laisser induire en erreur par les décalages d'index.
  - *HUD Diagnostic en Temps Réel* :
    - Génère une bannière cybernétique `#jarvis-hud-banner` en haut de l'écran affichant les logs et l'étape d'autopilote en cours.
    - Encadre en vert fluo néon (`3px solid #00ffaa`) les éléments de saisie et les articles sur lesquels le curseur virtuel s'apprête à cliquer.
  - *File d'Attente Anti-Collision (Queue)* -> Enchaîne de façon fluide des séquences complexes de clics, saisies clavier simulées (à 100ms/caractère) et de focus.
  - *Persistance inter-pages* -> L'autopilote survit aux rechargements de page (soumission de formulaires) grâce à un stockage local temporaire persistant.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  AUTOPILOTE IA VISUEL UNIVERSEL (visual_web_agent.py)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Système autonome qui ouvre Opera GX en visible et accomplit n'importe
  quelle tâche web complexe étape par étape via la vision IA (Gemini Vision).
  Flux : Planification LLM → Screenshot → Vision → Action → Confirmation

[ Exemples de commandes ]
  - "Jarvis, cherche un hôtel avec spa à Annecy pour ce week-end à moins de 120€ sur Booking"
    → JARVIS planifie : goto booking.com → fill dates → fill destination → filter → scroll résultats
  - "Jarvis, trouve-moi les baskets Nike Air Max en taille 42 moins de 100€ sur Zalando"
    → JARVIS ouvre Zalando, cherche, filtre et te montre les résultats
  - "Jarvis, va sur Leboncoin et cherche une PS5 moins de 400€ à Lyon"
    → JARVIS navigue et affiche les annonces correspondantes
  - "Jarvis, cherche les vols Paris-Barcelone ce vendredi sur Kayak"
    → JARVIS remplit les dates, cherche et présente les offres
  - Toute commande web complexe : formulaires, recherches, réservations, comparaisons de prix

[ Contrôle de l'agent ]
  - "Ferme le navigateur" / "Stop le navigateur" / "Stop l'autopilote" / "Ferme Opera"
    → Ferme Opera GX proprement et arrête l'agent

[ Fichier ]
  n:\JARVIS\module\visual_web_agent.py

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  AUTOPILOTE OS & RPA SYSTÈME (os_autopilot_agent.py)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Système d'automatisation et de RPA natif qui traduit des consignes en langage
  naturel en une séquence d'actions physiques et système sous Windows.
  Flux : Planification LLM → Focus Fenêtre (win32) → Saisie/Action (pyautogui) → Clavier/Souris

[ Exemples de commandes ]
  - "Jarvis, lance l'autopilote OS : ouvre l'invite de commandes (cmd), tape la commande 'ipconfig' et valide."
    → Ouvre une nouvelle console CMD isolée, déplace le curseur virtuel, saisit la commande et l'exécute.
  - "Jarvis, lance l'autopilote OS : ouvre la calculatrice, tape '1250 * 4 =' pour effectuer le calcul et attends 2 secondes."
    → Ouvre la calculatrice, la force au premier plan via un clic physique de secours, et saisit le calcul.
  - "Jarvis, lance l'autopilote OS : ouvre le bloc-notes, écris 'Bonjour Neyor...' et sauvegarde le fichier sur le bureau."
    → Lance Notepad, prépare une page blanche (ctrl+n), saisit le texte AZERTY, et sauvegarde sur le Bureau.
  - "Jarvis, lance l'autopilote OS : ouvre l'explorateur de fichiers sur le dossier 'Téléchargements' et attends 2 secondes."
    → Lance directement le dossier Téléchargements sous Windows et y positionne le curseur virtuel.

[ Fichiers ]
  - Agent : n:\JARVIS\module\os_autopilot_agent.py
  - Déclencheur : n:\JARVIS\plugins\os_autopilot_resolver.py

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  DOMOTIQUE & MAISON CONNECTÉE (Home Assistant)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Lumières & Prises ]
  - Allume / Éteins la lumière du [Salon / Chambre / Bureau / Cuisine] -> Contrôle domotique instantané
  - Mets la lumière en [Couleur] -> Ajuste la couleur de la lumière (Rouge, Bleu, Vert, Cyan, Rose, Violet...)
  - Règle la luminosité à [X]% -> Configure précisément le pourcentage de luminosité de vos ampoules connectées
  - Allume / Éteins la prise du [Bureau / Sapin / ...] -> Active ou désactive l'alimentation des prises connectées

[ Confort & Capteurs ]
  - Quelle est la température dans le [Salon / Bureau] ? -> Récupère l'état thermique de vos capteurs intérieurs
  - Quel est le taux d'humidité dans le [Bureau] ? -> Niveau d'humidité ambiant
  - Règle le thermostat à [X] degrés -> Ajustement de la température du système de chauffage connecté
  - État de la batterie de [Mon téléphone / Téléphone de Julie / ...] -> Renvoie la batterie des smartphones enregistrés
  - Combien ai-je consommé d'énergie ce mois-ci ? / Consommation de [Appareil] -> Suivi énergétique précis mensuel ou journalier
  - Quelle est la puissance consommée à la maison ? / Consommation électrique -> Puissance instantanée de la maison (en Volt-Ampères)
  - Combien d'abonnés sur TikTok ? / Abonnés TikTok -> Récupère le nombre actuel de followers sur votre compte TikTok
  - Quand a eu lieu le dernier ramassage des œufs ? -> Date et heure exactes du dernier ramassage enregistré
  - Qui a son anniversaire aujourd'hui ? / Anniversaires du jour -> Récupère les anniversaires à fêter depuis votre calendrier domotique

[ Sécurité & Scènes ]
  - Active la scène [Nom de la scène] -> Ambiance préconfigurée (Cinéma, Dîner, Nuit, Réveil...)
  - Active / Désactive l'alarme -> Arme ou désarme votre système de sécurité Home Base
  - Verrouille / Déverrouille la porte -> Verrouillage physique de votre porte d'entrée
  - Active la simulation de présence -> Active ou désactive le protocole de simulation de vie domotique par les lumières

[ Aspirateur Robot ]
  - Lance le nettoyage / Aspire la maison -> Bob démarre son cycle de nettoyage
  - Arrête l'aspirateur / Pause / Retour à la base -> Contrôle du robot Bob

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  INTELLIGENCE & ASSISTANCE IA (Moteurs AI)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Intelligence & Assistance IA ]
  - Recherche approfondie sur [Sujet] -> Analyse en temps réel de plusieurs sources web via un navigateur autonome (Playwright)
  - Analyse mon écran / Aide-moi -> Capture d'écran instantanée et diagnostic visuel IA (Code, UI, bugs...)
  - Regarde mon écran / Regarde la fenêtre [nom] / Regarde mon écran de gauche -> JARVIS entoure ce qui compte, légende les cadres et commente ; « encadre [chose] » ne garde que ce qui est demandé, « efface » les retire
  - Clique sur [Bouton] / Écris [Texte] dans le champ [Nom] -> Clic et saisie intelligente par vision IA
  - Lance la caméra / Regarde-moi -> Analyse visuelle physique via la webcam physique de votre machine
  - Génère une image de [Description] / Dessine-moi [Description] -> Génère instantanément une image artistique par IA (via Pollinations.ai) et l'affiche sur l'interface du HUD en direct
  - Dictée : tape [Texte] / écris [Texte] -> Tape fidèlement le texte dicté à l'endroit exact de votre curseur textuel Windows

[ Mémoire & Apprentissage ]
  - Souviens-toi que [Information] / Enregistre que [Info] -> Enregistrement sémantique et clé-valeur immédiat à chaud
  - Oublie [Information] / Supprime le souvenir [Sujet] -> Efface une clé spécifique de votre mémoire locale et de ChromaDB
  - Qu'est-ce que tu sais sur moi ? / Liste ma mémoire -> Affiche la totalité de vos données et faits personnels retenus
  - Cherche dans mes souvenirs [Sujet] -> Recherche sémantique vectorielle profonde (ChromaDB) pour extraire vos anciens souvenirs

[ Google Workspace (Docs, Sheets, Gmail, Calendar, Tasks & Drive) ]
  - Crée un Google Doc intitulé [Titre] -> Génère et ouvre un nouveau document avec option de contenu
  - Écris / Ajoute dans mon Google Doc [Texte] -> Rédige dans le dernier document actif
  - Lis le contenu de mon Google Doc -> Lecture et analyse IA de votre document en session
  - Crée un Google Sheet intitulé [Titre] -> Génère et ouvre une feuille de calcul Sheets
  - Ajoute [Valeur1, Valeur2...] dans mon Google Sheet -> Insère une nouvelle ligne de données
  - Lis les données de mon Google Sheet de [Plage, ex: A1:C10] -> Récupération de données Sheets
  - Lis mes derniers emails / nouveaux emails -> Affiche vos 5 derniers messages non lus de la boîte principale
  - Lis le détail du dernier email -> Extraction complète et lecture du texte brut
  - Envoie un email à [Email] au sujet de [Sujet] contenant [Corps] -> Envoi d'email Gmail autonome
  - Réponds au dernier email avec [Texte] -> Rédige une réponse dans la conversation email en cours
  - Archive / Supprime le dernier email -> Gestion rapide de votre boîte mail Gmail
  - Montre mon agenda / Quels sont mes événements -> Liste vos prochains événements Google Agenda
  - Crée un événement [Titre] du [Date début] au [Date fin] -> Ajoute un rendez-vous dans Calendar
  - Modifie l'événement [Titre] en [Nouveau titre / Nouvelle heure] -> Édition dynamique d'événement
  - Supprime l'événement [Titre] -> Retrait immédiat de l'événement de l'agenda
  - Ouvre mon Google Drive -> Ouvre votre espace de stockage cloud dans le navigateur
  - Cherche sur mon Drive [Nom de fichier] -> Recherche de fichiers/dossiers sur Google Drive par nom
  - Téléverse le fichier [Chemin local] sur mon Drive -> Upload de document local vers le cloud
  - Partage le document [Titre] avec [Email] -> Configure les permissions de partage Drive
  - Crée le dossier [Nom] sur mon Drive -> Organisation de votre cloud Google Drive
  - Ajoute une tâche [Titre] dans mes tâches -> Enregistrement d'un rappel dans Google Tasks
  - Liste mes tâches Google Tasks -> Récupération de votre To-Do list active
  - Valide la tâche [Titre] comme faite -> Coche et finalise la tâche sélectionnée
  - Supprime la tâche [Titre] -> Suppression de la tâche de votre liste Google

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  OUTILS PRATIQUES, UTILITIES & CONVERSATIONNEL
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Gestion des Listes Locales ]
  - Ajoute [Élément] à ma liste de courses -> Insère un article dans votre liste de courses locale (`jarvis_listes.json`)
  - Affiche ma liste de courses / Qu'est-ce que j'ai dans ma liste ? -> Énonce vos articles à acheter
  - Vide la liste de courses / Efface mes courses -> Remet à zéro votre liste de courses locale
  - Note ça : [Texte] / Prends note de [Texte] -> Enregistre une note rapide avec horodatage dans vos notes
  - Lis mes notes / Montre mes notes -> Affiche vos 5 dernières notes locales
  - Efface mes notes / Vide mes notes -> Supprime toutes vos notes locales
  - Ajoute une tâche : [Tâche] / Ajoute à ma to-do -> Ajoute une tâche à accomplir localement
  - Mes tâches / Ma to-do / Liste de tâches -> Affiche vos tâches locales non finalisées
  - Efface mes tâches / Vide ma to-do -> Réinitialise votre to-do list locale

[ Outils Pratiques & Communication ]
  - Rappelle-moi de [Tâche] à [Heure] -> Programmation d'une alarme ou d'un rappel vocal
  - Liste mes alarmes / Annule l'alarme de [Heure] / Annule toutes les alarmes -> Gestion d'alarmes persistantes
  - Traduis [Texte] en [Langue] / Comment dit-on [Mot] en [Langue] ? -> Traduction ultra-rapide (dictionnaire de mots courants) ou IA
  - Appelle [Nom du Contact] sur WhatsApp -> Lancement instantané de l'appel audio ou vidéo WhatsApp PC

[ Jeux & Utilitaires ]
  - Lance une pièce / Pile ou face -> Lance une pièce de monnaie virtuelle pour obtenir Pile ou Face
  - Lance un dé [à X faces] / Jette le dé -> Simule un jet de dé (dé à 6 faces par défaut ou dé personnalisé à X faces)
  - Génère un nombre aléatoire entre [A] et [B] / Nombre aléatoire -> Tire un nombre au sort dans l'intervalle demandé
  - Génère un mot de passe [de X caractères] / Mot de passe sécurisé -> Crée un mot de passe hautement sécurisé à la volée (max 64 car.)
  - Épelle [Mot] / Alphabet phonétique -> Épelle phonétiquement le mot demandé à l'aide de l'alphabet radio international (NATO)
  - [Lettre] comme ? -> Donne l'équivalent phonétique de la lettre (ex: "A comme Alfa", "B comme Bravo")
  - Combien de jours avant Noël ? -> Compte à rebours festif jusqu'au 25 Décembre
  - Combien de jours avant le Nouvel An ? -> Compte à rebours jusqu'au 1er Janvier de l'année suivante

[ Culture Générale & Heure Mondiale ]
  - Quelle heure est-il à [Ville] ? -> Fuseaux horaires mondiaux (Paris, Londres, New York, Tokyo, Sydney, Dubaï, Moscou...)
  - Quelle est la monnaie de/du [Pays] ? / Devise de [Pays] -> Donne la monnaie officielle de pays (France, USA, Japon, Royaume-Uni, Suisse, Canada...)
  - Quelle est la capitale de/du [Pays] ? -> Énonce la capitale d'un pays du monde

[ Humour, Identité & Salutations ]
  - Raconte-moi une blague / Fais-moi de l'humour -> Choisit et énonce une blague amusante de son répertoire local
  - Donne-moi une citation / Inspire-moi -> Partage une citation philosophique célèbre et motivante
  - Qui es-tu ? / Quel est ton nom ? / C'est quoi JARVIS ? -> Présente son identité (Just A Rather Very Intelligent System)
  - Qui est ton créateur ? / Qui t'a fait ? -> Répond sur son créateur (Neyor), sans formule toute faite
  - Bonjour / Salut / Comment tu vas ? / Ça va ? -> Répond chaleureusement avec l'état de ses processeurs

[ Sécurité & Mises à Jour Système ]
  - Analyse mon PC / Scanne mon ordinateur / Lance le scan antivirus / Scanne le PC -> Ouvre la console de sécurité et exécute un scan antivirus en temps réel
  - Active la protection en temps réel / Désactive la protection antivirus / Sécurité live -> Active ou désactive à chaud la protection antivirus résidente
  - Mets à jour mes logiciels / Lance les mises à jour / Ouvre winget / Lance winget -> Recherche les paquets applicatifs périmés sous Windows et lance les mises à jour automatiques via Winget

[ Gestion des Compétences Dynamiques ]
  - Crée la compétence [nom] pour [description] / Apprends la compétence [nom] -> Code, intègre et compile à chaud une nouvelle compétence vocale Python dans les plugins
  - Supprime la compétence [nom] / Désinstalle la compétence [nom] -> Désactive et supprime définitivement le script de compétence personnalisé du système
  - Exécute la compétence [nom] [avec paramètre] / Lance la compétence [nom] -> Déclenche l'exécution manuelle d'une compétence vocale programmée
  - Liste mes compétences / Liste toutes tes compétences / Quelles sont mes compétences -> Énonce la liste complète de vos extensions vocales installées

[ Cortex Neuronal & Mémoire Avancée ]
  - Cherche dans mon cortex [sujet] / Trouve dans le cortex [sujet] -> Lance une recherche sémantique vectorielle dans vos souvenirs et met en surbrillance les nœuds correspondants
  - Lis ce souvenir / Raconte cette mémoire / Lis le souvenir -> Récite vocalement le contenu détaillé et la date du souvenir actuellement sélectionné dans le cortex 3D

[ Mémoire vivante ]
  - Que sais-tu sur [sujet ou personne] / Que sais-tu sur moi -> Dit ce que le graphe de mémoire retient (5 faits au plus, sans doublon)
  - Oublie tout ce que tu sais sur [sujet] -> Efface définitivement l'entité, ses faits et ses souvenirs vectoriels, après confirmation OUI / NON
  - Pourquoi tu m'as dit ça / D'où tu tiens ça -> Cite les souvenirs utilisés pour la dernière réponse
  - Corrige : [sujet] est [valeur] -> Remplace le fait retenu
  - Montre ma mémoire / Affiche la mémoire vivante -> Ouvre le cortex 3D sur le graphe
  - Arrête d'apprendre depuis les mails (agenda, réunions, journal, agent pc, studio…) / Reprends l'apprentissage -> Coupe ou remet une source d'apprentissage
  - Qu'est-ce que tu apprends -> Liste les sources actives

[ Agents (web et PC) ]
  - Range mes téléchargements / Dans le fichier [nom], ajoute [X] / Renomme ces fichiers -> Agent PC : agit sur le PC par outils, scripts, UI Automation puis vision ; autorisation OUI / NON seulement avant un bouton qui engage (envoyer, supprimer, payer, enregistrer, installer…)
  - Lance l'autopilote [tâche] / Agent PC : [tâche] -> Lance l'agent PC sur la tâche
  - Agent web : [démarche] -> Pilote le navigateur pour une démarche en ligne (autorisation avant de réserver, payer ou envoyer)
  - Arrête l'agent / Stoppe l'agent -> Interrompt l'agent en cours (web, PC ou studio)
  - Où en est l'agent -> Dit l'étape en cours
  - Annule la dernière modification -> Restaure les fichiers modifiés par l'agent PC ou le mode développeur
  - Non, fais-le autrement / Reprends la tâche -> L'agent PC reprend sa dernière tâche (dans les 15 minutes)

[ Guide pas à pas ]
  - Montre-moi comment [faire] / Guide-moi pour [faire] / Apprends-moi à [faire] -> Entoure ce qu'il faut cliquer et attend le clic (il ne clique jamais)
  - Suivant / Arrête le guide -> Étape suivante ou fin du guide

[ Documents, rapports et diagnostic ]
  - Retrouve la facture du [objet] / Que dit mon contrat sur [sujet] ? (… sur le disque D, … dans le dossier [nom]) -> Recherche par contenu, lue sur le PC
  - Ouvre le deuxième / Arrête la recherche -> Ouvre un résultat ou stoppe la recherche
  - Fais-moi un rapport sur [sujet] -> Rapport enregistré dans Documents\Rapports JARVIS
  - Lis la pièce jointe -> Lit la pièce jointe d'un mail
  - Pourquoi ça a planté ? / Corrige la panne -> Diagnostic de la dernière panne, puis correction
  - Demande à [serveur] de [tâche] -> Serveur MCP déclaré dans jarvis_config.json, après confirmation

[ Studio de création ]
  - Studio : [demande] / Crée-moi un outil (un script, une appli, un bot) qui [fait X] -> Un agent développeur crée le projet, le teste (dans Docker, sinon en Python sur le PC), le corrige et le versionne
  - Modifie le projet [nom] : [demande] -> Reprend un projet existant
  - Liste mes projets / Montre le projet [nom] -> Projets, versions, changements non figés
  - Reviens à la version précédente (d'hier, ou son identifiant) -> Restaure le projet ; autorisation si des changements ne sont pas figés
  - Arrête le projet -> Coupe l'agent, l'aperçu et les conteneurs du studio
  - Mets ça dans mes compétences -> Copie le projet dans data/skills/, non approuvé (à relire avant d'approuver)
  - Supprime le projet [nom] -> Suppression définitive après confirmation (pas de corbeille)

[ Jeu d'Échecs Avancé ]
  - Lance la partie niveau [débutant (600 Elo) / novice (800 Elo) / moyen (1000 Elo) / intermédiaire (1400 Elo) / expert (1800 Elo) / maître (2000 Elo)] -> Configure précisément le Bot IA d'échecs
  - Lance la partie avec les [blancs / noirs] [avec / sans] chrono -> Initialise la partie d'échecs 3D avec couleur et minuteur (10 minutes de temps de jeu)

[ Configuration & Flux Vocaux ]
  - Prends la voix d'homme -> Bascule sur la voix masculine (Henri en français, Ryan en anglais)
  - Prends la voix de femme -> Bascule sur la voix féminine (Denise en français, Sonia en anglais)
  - Active / Désactive le mode Iron Man -> Active ou désactive la détection continue par applaudissements pour piloter les lampes et YouTube
  - Tais-toi ! / Silence ! / Arrête ! -> Interruption immédiate du flux de parole, nettoyage de la mémoire vive et suppression instantanée des fichiers audios temporaires.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  LANGUE : FRANÇAIS & ANGLAIS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Changer de langue ]
  - Passe en anglais / Parle en anglais / Switch to English / Speak English -> JARVIS passe en anglais : reconnaissance vocale, voix, réponses, interface (réglage aussi dans Paramètres, panneau Apparence, ou à la première étape de l'assistant de premier lancement)
  - Passe en français / Parle en français / Switch to French / Speak French -> Retour au français
  - Chaque changement affiche un avis (carte du HUD avec un bouton « Redémarrer maintenant ») et JARVIS le dit : la reconnaissance, la voix, les réponses et le HUD suivent tout de suite, la console et les journaux ne suivent qu'au redémarrage de JARVIS

[ Parler à JARVIS en anglais ]
  - En mode anglais, dites vos commandes en anglais : « play some music », « set a timer for five minutes », « what time is it », « open Spotify », « show my agenda », « my day »
  - JARVIS les ramène à la commande française correspondante (avec les commandes de l'aide de JARVIS comme référence) puis les exécute : une commande anglaise coûte donc un appel Gemini de plus (~0,7 s) avant de s'exécuter ; une commande déjà comprise telle quelle (« pause the music », « take a screenshot ») n'en a pas besoin
  - Minuteurs et alarmes comprennent l'anglais : « five minutes », « in 10 minutes », « half an hour », « 7 pm », « 6:30 am », « tomorrow at 6 »
  - Les noms propres (artiste, titre, ville, nom d'une pièce) sont repris tels que vous les dites
  - Ordres d'arrêt en anglais : « stop », « shut up », « be quiet »

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  BRIEFING & OUTILS DE JARVIS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[ Briefing du matin ]
  - Ma journée / Mon briefing du matin / Mon programme du jour / Qu'est-ce que j'ai aujourd'hui ? -> Une seule phrase : la date, la météo, l'agenda Google du reste de la journée (5 événements au plus), les tâches Google, les alarmes du jour et le nombre de mails non lus. Une source en panne ou non autorisée est passée sous silence. Les sources Google demandent une première autorisation (dites par exemple « Lis mes nouveaux emails » : la fenêtre de connexion Google s'ouvre une fois). Refusé à un invité (agenda et mails privés)
  - (en anglais) My day / Give me my morning briefing / What do I have today ? -> Même briefing, salutation selon l'heure (Good morning / afternoon / evening)

[ Répétition ]
  - Répète / Redis / Redis-le / J'ai pas compris -> JARVIS redit mot pour mot sa dernière réponse

[ Consommation & quotas ]
  - Combien de requêtes Groq / Donne-moi le quota de Groq / Quota de la reconnaissance vocale -> Où en est la reconnaissance vocale par rapport aux limites de Groq (requêtes, secondes d'audio, refus récents)
  - Combien coûte Gemini aujourd'hui ? / Mes dépenses d'IA / Budget IA -> Dépenses Gemini du jour et du mois, plafond journalier (alerte à 80 % puis à 100 %)

[ Reconnaissance musicale ]
  - C'est quoi cette musique ? / Qui chante ça ? / Reconnais cette chanson -> Si Deezer joue sur ce PC, donne directement son titre ; sinon JARVIS écoute 10 secondes au micro et interroge Shazam (puis AudD en secours). Précisez « avec le micro » ou « dans la pièce » pour forcer l'écoute. Rien n'est envoyé sans cette demande

[ Routines (commandes qui se rejouent toutes seules) ]
  - Tous les jours à 8 heures, donne-moi la météo / Chaque matin à 7 h 30, [commande] / Tous les lundis à 9 h, [commande] / Toutes les 2 heures, [commande] -> Enregistre une routine ; un démon la rejoue à l'heure dite, comme si vous l'aviez dite
  - Surveille [sujet] [toutes les X heures] -> Une recherche sur le sujet à chaque échéance
  - Les commandes à effet sur le PC (arrêt, veille, suppression, envoi de mail…) sont refusées dans une routine : personne ne pourrait les confirmer. Refusé à un invité

[ Skills à script ]
  - Mes skills -> Liste les skills installés (dossier data/skills/<nom>/ avec un SKILL.md et un script)
  - Autorise le skill [nom] -> Approuve le skill (empreinte SHA-256 de son script : toute modification demande une nouvelle approbation)
  - Lance le skill [nom] / dites directement sa phrase déclencheur (« combien d'espace libre ») -> Exécute le skill approuvé, dans un environnement nettoyé

[ Discord ]
  - Envoie [message] dans le salon [nom] (ex. « Envoie salut à tous dans le salon annonces ») -> Message dans un salon déclaré (webhook ou bot, Paramètres > Discord), après confirmation à la voix et sur le HUD ; inscrit au journal d'audit
  - Écris à [Nom] sur Discord que [message] -> Écrit par la fenêtre Discord, en votre nom (option à activer, désactivée par défaut : Discord interdit d'automatiser un compte utilisateur)

[ Steam ]
  - Lance [Jeu] sur Steam / Joue à [Jeu] -> Lance le jeu (retrouvé parmi les jeux réellement installés)
  - Mes jeux Steam / Ouvre ma bibliothèque Steam -> Liste ou ouvre la bibliothèque

[ Navigateur (extension Chrome branchée) ]
  - Mets la vidéo en pause / Reprends la vidéo / Coupe le son de la vidéo -> Pilote la vidéo de l'onglet actif
  - Quels sont mes onglets ? / Va sur l'onglet [YouTube] / Ferme cet onglet -> Gère les onglets
  - Résume cette page -> Résumé de la page affichée. Sans extension connectée, JARVIS explique comment la brancher

[ Mode local (hors ligne) ]
  - Active / Passe en mode local (ou « mode hors ligne ») -> Bascule sur le modèle Ollama local (qwen3:4b-instruct, ~4 Go de VRAM) : JARVIS répond sans internet
  - Désactive le mode local -> Retour à Gemini

[ Atelier 3D (première version) ]
  - Modélise-moi un [objet] / Fais-moi un [objet] en 3D -> Questions sur les cotes manquantes, puis la pièce s'affiche dans le cylindre
  - Modifie la pièce : [changement] / Agrandis la pièce… -> Nouvelle version de la pièce
  - Reviens à la version [N] / à la version précédente -> Retour à une version
  - Exporte la pièce -> Fichier STL
  - Scanne cet objet -> Photos à la webcam puis modélisation
  - Ouvre / Ferme / Arrête l'atelier -> Affiche, ferme ou interrompt. Refusé à un invité

[ Téléphone et Remote Control ]
  - Active / Désactive l'accès téléphone -> Ouvre ou coupe l'accès réseau (redémarrage nécessaire)
  - Appaire mon téléphone -> QR code et code à 8 chiffres
  - Mes appareils appairés / Révoque le téléphone [nom] / Donne l'accès complet au téléphone
  - Active le HTTPS Tailscale / Active le Remote Control / Configure le relais [adresse]. Refusé à un invité

[ Macros et habitudes ]
  - Quand je dis [mode cinéma], [actions] -> Crée la macro ; puis dites son nom
  - Teste à blanc [mode cinéma] -> Énumère les étapes sans rien exécuter
  - Quelles sont mes habitudes ? / Transforme l'habitude 2 en routine

[ Presse-papiers et dictée ]
  - Traduis / Résume ce que j'ai copié
  - Dicte : [texte] -> Collé dans la fenêtre active

[ Conversation et voix ]
  - Active / Désactive la conversation continue ; « c'est tout » ferme la session
  - Voix de lecture féminine / Voix des alertes masculine / Teste les voix / Réinitialise les voix

[ Vidéo (payante) ]
  - Crée une vidéo de [sujet] (de 10 secondes, en 1080p, verticale) -> Prix annoncé et confirmé, puis clip affiché et enregistré
  - Modifie la vidéo : [changement] -> Retouche de la dernière vidéo
  - Ferme la vidéo. Refusé à un invité
```

## Ajouts de décembre 2026

La liste des nouvelles commandes est dans [jarvis_fonctionnalites.md](jarvis_fonctionnalites.md#ajouts-de-décembre-2026).
