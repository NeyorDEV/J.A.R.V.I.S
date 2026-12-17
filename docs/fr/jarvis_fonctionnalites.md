**Français** | [English](../en/jarvis_fonctionnalites.md)

# Fonctionnalités

```text
================================================================================
           J.A.R.V.I.S — INVENTAIRE CONCIS DES FONCTIONNALITÉS CODÉES
================================================================================
Ce document présente un descriptif rapide et synthétique de chaque fonctionnalité
programmée dans le système J.A.R.V.I.S.

================================================================================
1. PIPELINE AUDIO & BIOMÉTRIE (main.py, core/)
================================================================================
* Détection de parole (VAD) : Utilise Silero VAD (ONNX) avec repli sur l'énergie RMS.
* Biométrie vocale (CAM++ Deep Learning) : Identifie l'utilisateur via sa voix (modèle de réseau de neurones profond multi-empreintes pour plus de robustesse) et restreint l'accès aux invités.
* Détection de claps : Coupe la parole de JARVIS sur un simple clap, et le réveille sur un double clap.
* Réduction de feedback (Barge-in) : Purge le son des haut-parleurs sous 1800 RMS pendant que JARVIS parle.
* Interruption vocale ("Stop") : Arrêt instantané tolérant aux déformations (stop, top, hop, coupe, etc.).
* Synthèse vocale (TTS) hybride : edge-tts en ligne avec buffer de lecture pygame, repli SAPI5/pyttsx3 natif hors-ligne ; ElevenLabs en option.
* Reconnaissance vocale en trois paliers : Whisper local sur le GPU (faster-whisper), puis Groq Whisper, puis Google ; filtre des phrases que Whisper invente sur du bruit.
* Langue : français ou anglais (voir la section 22) : reconnaissance, voix, réponses, interface.

================================================================================
2. COMPOSANTS HUD & INTERFACES 3D (frontend/src/)
================================================================================
* Cylindre holographique central (canvas 2D) : réactif aux états d'écoute, de calcul et de parole, avec une roue de recherche de catégorie et un écran qui s'ouvre pour les widgets.
* Widgets d'information : Calendrier interactif, prévisions météo en direct et lecteur de musique (Deezer).
* Cartes contextuelles (Cards HUD) : Notifications néon avec barre de progression de fermeture animée.
* Visualiseur de fréquence : Barre de spectre audio dynamique en bas de l'écran.

================================================================================
3. GLOBE TERRESTRE 3D (frontend/src/globe.ts, module/globe_local.py)
================================================================================
* Earth 3D : Modélisation Three.js réaliste de la Terre avec textures jour/nuit, nuages et scanlines.
* Pilotage vocal : Commandes de zoom spatial ("rapproche/éloigne") et vols vers une ville avec géocodage.
* Transition intelligente : Bascule automatique du globe vers la carte 2D si la caméra approche trop.

================================================================================
4. VUES 3D PLEIN ÉCRAN & SUIVI GESTUEL (frontend/src/vues_3d.js, hud/vues_3d.ts)
================================================================================
* Ouverture à la voix : explorateur spatial, maison 3D, cortex, échecs et radar réseau s'ouvrent directement, une vue à la fois (l'ancien mode hologramme a été supprimé).
* Rendu commun : scène Three.js avec lueur (bloom), aberration chromatique et fond étoilé.
* Tracking MediaPipe : Capture webcam en direct pour dessiner le squelette de vos mains et piloter la vue (pincer pour attraper, deux mains pour tourner).
* Clics virtuels : Pincement de doigts pour cliquer à distance sur les panneaux des vues.
* Jeu d'Échecs 3D (ChessMap) : Plateau d'échecs 3D interactif et tactile avec options vocales/HUD complets, boutons 3D flottants orientés intelligemment et suivi gestuel.

================================================================================
5. CARTOGRAPHIE 3D DOMOTIQUE (frontend/src/domotic_map.ts, core/ha_mcp_client.py)
================================================================================
* Maison 3D : Modélisation à niveaux (pièces transparentes extrudées) de votre habitat.
* État en direct : Nœuds connectés réagissant en temps réel à l'état de vos lumières/prises dans Home Assistant.
* Commutations directes : Clic sur un composant 3D pour commuter l'appareil correspondant dans la maison.
* Pilotage vocal : commandes en langage naturel routées vers le serveur MCP natif de Home Assistant
  (plus de liste d'appareils codée en dur — tout appareil exposé côté HA est utilisable immédiatement).

================================================================================
6. CORTEX NEURONAL 3D - HISTORIQUE DE MÉMOIRE (frontend/src/cortex_map.ts)
================================================================================
* Constellation synaptique : Graphe 3D de votre mémoire à long terme (conversations ChromaDB et clés locales).
* Panneau de gestion : Clic sur un neurone pour écouter, corriger ou supprimer définitivement un souvenir.

================================================================================
7. EXPLORATEUR DE FICHIERS SPATIAL 3D (frontend/src/spatial_explorer.ts)
================================================================================
* Arborescence spatialisée : Rendu 3D des dossiers locaux (tores) et fichiers (octaèdres).
* Panneaux d'aperçu : Survoler un fichier affiche ses métadonnées, les premières lignes de code ou une image.

================================================================================
8. EXTENSION CHROME D'AUTOMATISATION WEB (chrome_extension/)
================================================================================
* Pilotage à distance : Socket locale reliant JARVIS au navigateur pour exécuter des scénarios web.
* Curseur virtuel néon : Pointeur physique fluide qui se déplace sur la page pour simuler les clics.
* Bannière de statut : Bandeau affiché sur le navigateur résumant l'action en cours.

================================================================================
9. ROUTAGE HYBRIDE MULTI-CERVEAU & SÉCURITÉ (core/llm_chat.py, core/traitement.py)
================================================================================
* IA hybride : Gemini en premier (flux, bascule entre modèles), secours Groq / Claude / Mistral / Grok, puis Ollama (qwen3:4b-instruct, 100 % hors ligne, mode local activable à la voix), puis SerpAPI. Le system prompt n'envoie que les domaines d'actions utiles à la phrase.
* Auto-évolution : Pipeline de modification de son propre code avec tests unitaires automatiques et rollback.
* Protection invité : Blocage d'accès aux fichiers, emails et commandes système pour les voix non reconnues.

================================================================================
10. ASSISTANTS PRATIQUES & VIE QUOTIDIENNE (plugins/, module/)
================================================================================
* Recettes de cuisine : Génération adaptative selon le nombre de personnes et affichage/lecture du processus.
* Système d'alarmes : Alarmes persistantes (`alarmes.json`) en arrière-plan à heure fixe ou relative.
* Listes locales : Création et lecture hors-ligne de listes de courses, notes et todos (`jarvis_listes.json`).
* Générateur d'images : FLUX.1 schnell sur Cloudflare Workers AI (gratuit), repli sur Pollinations ; l'image est affichée dans le HUD.

================================================================================
11. NAVIGATEUR VISUEL & AUTOPILOTE OS (module/)
================================================================================
* Autopilote Windows : Traduction de requêtes en actions système (clavier, clics, lancements) via PyAutoGUI.
* Saisie et dossiers sécurisés : Presse-papiers AZERTY anti-conflit et détection des créations de fichiers.
* Agent web visuel (Opera GX) : Lance Opera avec vos cookies et sessions et navigue par analyse de screenshots (Gemini Vision).

================================================================================
12. INTÉGRATIONS SERVICES CLOUD & WEB (module/)
================================================================================
* Google Services : Lecture et écriture autonomes sur Gmail, Calendar, Drive, Docs, Sheets et Tasks.
* Chromecast & TV (ADB) : Allumage TV (WoL), contrôle du volume, Youtube Cast et lancement d'applications.
* Musique (Deezer/Spotify) : Commandes multimédias Windows et récupération du titre en cours.
* Météo : météo (Open-Meteo/wttr.in).
================================================================================
13. CONFIGURATION API À CHAUD (main.py, frontend/)
================================================================================
* Sauvegarde en direct : Modification des clés d'API (Gemini, Mistral, Groq, SerpApi, etc.) depuis le HUD avec écriture asynchrone automatique dans le fichier `.env` à la racine et rechargement des clients IA à chaud.

================================================================================
14. MENU EN ROUE & DIALOGUES (frontend/src/hud/menu_roue.ts, panels/confirm_dialog.ts)
================================================================================
* Menu en roue : le disque de veille s'ouvre en cylindre ; les commandes y forment une roue de cartes courbes à deux niveaux (groupes, puis commandes). Il regroupe les contrôles (GPU Boost, clavier visuel, désinstallateur, domotique, vider le cache, aide, clés API, paramètres).
* Liaison robuste : Liaison événementielle directe et résiliente pour basculer les écrans, masquer le clavier visuel ou fermer le menu de manière fluide.

================================================================================
15. DÉSINSTALLATEUR D'APPLICATIONS INTERACTIF (frontend/src/panels/uninstaller_panel.ts)
================================================================================
* Registry Scanner : Analyse en arrière-plan des logiciels Windows installés via les registres 32/64 bits.
* UI Réactive : Filtre de recherche instantané, bouton de désinstallation et barre de progression fluide pendant le processus système.

================================================================================
16. MISE A JOUR LOGICIELLE INTÉGRÉE - WINGET (frontend/src/panels/winget_panel.ts)
================================================================================
* Détecteur d'obsolescence : Vérifie asynchronement les versions logicielles de Windows via Winget.
* Badge de notification : Affiche sur le bouton menu le nombre de paquets à mettre à jour.
* Console en temps réel : Log dynamique et asynchrone des étapes de téléchargement et d'installation.

================================================================================
17. ANTIVIRUS SCANNEUR & PROTECTION RÉSIDENTE (module/antivirus_live.py, frontend/src/panels/antivirus_panel.ts)
================================================================================
* Scanner à la demande : Scan rapide de répertoires ou fichiers spécifiques avec reporting.
* Protection en temps réel : Moniteur résident activable à chaud pour bloquer l'écriture de scripts malveillants.

================================================================================
18. CYLINDRE HOLOGRAPHIQUE ET ROUE DE RECHERCHE (frontend/src/cylindre.ts, cylindre_themes.ts)
================================================================================
* Roue de recherche : la catégorie et la sous-catégorie sont devinées d'après la phrase, puis confirmées par le backend (module réellement exécuté).
* Écran du cylindre : il s'ouvre pour les widgets et les panneaux, avec une fiche du module (phrase, mot reconnu, sous-catégories, rang, durée de recherche, étapes).
* Panneaux latéraux : ils sortent du sol et s'y enfoncent ; l'onde « entrée audio » suit le niveau réel du micro.

================================================================================
19. AIDE ET PALETTE DE COMMANDES (frontend/src/hud/aide_commandes.ts, pieces_outils.ts)
================================================================================
* Palette de commandes (Ctrl+K) : 434 phrases d'exemple rangées à la main dans les 21 catégories du cylindre, avec recherche ; un clic lance la commande.
* Traduite en anglais avec le reste du HUD : la recherche trouve aussi bien le texte français que l'anglais.
================================================================================

================================================================================
20. VUE DE DIEU : GOD'S EYE VIEW ET COUCHES FRANCE (module/vue_de_dieu.py, module/gev_*.py)
================================================================================
* Installation à la demande : JARVIS télécharge la dernière release de God's Eye View (globe 3D en direct : avions, bateaux, satellites, séismes, caméras) dans data/gods_eye_view/, la met à jour, la lance et l'arrête (Node portable si besoin). Rien n'est installé sans votre accord (question oui / non).
* Traduite en français et réglée pour la France : couches ajoutées par JARVIS (gev_couches.js) : carburants, bornes de recharge, radars automatiques, crues, séismes, qualité de l'air, sécheresse, sites Seveso, baignades, radar de pluie Météo-France, caméras, et **parkings** (environ 1 460, places libres en direct à Nantes, Aix-Marseille, Tours et Clermont-Ferrand). Données ouvertes téléchargées en tâche de fond, sans clé.
* Recherche vocale de parkings : « trouve-moi un parking ouvert à Saint-Étienne » : les 3 plus proches, distance, places libres ; JARVIS dit quand il n'a pas de comptage en direct.
* Détails et limites : docs/fr/VUE_DE_DIEU.md.

================================================================================
21. BRIEFING DU MATIN ET OUTILS DU QUOTIDIEN (module/briefing.py, module/routines.py, plugins/)
================================================================================
* Briefing : « ma journée » donne en une phrase la date, la météo, l'agenda du reste de la journée, les tâches, les alarmes et le nombre de mails non lus (sources Google lues seulement avec un jeton valide sans interaction ; une source en panne est passée sous silence).
* Routines : « tous les jours à 8 heures, donne-moi la météo » : une commande qui se rejoue toute seule (démon, data/routines.json) ; les commandes à effet sur le PC sont refusées.
* « Répète » : JARVIS redit sa dernière réponse. Reconnaissance musicale : « c'est quoi cette musique » (titre Deezer direct, sinon 10 s de micro puis Shazam / AudD).
* Skills à script : dossiers data/skills/<nom>/ (SKILL.md + script) approuvés par empreinte SHA-256, exécutés dans un environnement nettoyé ; import depuis GitHub sans jamais approuver.
* Discord : message dans un salon (webhook ou bot) ou à quelqu'un (option), toujours confirmé. Steam : lancement des jeux installés. Navigateur : pilotage de l'onglet actif par l'extension Chrome.
* Quotas et dépenses : « combien de requêtes Groq », « combien coûte Gemini aujourd'hui » (plafond journalier, alertes à 80 % et 100 %).

================================================================================
22. LANGUE : FRANÇAIS ET ANGLAIS (core/i18n.py, plugins/langue_resolver.py, frontend/src/i18n/)
================================================================================
* Réglage : Paramètres (panneau Apparence), première étape de l'assistant de premier lancement, ou à la voix (« passe en anglais », « switch to English »). Clé « langue » de jarvis_config.json. Un avis (carte du HUD avec un bouton « Redémarrer maintenant ») s'affiche à chaque changement : la console et les journaux ne suivent qu'au redémarrage.
* Voix : Ryan / Sonia (en-GB) en anglais, Henri / Denise (fr-FR) en français. Reconnaissance vocale réglée sur la langue, mots d'arrêt et hallucinations Whisper des deux langues.
* Commandes en anglais : si aucun resolver ne comprend la phrase telle quelle, Gemini la ramène à la commande française qu'un utilisateur dirait (avec les commandes de l'aide en exemples) ; elle suit ensuite le chemin normal. Minuteurs et alarmes comprennent l'anglais (« five minutes », « 7 pm »).
* Réponses : les phrases des resolvers (écrites en français) sont traduites avant d'être dites ; la conversation avec Gemini se fait directement en anglais (rappel de langue au début et à la fin du prompt).
* Interface : traducteur de DOM et de canvas avec un dictionnaire de ~1 800 textes (fabriqué par tools/i18n_extraire.py et tools/i18n_traduire.py), modèles pour les textes à variable, textes dynamiques du serveur traduits à la demande, dates et nombres selon la langue.
* Console : ~700 messages traduits à l'affichage (tools/i18n_console.py), libellés du tableau de bord, ligne « [DIT] » avec la phrase dite ; le journal data/jarvis_run.log reste en français.
* Limites : une commande anglaise coûte un appel Gemini de plus (~0,7 s) ; les contenus de l'utilisateur (titres d'agenda, noms de pièces, artistes) ne sont jamais traduits.

================================================================================
23. REDÉMARRAGE ET MISES À JOUR (core/lancement.py, core/mises_a_jour.py, tools/installateur/)
================================================================================
* Redémarrage depuis le HUD : le bouton « Redémarrer maintenant » lance un relanceur dans une nouvelle console, qui attend la fin de l'ancien JARVIS (micro, ports et base de mémoire libérés) puis démarre le nouveau ; la console de start.bat est fermée. Vérifié avec le lancement par start.bat et par le raccourci installé (pythonw).
* Mises à jour : compare la version installée à la dernière release GitHub (vérification au lancement, coupable avec « maj_auto »: false) et propose la mise à jour : « Mettre à jour maintenant » télécharge l'installateur, vérifie son SHA-256, l'installe en silencieux puis relance JARVIS (réglages et mémoire conservés) ; installé depuis les sources, le bouton ouvre la page de téléchargement. Installateur Windows (Inno Setup) : Python 3.12 et dépendances installés automatiquement, assistant de premier lancement en 5 étapes (profil et langue, clé d'IA, micro et voix, options, fin).

================================================================================
24. API LOCALE ET CONSOLE (core/api_locale.py, core/console_ui.py)
================================================================================
* API locale compatible OpenAI (désactivée par défaut : JARVIS_API_TOKEN dans .env et "api_locale": {"actif": true, "port": 8770} dans jarvis_config.json) : d'autres outils du PC (éditeur, scripts, Open WebUI) parlent à JARVIS comme à un modèle.
* Console : tableau de bord en direct (moteurs, voix, ressources, état du micro) et fil des échanges, tout est journalisé horodaté dans data/jarvis_run.log ; console_detail: true dans jarvis_config.json pour tout afficher.

================================================================================
25. MÉMOIRE VIVANTE (module/mv_*.py, plugins/memoire_vivante_resolver.py)
================================================================================
* Graphe d'entités local (data/memoire_vivante.db, jamais envoyé) : personnes, applis, sujets, objets, projets, lieux, organisations, reliés par des faits et des relations typées. Gemini les extrait de vos échanges et des sources que vous laissez activées (réunions, agenda, mails, journal, habitudes, colis, analyses d'écran, résultats des agents et du studio), chacune avec son interrupteur, dans la limite de 20 % du plafond de dépense du jour.
* Filtre de confidentialité avant toute extraction : IBAN, cartes, codes, mots de passe et fenêtres de coffre-fort ou de banque ne sont jamais retenus.
* Vie du graphe : fusion des doublons, estompage progressif des souvenirs peu utiles, contradictions (le nouveau fait remplace l'ancien), consolidation une fois par jour.
* Rappel : les souvenirs liés aux personnes et sujets cités sont ajoutés au contexte de Gemini ; « moi » désigne la personne qui parle (profil vocal).
* Cortex 3D : il affiche ce graphe (une couleur par type, fiche au clic, effacement d'une entité confirmé).
* Commandes : « que sais-tu sur X » / « sur moi », « oublie tout ce que tu sais sur X » (confirmé, effacement définitif), « pourquoi tu m'as dit ça », « corrige : … », « montre ma mémoire », « arrête d'apprendre depuis les mails », « reprends l'apprentissage », « qu'est-ce que tu apprends ».

================================================================================
26. AGENTS : WEB ET PC (module/agent_web.py, module/agent_pc*.py, plugins/agent_pc_resolver.py)
================================================================================
* Agent web : Gemini pilote le navigateur par outils, en boucle (page lue par sa structure, éléments numérotés), pour une démarche en ligne ; autorisation avant de réserver, payer ou envoyer, jamais de mot de passe.
* Agent PC : même principe pour tout Windows, en trois étages : outils précis (fichiers, dossiers, applis, fenêtres, presse-papiers, PowerShell, scripts Python), UI Automation (contrôles numérotés, clic, saisie, touches) et vision (capture de la fenêtre, dernier recours). Il peut poser une question, chercher sur le web, regarder une image ou un PDF, et reprendre sa dernière tâche. Exemple : « dans le fichier budget, ajoute une ligne loyer 650 ».
* Garde-fous de l'agent PC : autorisation voix + HUD (OUI / NON, 60 s sans réponse = refus) seulement avant un bouton qui engage (envoyer, supprimer, payer, enregistrer, installer…) ; fichiers, scripts et PowerShell passent sans demander (un script qui lance un programme ou va sur le réseau demande l'accord). Une liste noire reste appliquée ; jamais de mot de passe ni de champ de carte, jamais de fenêtre de banque ou de coffre-fort. Les fichiers écrasés par ses outils sont sauvegardés (« annule la dernière modification »). Le filet des scripts n'est pas un bac à sable. Budgets : 100 étapes, 30 minutes.
* Agent web et agent PC peuvent tourner en même temps (l'écran reste à l'agent web) ; « arrête l'agent web / PC / tout » (ou le bouton ARRÊTER, ou le coin de l'écran pour l'agent PC) les interrompt ; panneau du HUD en pièces flottantes (tâche, étape, actions, curseur bleu sur la fenêtre pilotée).

================================================================================
27. STUDIO DE CRÉATION (module/studio*.py, plugins/studio_resolver.py)
================================================================================
* Un agent développeur écrit, teste, corrige et versionne des projets (outil, script, appli, bot, site) à partir d'une demande en français. Projets dans backend/sandbox/<projet>/, avec un git local (versions, retour en arrière, comparaison) ; un projet de l'essaim peut être repris.
* Exécution dans un conteneur Docker confiné : un seul montage (le dossier du projet), réseau coupé, système de fichiers en lecture seule, sans droits, aucune clé de JARVIS. Sans Docker prêt, le Python d'un projet s'exécute sur le PC (écriture limitée au projet, ni réseau ni programme) : ce n'est pas un bac à sable. Docker absent : JARVIS propose de l'installer (winget, après votre accord, en disant ce qu'il reste à faire : conditions de Docker Desktop, redémarrage possible), arrêté : il propose de le démarrer.
* Autorisation (OUI / NON) pour : internet, installation de paquets, serveur d'aperçu, copie en compétence, suppression d'un projet, retour de version qui écrase des changements.
* Qualité imposée : conventions de structure et de nommage, tests exigés avant de terminer (et réussis si Docker est prêt), contrôle de syntaxe avant chaque version, fichier de CI GitHub écrit en fin de tâche, bilan des tests dans le compte rendu.
* Sites web : plan de design écrit (DESIGN.md : couleurs, typographie, mise en page, principes, hypothèses), contrôle statique (images vides ou lourdes, liens morts, texte de remplissage, mentions légales, politique de confidentialité et consentement si formulaire, CGV si vente, Open Graph, sitemap, favicon, 404), images générées (FLUX) et recompressées, et essai dans un vrai Chromium à 1280, 768 et 390 px (erreurs JavaScript, contrastes, focus clavier, menu mobile). Les informations légales inconnues sont marquées [À RENSEIGNER : champ], jamais inventées : les pages légales sont des modèles, pas un avis juridique.
* Commandes : « studio : … », « crée-moi un outil qui … », « modifie le projet X : … », « liste mes projets », « montre le projet X », « reviens à la version précédente / d'hier », « arrête le projet », « mets ça dans mes compétences », « supprime le projet X ».
* Panneau du HUD : aperçu du site (iframe isolée), fichiers et dernière sortie, étape, actions, ARRÊTER. Limite : le goût du design reste celui du modèle ; jamais essayé de bout en bout avec un vrai Docker.

================================================================================
28. ÉCRAN ANNOTÉ ET GUIDE PAS À PAS (module/ecran_*.py, module/guide.py)
================================================================================
* « Regarde mon écran » : JARVIS entoure ce qui compte dans la fenêtre active, ou sur l'écran désigné, avec une légende par cadre et un commentaire parlé ; les cadres suivent leur contenu et s'effacent d'eux-mêmes ou avec « efface ».
* Guide pas à pas : « montre-moi comment… » : JARVIS entoure ce qu'il faut cliquer, attend le clic, puis montre la suite. Il ne clique jamais lui-même.
* Refusé pour une fenêtre de banque ou de coffre-fort. L'image part chez Gemini (chez Groq si le crédit Gemini est épuisé).

================================================================================
29. DOCUMENTS, RAPPORTS ET DIAGNOSTIC (module/recherche_documents.py, rapport.py, diagnostic.py, pieces_jointes.py)
================================================================================
* Recherche par contenu : PDF, Word, Excel, texte et images lus sur le PC, à la demande (Documents, Bureau, Téléchargements, un disque ou un dossier nommé).
* Rapports : « fais-moi un rapport sur … » (dans Documents\Rapports JARVIS). Pièces jointes Gmail : « lis la pièce jointe ».
* Diagnostic : « pourquoi ça a planté », puis « corrige la panne ». Le mode développeur lit le code, lance les tests, fait relire par un second modèle et montre l'étape en cours.
* Serveurs MCP ajoutés sans code (`mcp_serveurs` dans jarvis_config.json), « demande à <serveur> de … » après confirmation.

================================================================================
30. ATELIER 3D (module/atelier*.py, plugins/atelier_resolver.py) — PREMIÈRE VERSION
================================================================================
* « Modélise-moi un … » : questions sur les cotes manquantes, script paramétrique écrit par Gemini (secours Groq), contrôlé puis exécuté dans un environnement isolé créé après accord (data/atelier/venv).
* HUD : pièce en filaire dans le cylindre, curseurs de cotes (sans rappel au modèle), versions, éclatement, plein écran, rotation et zoom à la souris ou aux mains, export STL.
* « Scanne cet objet » : photos à la webcam, puis comparaison photos / rendus pour corriger la pièce.
* Refusé à un invité. Limites : la justesse de la forme dépend du modèle ; le scan donne des proportions approchées, pas des cotes mesurées.

================================================================================
31. TÉLÉPHONE ET REMOTE CONTROL (core/appareils.py, core/remote_control.py, plugins/appareils_resolver.py)
================================================================================
* Désactivé par défaut. Appareils appairés par code à 8 chiffres ou QR code, droits limités (profil invité) sauf accord explicite, révocables.
* Appli installable (telephone.html) et tableau de bord en lecture seule (tableau.html), sur le wifi de la maison ou par Tailscale.
* Remote Control : depuis n'importe quel navigateur, par un relais Cloudflare, chiffré de bout en bout, sans port ouvert.

================================================================================
32. AUTOMATISATIONS DU QUOTIDIEN (module/, core/, plugins/)
================================================================================
* Macros : « quand je dis mode cinéma, … », test à blanc ; habitudes repérées et transformables en routines.
* Presse-papiers (« traduis ce que j'ai copié ») et dictée dans la fenêtre active (« dicte : … »).
* Sauvegarde quotidienne des données et restauration confirmée ; « qu'est-ce que tu as fait hier ».
* Conversation continue (sans redire « Jarvis ») et trois voix : alertes, quotidien, lecture.

================================================================================
33. VIDÉO (module/video.py, plugins/video_resolver.py)
================================================================================
* « Crée une vidéo de … » (3 à 15 s, 6 par défaut ; 360p à 4K, 720p par défaut ; « verticale »), retouche « modifie la vidéo : … », affichage dans le HUD, fichier dans Vidéos\JARVIS.
* Toujours payant (Gemini Omni, environ 0,07 $ la seconde en 720p) : prix confirmé avant chaque génération, plafond du jour respecté, refusé à un invité.
```

