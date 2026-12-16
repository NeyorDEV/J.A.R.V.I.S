/**
 * Thèmes du cylindre : 21 catégories, chacune avec ses sous-catégories. La roue de recherche parcourt d'abord les
 * catégories puis les sous-catégories de celle qui est choisie. Le choix se fait ici d'après les mots de la phrase
 * (texte déjà sans accent, en minuscules) : il ne reflète pas le module réellement exécuté par le backend.
 * Chaque catégorie a des mots forts (`mots`, 2 points) et des mots faibles (`faibles`, 1 point : « salon », « cuisine »,
 * « ouvre », « code »… trop ambigus seuls) : la catégorie qui totalise le plus de points gagne.
 */

export interface Sous { nom: string; mots: RegExp }
export interface Categorie { nom: string; icone: string; mots: RegExp; faibles?: RegExp; sous: Sous[] }

const r = (motifs: string): RegExp => new RegExp(`\\b(${motifs})s?\\b`);
const s = (nom: string, motifs = "$^"): Sous => ({ nom, mots: r(motifs) });

export const CATEGORIES: Categorie[] = [
  { nom: "MUSIQUE", mots: r("musique|spotify|deezer|chanson|morceau|playlist|album|artiste|pause|suivant|precedent|joue|mets du|mets de la|mets des|mets moi du|mets moi de la|daft punk|flow|shazam|cette musique|ce morceau|ce titre|quelle est cette chanson"), faibles: r("volume|son"),
    icone: "M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0a3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0a3 3 0 0 1 6 0z",
    sous: [s("Deezer", "deezer"), s("Flow", "flow"), s("Spotify", "spotify"), s("Playlists", "playlist"), s("Albums", "album"), s("Artistes", "artiste|chante"),
      s("Volume", "volume|son|fort"), s("Pause", "pause|stop"), s("Titre suivant", "suivant|passe"), s("Titre précédent", "precedent|retour"), s("Identifier", "shazam|cette musique|ce morceau|ce titre|cette chanson|identifie")] },
  { nom: "TÉLÉ", mots: r("tele|television|tv|chaine|netflix|youtube"),
    icone: "M2 7h20v13H2zM17 2l-5 5-5-5",
    sous: [s("Allumer", "allume|allumer"), s("Éteindre", "eteins|eteindre"), s("Chaîne", "chaine"), s("Muet", "muet|coupe"), s("Volume", "volume|son"),
      s("Applications", "application|appli"), s("Netflix", "netflix"), s("YouTube", "youtube")] },
  { nom: "JEUX", mots: r("steam|jeu|jeux|jouer|bibliotheque de jeux|mode gaming|on joue|joue a|joue au|rocket league|minecraft|fortnite|valorant|brawlhalla|league of legends"),
    icone: "M6 11h4M8 9v4M15 12h.01M18 10h.01M17.32 5H6.68a4 4 0 0 0-3.98 3.59C2.6 9.42 2 14.46 2 16a3 3 0 0 0 3 3c1 0 1.5-.5 2-1l1.41-1.41A2 2 0 0 1 9.83 16h4.34a2 2 0 0 1 1.41.59L17 18c.5.5 1 1 2 1a3 3 0 0 0 3-3c0-1.55-.6-6.58-.68-7.26A4 4 0 0 0 17.32 5z",
    sous: [s("Steam", "steam"), s("Bibliothèque", "bibliotheque"), s("Boutique", "boutique|magasin"), s("Lancer un jeu", "lance|lancer|jouer"), s("Téléchargements", "telechargement|telecharge"), s("Mode gaming", "mode gaming|on joue")] },
  { nom: "MAISON", mots: r("lumiere|lumieres|domotique|prise|prises|chauffage|radiateur|thermostat|capteur|capteurs"),
    icone: "M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM9 22V12h6v10",
    sous: [s("Lumières", "lumiere|lumieres|eclairage"), s("Prises", "prise|prises"), s("Chauffage", "chauffage|radiateur|thermostat"), s("Capteurs", "capteur|capteurs")] },
  { nom: "MÉTÉO", mots: r("meteo|temperature|pluie|soleil|temps|neige|orage|parapluie|pleuvoir|pleut|vent|brouillard|canicule|previsions|fait il chaud|fait il froid|fait il beau"),
    icone: "M12 2v2M4.93 4.93l1.41 1.41M20 12h2M19.07 4.93l-1.41 1.41M15.95 12.65a4 4 0 0 0-5.93-4.13M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6z",
    sous: [s("Aujourd'hui", "aujourd|maintenant"), s("Demain", "demain"), s("Semaine", "semaine|jours"), s("Température", "temperature|degres|chaud|froid"), s("Pluie", "pluie|pleuvoir|pleut|parapluie|neige|orage")] },
  { nom: "ALARMES", mots: r("pomodoro|alarme|alarmes|minuteur|reveil|reveille|rappel|rappelle|timer|chrono|chronometre|compte a rebours|sonnerie"),
    icone: "M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0",
    sous: [s("Minuteur", "minuteur|timer"), s("Annuler", "annule|supprime|arrete"), s("Liste", "liste|mes alarmes"), s("Alarme", "alarme|reveil|reveille"), s("Rappel", "rappel|rappelle"), s("Pomodoro", "pomodoro")] },
  { nom: "AGENDA", mots: r("priorites|priorite|agenda|calendrier|evenement|ma journee|mon planning|planning|briefing|programme du jour|prochain rendez-vous|prochain rdv"), faibles: r("rendez-vous|rdv|reunion"),
    icone: "M8 2v4M16 2v4M3 6h18v15H3zM3 11h18",
    sous: [s("Calendrier", "calendrier|agenda"), s("Prochain RDV", "prochain"), s("Ajouter", "ajoute|cree|planifie"), s("Aujourd'hui", "aujourd|priorites|priorite"), s("Demain", "demain"), s("Cette semaine", "semaine"), s("Modifier", "modifie|deplace"), s("Supprimer", "supprime|annule"), s("Briefing", "ma journee|briefing|programme du jour|planning")] },
  { nom: "MAIL", mots: r("mail|mails|email|emails|gmail|courriel|colis|facture|factures|livraison"),
    icone: "M3 5h18v14H3zM3 6l9 7 9-7",
    sous: [s("Lire", "lis|lire|ouvre"), s("Non lus", "non lus|non lu"), s("Répondre", "reponds|repondre"), s("Envoyer", "envoie|envoyer|ecris"), s("Rechercher", "cherche|recherche"), s("Colis et factures", "colis|facture|factures|livraison|suivi")] },
  { nom: "DOCUMENTS", mots: r("document|documents|pdf|drive|word|excel|rapport|lettre|cv|presentation|powerpoint|diaporama|compte rendu|presse papiers|presse-papiers|dicte|dictee|ce que j ai copie|ce que j'ai copie"),
    icone: "M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h8",
    sous: [s("Créer", "cree|redige|genere"), s("PDF", "pdf"), s("Drive", "drive"), s("Modifier", "modifie"), s("Résumer", "resume"), s("Traduire", "traduis|traduire"), s("Présentation", "presentation|powerpoint|diaporama"), s("Réunion", "reunion|compte rendu"),
      s("Presse-papiers", "presse papiers|presse-papiers|copie|colle"), s("Dictée", "dicte|dictee")] },
  { nom: "SYSTÈME", mots: r("notification|notifications|annule la derniere|annule ca|reviens en arriere|prend de la place|previens moi|volume|veille|arret|redemarre|redemarrer|ordinateur|pc|fichier|fichiers|dossier|corbeille|capture|screenshot|verrouille|quelle heure|quel jour|quelle date|quel mois|quelle annee|batterie|processeur|cpu|ram|memoire vive|autonomie|uptime|disque dur|sauvegarde|mode boulot|mode travail|telechargements"), faibles: r("application|appli|programme|lance|ouvre|ferme"),
    icone: "M2 4h20v13H2zM8 21h8M12 17v4",
    sous: [s("Volume", "volume|son"), s("Veille", "veille"), s("Arrêt", "arret|eteins|eteindre"), s("Redémarrage", "redemarre|redemarrer"), s("Fichiers", "fichier|fichiers|dossier|place"),
      s("Corbeille", "corbeille|vide"), s("Capture d'écran", "capture|screenshot"), s("Verrouiller", "verrouille|bloque"), s("Applications", "application|appli|programme|lance|ouvre|ferme|mode boulot|mode travail|mode cinema"),
      s("Heure et date", "heure|quel jour|quelle date|quel mois|quelle annee|date"), s("État du PC", "batterie|processeur|cpu|ram|memoire vive|autonomie|uptime|disque dur|charge"), s("Sauvegarde", "sauvegarde|restaure|restauration"), s("Notifications", "notification|notifications|previens moi"), s("Annuler", "annule|reviens en arriere")] },
  { nom: "LOGICIELS", mots: r("installe|installer|desinstalle|desinstaller|winget|mise a jour|mises a jour|met a jour|mets a jour|mettre a jour|logiciel"),
    icone: "M21 8v8l-9 5-9-5V8l9-5zM3.3 7.5 12 12l8.7-4.5M12 22V12",
    sous: [s("Installer", "installe|installer"), s("Mises à jour", "mise a jour|mises a jour|met a jour|mets a jour|mettre a jour|update"), s("Désinstaller", "desinstalle|desinstaller|supprime"), s("Rechercher", "cherche|recherche"), s("Liste installée", "liste|installes"), s("Résidus", "residu|residus|restes")] },
  { nom: "SÉCURITÉ", mots: r("revue de la semaine|revue hebdo|antivirus|virus|scan|analyse|coffre|coffre-fort|mot de passe|reseau|wifi|intrus|journal|securite|qu est ce que tu as fait|ce que tu as fait"),
    icone: "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z",
    sous: [s("Antivirus", "antivirus|virus|scan|analyse"), s("Coffre-fort", "coffre|coffre-fort|mot de passe"), s("Journal", "journal|audit|revue"), s("Appareils", "appareil|appareils|connectes"), s("Réseau", "reseau|wifi|radar")] },
  { nom: "INTERNET", mots: r("surveille|surveiller|tu surveilles|cherche|recherche|actualite|actu|infos|news|navigateur|chrome|firefox|edge|onglet|google|internet|page web|lis la page|resume la page|resume cette page|cette page|cet article|cette erreur|va sur|ouvre le site|doctolib|medecin|dentiste|docteur|creneau|disponibilite|reserve|reserver|reservation|billet|hotel|restaurant|train|vol|panier|commander|comparateur|formulaire|inscription|inscris moi|demarche"), faibles: r("site|web|video|rendez-vous|rdv"),
    icone: "M12 2a10 10 0 1 0 0 20a10 10 0 0 0 0-20zM2 12h20M12 2a15 15 0 0 1 4 10a15 15 0 0 1-4 10a15 15 0 0 1-4-10a15 15 0 0 1 4-10z",
    sous: [s("Recherche", "cherche|recherche|google"), s("Actualités", "actualite|actualites|actu|infos|news"), s("Navigateur", "navigateur|chrome"), s("Onglets", "onglet|onglets"), s("Lire une page", "lis la page|resume la page|resume cette page|cette page|cet article|cette erreur"), s("Page web", "page|site"), s("Agent web", "doctolib|medecin|dentiste|docteur|rendez-vous|rdv|creneau|disponibilite|reserve|reserver|reservation|billet|hotel|restaurant|train|vol|panier|commander|comparateur|formulaire|inscription|inscris moi|demarche"), s("Sujets surveillés", "surveille|surveiller|surveilles")] },
  { nom: "IMAGES", mots: r("image|images|photo|photos|dessin|illustration|dessine|dessine moi|fond d ecran|logo"),
    icone: "M3 3h18v18H3zM8.5 10a1.5 1.5 0 1 0 0-3a1.5 1.5 0 0 0 0 3zM21 15l-5-5L5 21",
    sous: [s("Générer", "genere|cree|dessine"), s("Rechercher", "cherche|trouve"), s("Modifier", "modifie|retouche"), s("Afficher", "affiche|montre"), s("Fermer", "ferme"), s("Enregistrer", "enregistre|sauvegarde")] },
  { nom: "CRÉATION", mots: r("cree une video|genere une video|modifie la video|ferme la video|nouvelle video|skill|competence|plugin|dev swarm|editeur|site web|application web|developpe|essaim|swarm|github|cree une application|cree une appli|fais moi une application"), faibles: r("code|script|projet"),
    icone: "M16 18l6-6-6-6M8 6l-6 6 6 6",
    sous: [s("Site web", "site|web"), s("Code", "code|script|programme"), s("Skills", "skill|skills"), s("Compétences", "competence|competences"), s("Plugins", "plugin|plugins"), s("Éditeur", "editeur"), s("Projet", "projet|essaim|swarm|github|application|appli"), s("Vidéo", "video")] },
  { nom: "DISCORD", mots: r("discord|serveur|whatsapp"), faibles: r("salon"),
    icone: "M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2zM8 10h.01M12 10h.01M16 10h.01",
    sous: [s("Salon", "salon"), s("Message privé", "prive|mp|dm"), s("Serveur", "mes serveurs|liste des serveurs|ouvre le serveur|ouvre un serveur|change de serveur|rejoins le serveur|quitte le serveur"), s("WhatsApp", "whatsapp")] },
  { nom: "MÉMOIRE", mots: r("importe mon historique|mes conversations|souviens|memoire|retiens|rappelle-toi|souvenir|oublie|prefere|preferences|historique"),
    icone: "M6 4h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM9 9h6v6H9zM9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3",
    sous: [s("Souvenirs", "souviens|souvenir|souvenirs|retiens"), s("Préférences", "prefere|preferences"), s("Oublier", "oublie"), s("Historique", "historique|conversation")] },
  { nom: "CUISINE", mots: r("recette|ingredient|plat|courses|liste de courses|mes notes|une note|mes taches|une tache|ma liste|mes listes"), faibles: r("cuisine"),
    icone: "M3 2v7a2 2 0 0 0 2 2h4a2 2 0 0 0 2-2V2M7 2v20M21 15V2a5 5 0 0 0-5 5v6a2 2 0 0 0 2 2h3zM21 15v7",
    sous: [s("Recettes", "recette|recettes|plat"), s("Liste de courses", "courses|liste|ajoute"), s("Ingrédients", "ingredient|ingredients"), s("Portions", "portion|portions|personnes"), s("Étapes", "etape|etapes|instructions")] },
  { nom: "JEUX ET 3D", mots: r("echecs|echiquier|explorateur|maison 3d|cortex|radar|globe|terre|carte|3d|mains|geste|vue de dieu|dieu|mode ar|miroir ar|realite augmentee|itineraire|parking|parkings|nouvelle partie|recommence la partie"),
    icone: "M21 16V8l-9-5-9 5v8l9 5zM3.3 7 12 12l8.7-5M12 22V12",
    sous: [s("Échecs", "echecs|echiquier"), s("Explorateur", "explorateur"), s("Maison 3D", "maison|3d"), s("Cortex", "cortex|cerveau"), s("Radar réseau", "radar"), s("Vue de Dieu", "vue de dieu|dieu|god|oeil"), s("Globe", "globe|terre|carte|itineraire|trace|parking|parkings"), s("Gestes", "main|mains|geste|gestes|ar|miroir|realite augmentee")] },
  { nom: "JARVIS", mots: r("statistiques|quand tu entends|reactive les cartes|pour github|ai je une reponse|voix|micro|profil|parametre|parametres|reglage|reglages|config|theme|couleur|aide|mode local|hors ligne|sous-titre|sous-titres|paroles|commandes|macro|macros|habitude|habitudes|routine|routines|passe en anglais|passe en francais|switch to english|change de langue|langue|depense|depenses|quota|consommation|gemini|telephone|appaire|remote control|relais|clavier|acceleration graphique|gpu|hybride|conversation continue|reunion en cours"), faibles: r("reactive les cartes"),
    icone: "M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM19 10v2a7 7 0 0 1-14 0v-2M12 19v3",
    // La roue n'affiche que les 5 premières : Paramètres et Dépenses IA (quotas) en tête, le reste se dit à la voix.
    sous: [s("Paramètres", "parametre|parametres|reglage|reglages|config"), s("Dépenses IA", "depense|depenses|quota|consommation|gemini"), s("Voix", "voix|entends"), s("Commandes", "commandes|que sais tu faire"), s("Aide", "aide"),
      s("Profil vocal", "profil|reconnais"), s("Thème", "theme|couleur"), s("Mode local", "local|hors ligne|offline|hybride"), s("Sous-titres", "sous-titre|sous-titres|paroles"), s("Micro", "micro|ecoute"),
      s("Macros", "macro|macros|quand je dis"), s("Habitudes", "habitude|habitudes|routine|routines"),
      s("Langue", "langue|passe en anglais|passe en francais|switch to english"),
      s("Téléphone", "telephone|appaire|remote control|relais"), s("Affichage", "clavier|acceleration graphique|gpu"), s("Statistiques", "statistiques"), s("Cartes", "cartes")] },
  { nom: "ASSISTANT", mots: r("interroge moi|ajoute une carte|reviser|la reponse est"), faibles: r("ajoute une carte"),
    icone: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z",
    sous: [s("Question libre"), s("Calcul", "calcul|combien font|aleatoire|nombre|pourcentage"), s("Traduction", "traduis|en anglais|en espagnol"), s("Explication", "explique|pourquoi|comment"), s("Conseil", "conseil|recommande"), s("Définition", "definis|veut dire|signifie"), s("Blague", "blague|drole"), s("Révisions", "interroge|carte|reviser|reponse")] },
];

