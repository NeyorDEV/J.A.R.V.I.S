# Relais du Remote Control de JARVIS

Piloter JARVIS depuis un navigateur, partout, sans VPN et sans ouvrir de port chez soi : le PC se connecte **lui-même** à ce relais (connexion sortante), le navigateur ouvre la page servie par le relais, et le relais fait suivre des messages **chiffrés de bout en bout** qu'il ne peut pas lire. Il tourne sur Cloudflare Workers (offre gratuite, un Durable Object par PC).

## Mise en service (une fois, environ 10 minutes)

Il faut un compte Cloudflare (gratuit) et Node.js.

```powershell
cd tools\relais_cloudflare
npm install
npx wrangler login          # ouvre le navigateur : connexion à ton compte Cloudflare
npm run deploy              # fabrique les pages, déploie, affiche https://jarvis-relais.<ton-sous-domaine>.workers.dev
```

Puis dans JARVIS (tapé dans la zone de saisie du HUD, ou dit) :

1. `configure le relais https://jarvis-relais.<ton-sous-domaine>.workers.dev`
2. `active le Remote Control` (le PC se connecte au relais ; il se reconnecte seul à chaque démarrage)
3. `appaire mon téléphone` : un QR code et un lien s'affichent (valables 2 minutes). Scanne le QR code, ou ouvre le lien dans le navigateur.

Ensuite, l'adresse du relais (`/telephone.html` ou `/tableau.html`) marche depuis n'importe où : l'appareil se reconnaît par son jeton. « état du remote control » dit si le PC est connecté, « mes appareils appairés » et « révoque le téléphone … » gèrent les appareils (les mêmes que pour le wifi).

## Ce que voit le relais

- **Jamais le contenu** : commandes, réponses, jetons et codes passent chiffrés (ECDH P-256 entre une clé éphémère du navigateur et la clé fixe du PC, HKDF-SHA256, AES-256-GCM, compteurs anti-rejeu). La clé publique du PC voyage dans le fragment (`#`) du lien, qui n'est pas envoyé au serveur : le relais ne peut donc pas se faire passer pour le PC.
- **Ce qu'il voit** : qu'un PC et des navigateurs sont connectés à une salle (identifiant de 128 bits), la taille et l'heure des messages, les adresses IP.
- **Droits** : un navigateur appairé a le régime « invité » (commandes seulement : pas de fichiers, réglages, désinstallation, coffre, domotique) tant que tu n'as pas dit « donne l'accès complet au téléphone » depuis le PC.

## Limites et précautions

- **Protège ton compte Cloudflare (double authentification)** : le relais sert la page que ton navigateur exécute. Le chiffrement de bout en bout protège contre un relais qui écoute, pas contre quelqu'un qui prendrait le contrôle de ton compte Cloudflare et ferait servir une page piégée.
- Huit navigateurs au plus par PC, messages de 60 Ko au plus (une image lourde n'est pas transmise). Pas de limite de débit par navigateur (usage personnel).
- Le secret d'hôte (`data/remote.json`) est fixé par la première connexion du PC. Si le fichier est perdu ou si tu veux changer de salle, supprime-le : JARVIS en crée un nouveau (il faudra réappairer les appareils).
- Un PC éteint, ou JARVIS fermé, rend la page « PC injoignable » ; l'appareil se reconnecte tout seul au retour de JARVIS.

## Développement et tests

- `npm run pages` fabrique les pages (`interfaces/frontend` : `npm run build:relais`) dans `public/`.
- `npm run dev` lance le relais en local sur `http://127.0.0.1:8787` (moteur Workers réel, aucun accès à internet).
- Banc de bout en bout : `scratch/outils_test/serveur_remote_demo.py` (le vrai serveur de JARVIS relié au relais local) puis `capture_remote.py` (Chromium : appairage, réponses, confirmation, reconnexion, mauvais code, tableau de bord, et contrôle que le relais ne voit rien en clair).