## Ajouts de décembre 2026

### Confiance et contrôle
- **Résultat vérifié** : après un lancement d'application, JARVIS dit « fait » seulement s'il a vu le programme, sinon « non vérifié ».
- **Arrêt d'urgence** : Ctrl+Alt+Fin (réglage `raccourci_arret`) coupe la parole et les agents ; le bouton Stop du HUD fait de même.
- **Anti-boucle** : un agent qui répète la même action sans effet est arrêté.
- **Secrets masqués** : clés, jetons, mots de passe, IBAN, cartes et codes sont masqués avant d'aller au modèle ou d'être dits.
- **Annuler** : « annule la dernière action » (renommage, déplacement, tri, volume, appareils ; 30 minutes).
- **Journal chaîné** : « vérifie ton journal » détecte une ligne modifiée ou retirée.
- **Statistiques** : « tes statistiques » (durées et erreurs sur sept jours, `data/traces.jsonl`, sans contenu).
- **Autorisations des serveurs MCP** : « toujours oui pour github », « demande-moi pour github », « jamais pour github ».

### Voix
- **Appuyer pour parler** : réglage `touche_parole`.
- **Écoute pendant qu'il parle** : le mot d'éveil l'interrompt ; son propre écho est ignoré.
- **Mots mal entendus** : « quand tu entends diseur, comprends Deezer ».
- **Voix locale Piper** (facultative) : `"piper": {"exe": "…", "modele": "….onnx"}`, fichiers à télécharger soi-même.

