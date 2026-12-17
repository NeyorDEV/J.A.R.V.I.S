<p align="right"><a href="README.md">English</a> | <b>Français</b></p>

<div align="center">
  <img src="interfaces/frontend/public/assets/favicon.png" alt="J.A.R.V.I.S" width="160" />

  # J.A.R.V.I.S

  *Un assistant vocal personnel à base d'IA, qui tourne sur votre machine.*

  [![CI](https://github.com/NeyorDEV/J.A.R.V.I.S/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/NeyorDEV/J.A.R.V.I.S/actions/workflows/ci.yml)
  [![Python](https://img.shields.io/badge/python-3.12-blue)](#prérequis)
  [![Node](https://img.shields.io/badge/node-20.19%2B-339933?logo=node.js&logoColor=white)](#prérequis)
  [![Frontend](https://img.shields.io/badge/frontend-Three.js%20%2B%20Vite-black)](interfaces/frontend)
  [![Docs](https://img.shields.io/badge/docs-guide%20des%20fichiers-orange)](docs/fr/JARVIS_FILES_GUIDE.md)
  [![GitHub](https://img.shields.io/badge/github-NeyorDEV%2FJ.A.R.V.I.S-181717?logo=github&logoColor=white)](https://github.com/NeyorDEV/J.A.R.V.I.S)
</div>

<p align="center">
  <video src="docs/images/demo.fr.mp4" poster="docs/images/apercu.webp" width="900" controls muted loop playsinline>Démo de J.A.R.V.I.S : des commandes vocales enchaînées sur le HUD</video>
  <br />
  <sub><i>Le HUD au repos : le cylindre holographique, l'horloge et la barre de commande. Menus, widgets et panneaux sortent du cylindre à la voix.</i></sub>
</p>

---

Assistant vocal : reconnaissance de la parole en permanence, biométrie vocale, interface HUD 3D (Three.js), domotique, pilotage du PC, génération de contenus (images, documents) et bien plus, le tout à la voix, **en français ou en anglais** (changement à chaud).

Backend Python (WebSocket) + frontend TypeScript/Three.js (Vite).

## Fonctionnalités

**Voix et IA**
- Écoute permanente avec mot d'éveil (« Jarvis »), détecté sur la transcription
- Reconnaissance vocale en trois paliers : Whisper local sur le GPU (faster-whisper), puis Groq Whisper, puis Google ; filtre des phrases que Whisper invente sur du silence
- Réponses génératives en flux (Gemini en modèle principal, bascule automatique vers Groq / Claude / Mistral / Grok / Ollama local selon la disponibilité)
- Synthèse vocale (edge-tts, voix françaises et britanniques ; ElevenLabs en option) avec file de parole et interruption (« stop », « silence », « tais-toi »)
- **Français et anglais** : dites « passe en anglais » / « switch to English » (ou Paramètres, ou l'assistant de premier lancement). Reconnaissance, voix, réponses, HUD et console suivent ; les commandes anglaises sont ramenées au moteur de commandes français. Un avis propose **Redémarrer maintenant**, car la console et les journaux ne suivent qu'au redémarrage. Voir les [commandes](docs/fr/JARVIS_Commandes.md)
- Personnalité JARVIS à la Iron Man : posé, loyal, humour pince-sans-rire ; les réponses sont générées à la volée, jamais toutes faites
- **Biométrie vocale** : reconnaît qui parle à son empreinte (CAM++ / sherpa-onnx) et adapte les droits (invité ou utilisateur reconnu)
- Mémoire à deux niveaux : faits clé-valeur persistants + mémoire vectorielle (ChromaDB) des conversations passées

**Interface (HUD)**
- Cylindre 3D animé (repos / écoute / réflexion / parole)
- Widgets calendrier, météo et musique affichés à la voix ; panneaux éclatés autour d'un cylindre holographique, avec une palette de commandes (Ctrl+K) de 434 phrases d'exemple
- Mode réalité augmentée (MediaPipe) avec glisser-déposer gestuel
- Globe 3D et carte pour la navigation géographique
- **Vue de Dieu** (God's Eye View, en option, installée à la demande) : globe 3D en direct avec avions, bateaux, satellites, séismes, caméras publiques et couches de données ouvertes françaises (carburants, bornes de recharge, radars, crues, radar de pluie, **parkings avec places libres en direct**), avec recherche vocale (« trouve-moi un parking ouvert à Saint-Étienne »). Voir [docs/fr/VUE_DE_DIEU.md](docs/fr/VUE_DE_DIEU.md)

**Contrôle et domotique**
- Home Assistant (lumières, prises, température, humidité, alarmes, batteries…)
- Lancement et fermeture d'applications, gestion de fichiers et de dossiers
- Médias : Spotify, Deezer, télévision (Chromecast/ADB), volume du système
- Coffre-fort chiffré (AES/Fernet + PBKDF2) pour les fichiers confidentiels, déverrouillable à la voix
- Confirmation (voix ou HUD) avant les commandes vocales destructrices (désinstaller, supprimer un fichier, vider le coffre)

**Génération de contenus**
- Images (FLUX.1 sur Cloudflare Workers AI, Pollinations en secours)
- Documents Word / PowerPoint / Excel / PDF à la demande, fusion de PDF
- Agent de navigation web autonome
- Essaim d'agents IA qui construit des sites web complets

**Divers**
- **Regarde mon écran** : JARVIS entoure et légende ce qui compte dans une fenêtre ou un écran ; **guide pas à pas** (« montre-moi comment… ») qui montre où cliquer et ne clique jamais lui-même
- **Documents** : recherche de fichiers par leur contenu (lus sur le PC), rapports rédigés, pièces jointes des mails, « pourquoi ça a planté » et « corrige la panne », serveurs MCP supplémentaires
- **Briefing du matin** : « ma journée » donne en une phrase la date, la météo, l'agenda, les tâches, les alarmes et le nombre de mails non lus
- Alarmes et minuteurs ; routines qui rejouent une commande chaque jour ou toutes les quelques heures
- Commandes vocales pour les messages Discord (confirmés à chaque fois), les jeux Steam, les onglets du navigateur (extension Chrome), la reconnaissance musicale (« c'est quoi cette musique »)
- Compteurs de consommation : quota de reconnaissance vocale et dépenses Gemini avec plafond journalier
- **Mémoire vivante** : graphe local d'entités (personnes, sujets, projets, lieux) construit à partir de vos échanges et des sources que vous activez, avec filtre de confidentialité, « que sais-tu sur X », « oublie tout sur X » et une vue cortex 3D
- **Agents PC et web** : JARVIS accomplit une tâche sur Windows (fichiers, applis, fenêtres, scripts Python) ou sur le web avec des outils, UI Automation et la vision. Il demande oui/non avant un bouton qui engage (envoyer, supprimer, payer, enregistrer, installer…) ; l'agent PC modifie des fichiers et exécute scripts et PowerShell **sans demander** (une liste noire s'applique, les fichiers écrasés par ses outils sont sauvegardés). Jamais de mot de passe
- **Studio de création** : un agent développeur qui écrit, teste et versionne des projets et des sites complets ; le code tourne dans un conteneur Docker confiné ou, sans Docker, le Python s'exécute sur le PC avec un filet qui n'est pas un bac à sable
- **Atelier 3D** (première version) : « modélise-moi un support de téléphone » : JARVIS demande les cotes manquantes, génère une pièce paramétrique, l'affiche dans le cylindre (curseurs, versions, éclatement, plein écran), la retouche à la voix ou à partir d'un scan à la webcam, et l'exporte en STL
- **Vidéo** (payante, clé Gemini avec facturation) : « crée une vidéo de … » puis « modifie la vidéo : … » ; le prix est annoncé et confirmé avant chaque génération
- **Maison 3D** : votre logement créé en le décrivant, relié à Home Assistant
- **Téléphone** : appli installable et tableau de bord pour un second écran, sur le wifi de la maison, par Tailscale ou par Remote Control (chiffré de bout en bout)
- **Au quotidien** : macros vocales, habitudes transformées en routines, presse-papiers et dictée, notes de réunion et compte rendu, suivi des colis et factures, sauvegarde quotidienne, conversation continue, trois voix (alertes, quotidien, lecture)
- Listes de courses et de tâches
- Recettes de cuisine adaptées au nombre de convives
- Système de « compétences » : JARVIS apprend de nouvelles capacités à la demande (code Python validé et confiné)
- **Décembre 2026** : arrêt d'urgence au clavier, annulation, cartes proactives (et Telegram), appuyer pour parler, reprise des agents, notifications Windows, citations vérifiées, import d'historique ChatGPT / Claude.

## Technologies

| Domaine | Technologies |
|---|---|
| Backend | Python 3, WebSocket (`websockets`), asyncio |
| LLM | Gemini (principal), Groq, Claude (Anthropic), Mistral, Grok (xAI), Ollama (local, 100 % hors ligne) |
| Voix | Silero VAD, faster-whisper (local), Groq Whisper, edge-tts, sherpa-onnx (biométrie) |
| Automatisation | Playwright (agent web), UI Automation (agent PC), Docker (studio), trimesh (atelier 3D), MediaPipe (gestes) |
| Frontend | TypeScript, Three.js, Vite (HUD avec traducteur français/anglais intégré) |
| Domotique | Home Assistant (API REST / MCP) |
| Stockage | ChromaDB (mémoire vectorielle), SQLite (graphe de la mémoire vivante, cache des documents), fichiers JSON (configuration, mémoire, alarmes, routines, macros), coffre-fort chiffré, git local (projets du studio) |

## Prérequis

- Python 3.12 (pas 3.13 ni plus) avec un environnement virtuel (`venv/`)
- Node.js 20.19+ / 22.12+ (pour le frontend)
- [Ollama](https://ollama.com) si vous voulez le mode local hors ligne
- Clés d'API : Gemini (obligatoire), Groq (conseillée en secours de la reconnaissance vocale et de Gemini ; offre gratuite limitée), Anthropic/Mistral/xAI (facultatives)

## Installation

### Installateur Windows (conseillé)

Téléchargez `JARVIS-Setup-<version>.exe` sur la page [Releases](https://github.com/NeyorDEV/J.A.R.V.I.S/releases) et lancez-le. Il installe pour l'utilisateur courant (sans droits administrateur), installe Python 3.12 s'il manque, crée l'environnement virtuel et installe les dépendances (quelques minutes, connexion internet nécessaire). JARVIS démarre ensuite depuis son raccourci, sans fenêtre de console, et un assistant de premier lancement vous aide à renseigner votre prénom, une clé d'IA (Gemini est gratuite), le micro et votre empreinte vocale.

L'installateur n'est pas encore signé : Windows SmartScreen peut avertir au premier lancement. Choisissez *Informations complémentaires*, puis *Exécuter quand même*.

### Depuis les sources

Double-cliquez sur `install.bat` (à la racine) : il crée l'environnement virtuel, installe les dépendances Python et Node, et génère le fichier `.env`.

Remplissez ensuite le `.env` généré avec au minimum :

```env
GEMINI_API_KEY=...
GROQ_API_KEY=...
# Facultatif
ANTHROPIC_API_KEY=...
MISTRAL_API_KEY=...
XAI_API_KEY=...
YOUTUBE_API_KEY=...
SERPAPI_API_KEY=...
GITHUB_MCP_TOKEN=...
HA_URL=...
HA_TOKEN=...
CLOUDFLARE_ACCOUNT_ID=...
CLOUDFLARE_API_TOKEN=...
ELEVENLABS_API_KEY=...
DISCORD_BOT_TOKEN=...
AUDD_API_TOKEN=...
# Android TV (ADB sur le réseau) et Wake-on-LAN ; les commandes télé sont désactivées sans TV_IP
TV_IP=192.168.x.x
TV_MAC=aa-bb-cc-dd-ee-ff
# Facultatif : adresses des HomePod (sinon découverts sur le réseau)
HOMEPOD_IP=
```

## Lancer le projet

Double-cliquez sur `start.bat` (à la racine) : il démarre le backend et le frontend. Avec l'installateur, utilisez le raccourci (sans fenêtre de console). Le changement de langue et « Redémarrer maintenant » relancent JARVIS depuis le HUD dans les deux cas.

Le backend écoute sur `ws://localhost:8765`. Dites **« Jarvis »** suivi de votre commande pour l'activer.

## Structure du projet

```
main.py             — Point d'entrée : ordre de démarrage, demarrer_ia() et main()
assets/              — Icône de l'application
backend/
  core/              — État partagé (shared.py), serveur WebSocket, traitement des commandes,
                       LLM (+ registre des moteurs), écoute vocale, VAD, biométrie, mot d'éveil, prompt système
  module/            — Mémoire, fichiers, domotique, navigateur, images, coffre-fort...
  controller/        — Pilotage des applications (Spotify, Deezer, télé, lanceur)
  plugins/           — Resolvers de commandes vocales (un fichier par domaine)
                       (changement de langue, briefing, Vue de Dieu, Discord, Steam...)
  sandbox/           — Sorties générées (sites créés par l'essaim d'agents)
interfaces/
  frontend/          — HUD web (Three.js, TypeScript, Vite)
  chrome_extension/  — Extension navigateur
tools/               — Installateur (Inno Setup), hook git, outils de traduction (tools/i18n_*.py)
tests/               — Suite pytest (`venv\Scripts\python.exe -m pytest tests`)
docs/                — Documentation en deux langues : docs/fr (français, référence) et docs/en (anglais), avec un sommaire dans chacune
scratch/             — Scripts de débogage et d'exploration (non versionnés)
```

Vérifications : `venv\Scripts\python.exe -m pytest tests`, `venv\Scripts\ruff.exe check .`, et dans `interfaces/frontend` : `npx tsc --noEmit -p .` et `npx eslint src`. Les textes anglais de l'interface sont dans `interfaces/frontend/src/i18n/en.json`, fabriqué par `tools/i18n_extraire.py` puis `tools/i18n_traduire.py` (seuls les nouveaux textes sont traduits).

## Sécurité et vie privée

- Coffre-fort chiffré AES-256 pour les fichiers sensibles (le mot de passe n'est jamais stocké en clair)
- Reconnaissance de la voix pour restreindre les actions sensibles en mode invité
- Confirmation voix ou HUD avant les commandes vocales destructrices (désinstallation, suppression, coffre) ; l'agent PC ne demande que devant les boutons qui engagent (voir plus haut)
- Contrôle de l'origine des connexions WebSocket, confinement des compétences générées par l'IA

---

<div align="center">

[Sommaire de la documentation](docs/fr/INDEX.md) · [Guide des fichiers](docs/fr/JARVIS_FILES_GUIDE.md) · [Fonctionnalités](docs/fr/jarvis_fonctionnalites.md) · [Commandes vocales](docs/fr/JARVIS_Commandes.md) · [Changelog](CHANGELOG.md)

Projet personnel, développé et maintenu par [@NeyorDEV](https://github.com/NeyorDEV).

</div>

## Licence

Copyright (C) 2026 NeyorDEV

J.A.R.V.I.S est un logiciel libre, diffusé sous la [licence publique générale GNU v3.0 ou ultérieure](LICENSE) (GPL-3.0-or-later).

Ce programme est fourni SANS AUCUNE GARANTIE ; voir la licence pour les détails.
Les bibliothèques tierces gardent leurs propres licences (notamment `python-chess`, GPL-3.0+).
