// Index de l'aide et de la palette de commandes : les phrases qu'on peut dire à JARVIS, rangées à la main dans l'une des 21 catégories
// du cylindre (cylindre_themes.ts). Chaque phrase est un exemple qui marche (resolvers de backend/plugins, commandes locales, actions de
// l'IA), écrits comme des phrases complètes. Pour ajouter une commande : l'écrire dans la bonne catégorie.
// La sous-catégorie est celle que la roue de recherche choisirait pour la phrase (même `choisir`), si elle tombe dans la même catégorie.
import { CATEGORIES, choisir } from "../cylindre_themes";

export interface CommandeAide { texte: string; cat: string; sous: string }

const PAR_CATEGORIE: Record<string, string[]> = {
  "MUSIQUE": [
    "Lance Spotify", "Mets de la musique", "Joue du Daft Punk", "Pause", "Reprends la musique", "Morceau suivant", "Morceau précédent",
    "Monte le volume de Spotify", "Ouvre Deezer", "Mets de la musique sur Deezer", "Lance ma playlist Deezer", "Recherche Stromae sur Deezer", 
    "Mets de la musique sur YouTube", "Montre la musique", "Cache la musique",
    "Passe ta voix sur le HomePod", "Repasse sur le casque", "Règle le volume du HomePod à 30", "Pause le HomePod", "Musique suivante sur le HomePod", "C'est quoi cette musique ?",
    "Reconnais cette chanson", "Qui chante ça ?", "Mets mon flow Deezer", "Mets l'album Discovery sur Deezer", "Joue Stromae sur Spotify", "Baisse le volume de Spotify", "Ma musique personnalisée", "Utilise le HomePod", "Reprends le HomePod", "Musique précédente sur le HomePod",
  ],
  "TÉLÉ": [
    "Allume la télé", "Éteins la télé", "Lance Netflix sur la télé", "Lance YouTube sur la télé", "Lance Disney+ sur la télé", "Mets Squeezie sur YouTube sur la télé",
    "Pause la télé", "Reprends la télé", "Monte le son de la télé", "Baisse un peu le son de la télé", "Retour à l'accueil de la télé",
    "Lance Prime Video sur la télé", "Lance Crunchyroll sur la télé", "Lance Twitch sur la télé", "Lance Apple TV sur la télé", "Stop la télé", "Quitte l'application sur la télé", "Monte un peu le son de la télé", "Baisse beaucoup le son de la télé",
  ],
  "JEUX": [
    "Lance Portal sur Steam", "Mes jeux Steam", "Ouvre ma bibliothèque Steam", "On joue à Rocket League", "Ouvre Steam", "Mode gaming",
    "Ouvre la boutique Steam", "Ouvre les téléchargements Steam", "Ouvre Origin", "Ouvre EA App", "On joue !",
  ],
  "MAISON": [
    "Allume la lumière du salon", "Éteins la lumière de la chambre", "Mets la lumière en bleu", "Règle la luminosité à 50 %",
    "Allume la prise du bureau", "Éteins la prise du sapin", "Quelle est la température dans le salon ?", "Quel est le taux d'humidité dans le bureau ?",
    "Règle le thermostat à 20 degrés", "Active la scène cinéma", "Verrouille la porte", "Déverrouille la porte",
    "Active la simulation de présence", "Lance le nettoyage", "Aspire la maison", "Arrête l'aspirateur", "Retour à la base",
    "Quelle est la puissance consommée à la maison ?", "Combien ai-je consommé d'énergie ce mois-ci ?", "Quelle est la batterie de mon téléphone ?",
    "Quand a eu lieu le dernier ramassage des œufs ?", "Ferme le panneau température",
    "Mets la lumière en rouge", "Allume la lumière de la cuisine", "Éteins la lumière du bureau", "Quelle est la température dans le bureau ?", "Active l'alarme", "Désactive l'alarme",
  ],
  "MÉTÉO": [
    "Quel temps fait-il ?", "Montre-moi la météo", "Quelle est la météo de demain ?", "Quelle est la météo de la semaine ?", "Va-t-il pleuvoir demain ?",
    "Faut-il un parapluie ?", "Quelle température fait-il dehors ?", "Cache la météo", "Ferme la météo",
  ],
  "ALARMES": [
    "Mets un minuteur de 10 minutes", "Annule le minuteur", "Combien de temps reste-t-il ?",
    "Combien de minuteurs sont actifs ?", "Rappelle-moi d'appeler Léo à 18 heures", "Réveille-moi à 7 heures", "Liste mes alarmes",
    "Annule l'alarme de 7 heures", "Annule toutes les alarmes",
    "Ajoute 5 minutes au minuteur", "Retire 2 minutes au minuteur", "Rappelle-moi de sortir le linge dans une heure", "Tous les jours à 8 heures, donne-moi la météo", "Surveille les actualités de l'IA toutes les 2 heures",
  ],
  "AGENDA": [
    "Mes trois priorités", "Revue de la semaine",
    "Montre mon agenda", "Quels sont mes prochains rendez-vous ?", "Quels sont mes événements ?", "Crée un événement dentiste demain à 14 heures",
    "Modifie l'événement dentiste", "Supprime l'événement dentiste", "Montre le calendrier", "Cache le calendrier",
    "Ajoute une tâche dans mes tâches : appeler Léo", "Liste mes tâches Google Tasks", "Valide la tâche appeler Léo", "Supprime la tâche appeler Léo",
    "Ajoute une tâche : acheter du pain", "Mes tâches", "Efface mes tâches", "Qui a son anniversaire aujourd'hui ?", "Ma journée",
    "Mon briefing du matin", "Mon programme du jour", "Qu'est-ce que j'ai aujourd'hui ?", "Mon agenda cette semaine",
  ],
  "MAIL": [
    "Lis mes nouveaux emails", "Lis le détail du dernier email", "Envoie un email à Léo au sujet de la réunion", "Réponds au dernier email",
    "Archive le dernier email", "Supprime le dernier email", "Où en sont mes colis et factures ?",
    "Lis mes mails", "Lis mes derniers emails", "Lis la pièce jointe",
  ],
  "DOCUMENTS": [
    "Crée un Google Doc intitulé Réunion", "Écris dans mon Google Doc", "Lis le contenu de mon Google Doc", "Crée un Google Sheet intitulé Budget",
    "Ajoute une ligne dans mon Google Sheet", "Lis les données de mon Google Sheet de A1 à C10", "Ouvre mon Google Drive", "Cherche sur mon Drive le CV",
    "Téléverse un fichier sur mon Drive", "Partage le document Budget avec Léo", "Crée un dossier sur mon Drive",
    "Crée une présentation PowerPoint sur le climat", "Rédige un rapport Word sur la sécurité", "Crée un tableau Excel des dépenses", "Génère un PDF sur les volcans",
    "Fusionne les PDF de mon bureau", "Analyse le fichier notes",
    "Traduis ce que j'ai copié", "Dicte : bonjour à tous", "Pourquoi ça a planté ?",
    "Retrouve la facture du plombier", "Que dit mon contrat sur la résiliation ?", "Ouvre le deuxième", "Arrête la recherche", "Fais-moi un rapport sur les volcans", "Démarre la réunion", "Arrête la réunion", "Résume la réunion", "Mets les actions dans mes tâches", "Résume le presse-papiers", "Corrige la panne",
  ],
  "SYSTÈME": [
    "Qu'est-ce qui prend de la place dans mes téléchargements ?",
    "Niveau de la batterie", "Utilisation du processeur", "Utilisation de la RAM", "Depuis combien de temps le PC est allumé ?",
    "Monte le volume", "Baisse le volume", "Coupe le son", "Volume à 50 %", "Remets le son", "Prends une capture d'écran", "Vide la corbeille",
    "Éteins le PC dans 5 minutes", "Redémarre le PC", "Mets le PC en veille", "Verrouille le PC", "Annule l'arrêt",
    "Ouvre mon Bureau", "Ouvre mes Documents", "Ouvre mes Téléchargements", "Ouvre mes Images", "Ouvre le dossier Projets", "Ouvre le fichier notes",
    "Range mes dossiers", "Trie complet", "Crée le dossier Projets",
    "Renomme ancien en nouveau", "Déplace photo vers Images",
    "Ouvre la calculatrice", "Ouvre Notepad", "Ouvre Paint", "Ouvre le gestionnaire de tâches", "Ferme Chrome", "Mode boulot",
    "Lance l'autopilote OS : ouvre le bloc-notes",
    "Agent PC : range mes téléchargements", "Arrête l'agent", "Où en est l'agent ?",
    "Fais une sauvegarde", "Restaure la sauvegarde d'hier", "Liste mes sauvegardes", "Trie mes fichiers par type", "Annule la dernière modification", "Non, fais-le autrement", "Reprends la tâche",
  ],
  "LOGICIELS": [
    "Mets à jour mes logiciels", "Lance les mises à jour", "Lance winget", "Ouvre le désinstallateur", "Désinstalle un logiciel",
    "Ouvre winget",
  ],
  "SÉCURITÉ": [
    "Analyse mon PC", "Lance le scan antivirus", "Active la protection en temps réel", "Désactive la protection antivirus",
    "Qu'est-ce que tu as fait hier ?", "Mes appareils appairés", "Montre les connexions réseau",
    "Scanne mon ordinateur", "Sécurité live", "Ouvre le coffre-fort", "Qu'as-tu fait cette semaine ?", "Appaire un téléphone", "Active l'accès téléphone", "Désactive l'accès téléphone",
  ],
  "INTERNET": [
    "Recherche approfondie sur l'intelligence artificielle", "Ouvre Chrome", "Ouvre Firefox", "Ouvre YouTube et recherche Stromae",
    "Ouvre Amazon, cherche un clavier et clique sur le premier article", "Cherche un hôtel avec spa à Annecy sur Booking",
    "Va sur Leboncoin et cherche une PS5", "Cherche les vols Paris-Barcelone sur Kayak", "Ferme le navigateur", "Stop l'autopilote",
    "Mets la vidéo en pause", "Reprends la vidéo", "Coupe le son de la vidéo", "Quels sont mes onglets ?", "Va sur l'onglet YouTube", "Ferme cet onglet",
    "Résume cette page", "Combien d'abonnés sur TikTok ?",
    "Agent web : cherche les horaires de la SNCF",
  ],
  "IMAGES": [
    "Génère une image d'un coucher de soleil", "Dessine-moi une voiture de sport", "Montre-moi des images de chats", "Cherche des photos de Paris",
    "Modifie une image de mon PC", "Retouche une photo",
  ],
  "CRÉATION": [
    "Crée la compétence météo pour dire la météo", "Liste mes compétences", "Supprime la compétence météo", "Exécute la compétence météo",
    "Mes skills", "Autorise le skill espace disque", "Lance le skill espace disque",
    "Crée un site web de portfolio", "Crée une application de notes", "Lance l'essaim", "Crée un plugin pour Notion",
    "Crée-moi un outil qui compte les mots", "Studio : un script qui renomme mes photos", "Modifie le projet compteur : ajoute une option", "Liste mes projets",
    "Reviens à la version précédente", "Mets ça dans mes compétences", "Arrête le projet",
    "Demande à GitHub de lister mes dépôts", "Supprime le projet compteur",
    "Modélise-moi un support de téléphone", "Fais-moi une boîte en 3D", "Scanne cet objet", "Modifie la pièce : ajoute un trou",
    "Reviens à la version 2", "Mets la cote 2 à 30", "Exporte la pièce", "Ouvre l'atelier", "Ferme l'atelier", "Arrête l'atelier",
    "Modélise-moi un engrenage", "Importe le fichier support.stl", "Est-ce que la pièce est imprimable ?", "Donne-moi les dimensions de la pièce", "Coupe la pièce",
    "Enlève la coupe", "Fais-moi comme le boîtier d'hier mais plus grand",
    "Exporte la pièce en 3MF", "Modélise cet objet à partir d'une photo",
    "Crée une vidéo d'un chat astronaute", "Modifie la vidéo : il neige", "Ferme la vidéo",
  ],
  "DISCORD": [
    "Envoie salut à tous dans le salon annonces", "Écris à Léo sur Discord que je suis en retard", "Appelle Léo sur WhatsApp",
    "Ouvre Discord", "Ouvre WhatsApp",
  ],
  "MÉMOIRE": [
    "Importe mon historique de conversations",
    "Souviens-toi que j'aime le café", "Oublie mon adresse", "Qu'est-ce que tu sais sur moi ?", "Liste ma mémoire", "Cherche dans mes souvenirs l'anniversaire",
    "Cherche dans mon cortex les vacances", "Lis ce souvenir", "Note ça : acheter des piles", "Lis mes notes", "Efface mes notes",
    "Que sais-tu sur Léo ?", "Oublie tout ce que tu sais sur Léo", "Pourquoi tu m'as dit ça ?", "Corrige : Léo habite à Lyon", "Montre ma mémoire",
    "Arrête d'apprendre depuis les mails", "Reprends l'apprentissage",
    "Qu'est-ce que tu apprends ?", "Affiche la mémoire vivante",
  ],
  "CUISINE": [
    "Recette de la ratatouille", "Recette de crêpes pour 6 personnes", "Ajoute du lait à ma liste de courses", "Affiche ma liste de courses",
    "Vide la liste de courses", "Ferme la recette",
  ],
  "JEUX ET 3D": [
    "Affiche l'explorateur spatial", "Affiche ma maison en 3D", "Ouvre le cortex", "Affiche le radar réseau", "Ferme la vue 3D",
    "On joue aux échecs", "Lance la partie avec les blancs niveau moyen", "Recommence la partie", "Quitte les échecs",
    "Affiche la Terre", "Montre-moi Tokyo", "Où suis-je ?", "Trace un itinéraire de Paris à Lyon", "Ferme le globe",
    "Trouve-moi un parking ouvert à Saint-Étienne", "Active la vue de Dieu", "Mets à jour la vue de Dieu", "Ferme la vue de Dieu", "Active le mode AR", "Active le miroir AR",
    "Ferme le cortex", "Ferme le radar", "Ferme l'explorateur spatial", "Affiche la carte 3D", "Zoome", "Dézoome", "Affiche ma position", "Active les parkings", "Désactive les parkings", "Où me garer près de la gare de Nantes ?", "Désactive le mode AR", "Désactive le miroir AR",
  ],
  "JARVIS": [
    "Quand tu entends diseur, comprends Deezer", "Tes statistiques", "Vérifie ton journal", "Réactive les cartes", "Annule la dernière action",
    "Ouvre les paramètres", "Ferme les paramètres", "Active les sous-titres", "Désactive les sous-titres", "Active le clavier", "Ferme le clavier",
    "Prends la voix d'homme", "Prends la voix de femme", "Silence", "Tais-toi",
    "Active le mode local", "Repasse en mode hybride", "Liste tes commandes",
    "Mes quotas", "Combien j'ai dépensé en IA ?", "Mes habitudes", "Transforme l'habitude 2 en routine", "Répète", "Passe en anglais",
    "Désactive le mode local", "Passe en français", "Switch to English", "Teste les voix", "Voix de lecture féminine", "Voix des alertes masculine", "Réinitialise les voix", "Active la conversation continue", "C'est tout", "Mes macros", "Teste à blanc mode cinéma", "Qu'as-tu remarqué ?", "Combien de requêtes Groq ?", "Combien coûte Gemini aujourd'hui ?", "Budget IA", "Redis-le", "Ouvre la config",
  ],
  "ASSISTANT": [
    "Surveille le sujet voiture autonome", "Qu'est-ce que tu surveilles ?", "Lance un Pomodoro", "Ajoute une carte : capitale du Pérou = Lima", "Interroge-moi", "Lis mes notifications", "Préviens-moi si Léo écrit", "Réponds à Léo sur WhatsApp : j'arrive",
    "Quelle heure est-il ?", "On est quel jour ?", "Quelle date sommes-nous ?", "C'est quel mois ?", "On est en quelle année ?", "J'ai quel âge ?",
    "Quelle heure est-il à Tokyo ?", "Quelle est la capitale du Japon ?", "Quelle est la monnaie du Japon ?",
    "Raconte-moi une blague", "Donne-moi une citation", "Qui es-tu ?", "Qui est ton créateur ?", "Bonjour", "Traduis bonjour en anglais",
    "Lance une pièce", "Lance un dé", "Épelle bonjour",
    "Combien de jours avant Noël ?", "Analyse mon écran", "Explique cette erreur", "Aide-moi", "Regarde mon écran", "Lance la caméra", "Regarde-moi",
    "Clique sur le bouton Valider", "Tape le texte bonjour",
    "Pile ou face", "Jette le dé", "Génère un nombre aléatoire entre 1 et 100", "Génère un mot de passe de 16 caractères", "Combien de jours avant le Nouvel An ?", "Comment dit-on merci en anglais ?", "Fais-moi de l'humour", "Inspire-moi", "Qui t'a fait ?", "Salut", "Ça va ?", "Quel est ton nom ?", "Montre-moi comment changer le fond d'écran", "Suivant", 
  ],
};

const sansAccent = (t: string): string => t.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[’]/g, "'");

let index: CommandeAide[] | null = null;

/** Toutes les commandes de l'aide avec leur catégorie (nom de CATEGORIES) et leur sous-catégorie. */
export function commandesAide(): CommandeAide[] {
  if (index) return index;
  index = Object.entries(PAR_CATEGORIE).flatMap(([cat, phrases]) => phrases.map((texte) => {
    const [c, s] = choisir(sansAccent(texte));
    return { texte, cat, sous: CATEGORIES[c].nom === cat ? CATEGORIES[c].sous[s].nom : "" };
  }));
  return index;
}