### Agents
- Sauvegarde après chaque étape et reprise après redémarrage, « ajoute à la tâche : … », « conclus maintenant », attente en cas de quota.
- Modèle par usage : `modeles_usage` (`agent_pc`, `agent_web`, `studio`).

### Proactivité
- **Cartes** « Fais-le » / « Ignorer » (4 par heure au plus, silence de 22 h à 8 h, un genre ignoré 3 fois se tait ; « réactive les cartes ») : rendez-vous proche, colis et factures, sujets surveillés, habitudes.
- **Sujets** : « surveille le sujet … » (clé SerpAPI), « qu'est-ce que tu surveilles ».
- **Téléphone** : mêmes cartes par Telegram (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` dans `.env`), envoi seul.
- **Notifications Windows** : « lis mes notifications », « ai-je une réponse sur … », « préviens-moi si … écrit ».
- **WhatsApp** : « réponds à Paul sur WhatsApp : … » prépare le brouillon ; l'envoi reste manuel.

### Recherche et mémoire
- **Citations vérifiées** : dans un rapport de recherche, une phrase dont la citation est introuvable dans la source est retirée.
- **Import d'historique** ChatGPT / Claude : « importe mon historique » (export dans Téléchargements).

### Quotidien
- « lance un pomodoro », « ajoute une carte : question = réponse » puis « interroge-moi », « qu'est-ce qui prend de la place dans mes téléchargements », « mes trois priorités », « revue de la semaine », « vérifie avec la caméra » (deuxième photo), pause des médias quand on quitte le bureau (`pause_si_absent_min`).