export const DEFAUT = CATEGORIES.length - 1;  // ASSISTANT

// Ordre dans lequel on teste les catégories : du plus spécifique au plus général (indices de CATEGORIES)
const PRIORITE = [16, 18, 14, 10, 1, 15, 7, 6, 13, 8, 5, 17, 4, 2, 0, 3, 11, 9, 12, 19, 20];

const compte = (re: RegExp, texte: string): number => (texte.match(new RegExp(re.source, "g")) ?? []).length;
const points = (cat: Categorie, texte: string): number => Math.min(3, compte(cat.mots, texte)) * 2 + (cat.faibles ? Math.min(2, compte(cat.faibles, texte)) : 0);

/** Catégorie et sous-catégorie qui correspondent à la phrase (texte sans accent, minuscules). */
export function choisir(texte: string): [categorie: number, sous: number] {
  let meilleure = DEFAUT, record = 0;
  for (const i of PRIORITE) {  // à égalité, la première de la liste l'emporte
    const p = points(CATEGORIES[i], texte);
    if (p > record) { record = p; meilleure = i; }
  }
  return [meilleure, choisirSous(meilleure, texte)];
}

/** Mot de la phrase qui désigne la catégorie (null si aucun : module annoncé par le backend sans mot reconnu dans la phrase). */
export function motReconnu(categorie: number, texte: string): string | null {
  const m = texte.match(CATEGORIES[categorie].mots);
  return m ? m[1] ?? m[0] : null;
}

/** Sous-catégorie d'une catégorie donnée pour la phrase : la première est le choix par défaut, une autre ne gagne que
 *  si la phrase la désigne précisément. */
export function choisirSous(categorie: number, texte: string): number {
  const j = CATEGORIES[categorie].sous.findIndex((x, k) => k > 0 && x.mots.test(texte));
  return j < 0 ? 0 : j;
}
