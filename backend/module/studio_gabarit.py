"""studio_gabarit.py — Studio de création : conventions des projets (donnent le prompt), README de départ, fichier de CI GitHub.

Rien ici n'exécute quoi que ce soit : texte et fichiers seulement.
"""
import os

CONVENTIONS = """Conventions de tout projet que tu crées (suis-les, même pour une petite chose) :
- Structure : un point d'entrée clair (`main.py` ou `index.html` ou `package.json`), le code dans des modules courts à une seule responsabilité (jamais un fichier fourre-tout), les tests dans `tests/`, un `README.md` (but, installation, utilisation, tests), un `requirements.txt` ou `package.json` si le projet a des dépendances.
  Script ou outil Python : `main.py` + un paquet `<nom_du_projet>/` pour la logique, `tests/test_*.py`. Site : `index.html`, `css/`, `js/`, `assets/`. Projet Node : `package.json` avec un script `test`.
- Nommage : Python en snake_case (fonctions, variables, fichiers), classes en PascalCase, constantes en MAJUSCULES ; JavaScript en camelCase ; fichiers en minuscules sans espaces ni accents. Des noms explicites, les mêmes mots pour la même chose partout. Textes affichés à l'utilisateur et README en français.
- Qualité : fonctions courtes, pas de code mort ni de copier-coller, erreurs gérées aux entrées (fichiers, réseau, saisie utilisateur), aucune clé ni mot de passe écrit dans le code (variables d'environnement ou fichier d'exemple `.env.example`).
- Tests : tout projet qui contient de la logique (Python, JavaScript) a au moins un test qui échoue si cette logique casse ; tu les lances avec `tester` et tu les corriges jusqu'à ce qu'ils passent. Seul un site de pages statiques peut s'en passer.
- Sites web : un site COMPLET et soigné, jamais une ébauche. Plusieurs sections réelles (en-tête avec navigation, accroche, contenu, pied de page), tout le contenu rédigé en français et crédible (jamais de lorem ipsum, de « à compléter » ni d'exemple). Design cohérent : palette de 2 ou 3 couleurs plus des neutres déclarés en variables CSS, une pile de polices système (pas de police ni d'image hébergée ailleurs : le site marche hors ligne), échelle d'espacements régulière, hiérarchie de titres claire, contrastes lisibles, boutons et cartes soignés. Adapté au mobile d'abord (menu qui se replie), accessible (lang, alt, labels, focus visible). Fonctionnel : tous les liens mènent quelque part, le menu mobile s'ouvre, les formulaires valident et répondent, JavaScript sans erreur.
  Images : aucune image vide ni cassée. Chaque image existe dans `assets/` (obtenue avec `generer_image`, ou dessinée en SVG ou en CSS) ; si tu ne peux pas en produire une, tu n'en mets pas. Méthode : écris le site, lance `apercu` (type site), `verifier_site` et corrige tous les problèmes, lance `essai_site` (vrai navigateur à 1280, 768 et 390 px : erreurs JavaScript, requêtes en échec, images cassées, débordement, contrastes, focus clavier, menu mobile, pages liées) et corrige tout, puis regarde `capture_apercu` à 1280, 768 et 390 de large : ce qui est laid, déséquilibré, coupé ou vide, tu le corriges avant de terminer.
  Démarche de design (avant d'écrire le moindre code) : identifie le sujet du site, son public et sa fonction principale. Écris `DESIGN.md` avec quatre parties : Couleurs (4 à 6 couleurs nommées avec leur valeur hexadécimale), Typographie (les polices et leur rôle), Mise en page (un schéma en quelques lignes, l'alignement du texte), Principes (ce qui rend CE site reconnaissable), Hypothèses (tout ce que la demande ne dit pas et que tu as supposé : sujet, public, but, contenus, ton ; plus la liste de ce que l'utilisateur doit fournir ou valider : logo, vraies photos, textes, informations légales). Tu ne peux pas poser de question : tes hypothèses sont ta façon de cadrer, et elles sont reprises dans ton compte rendu. Relis-le : si une partie ressemble à ce que tu produirais pour n'importe quel site du même genre, change-la et dis pourquoi. Réglages génériques à éviter sauf si la demande l'impose : fond crème avec serif et accent terre cuite (#F4F1EA, #D97757) ; fond noir avec un seul accent vert ou rouge vif ; mise en page de journal à filets fins ; contenu découpé en cartes arrondies identiques avec la même ombre grise et des dégradés en décor ; titre de section précédé d'une étiquette en majuscules espacées ; numérotation 01 / 02 / 03 quand le contenu n'est pas une suite ; textes de liens terminés par une flèche. Dépense ton audace à un seul endroit : un élément marquant (le premier écran), le reste calme et discipliné ; l'ouverture montre ce qui est le plus caractéristique du sujet, pas un grand chiffre avec un dégradé.
  Typographie : une ou deux familles de la pile système ou d'un fichier de police du projet, nettement distinctes si deux ; une échelle de tailles régulière ; lignes de moins de 80 caractères (`max-width` en `ch`), interligne plus généreux pour une serif ; pas de mot isolé mis en couleur ou en italique dans un titre ; majuscules espacées presque jamais.
  Mouvement : parcimonieux. Un seul moment orchestré (le chargement de la page ou une seule révélation) qui attire l'œil ; pas d'apparition en glissé sur chaque section ni de survol animé sur chaque carte. Les transitions qui répondent à un geste (survol et focus d'un bouton, ouverture d'un menu, validation d'un formulaire) sont bienvenues et montrent ce qui change. Toujours une règle `@media (prefers-reduced-motion: reduce)` qui coupe tout.
  Textes : écris pour le visiteur, avec ses mots, pas ceux du système ; verbes actifs ; un bouton dit exactement ce qui se passe (« Envoyer ma demande », pas « Valider ») et garde le même nom partout ; une erreur dit ce qui s'est passé et comment corriger ; un état vide invite à agir ; casse de phrase, aucun remplissage. Chaque texte fait un seul travail. Avant de finir, retire un élément décoratif qui ne sert pas.
  Technique : contraste du texte d'au moins 4,5 pour 1 (3 pour 1 pour les grands titres), focus clavier toujours visible (jamais `outline: none` sans remplacement), menu mobile fonctionnel (bouton avec `aria-expanded`), champs de formulaire avec `required` et `label`, aucun débordement horizontal. Poids : images en .jpg ou .webp de 500 Ko au plus (`generer_image` les redimensionne et les recompresse), `loading="lazy"` sur les images sous le premier écran quand il y en a plus de trois, balises Open Graph (og:title, og:description) dans `index.html`, `sitemap.xml` et `robots.txt`.
  Pages d'un site complet : `index.html`, les pages utiles au sujet (à propos, services ou produits, contact), `mentions-legales.html` (éditeur, directeur de la publication, hébergeur, contact, propriété intellectuelle), `404.html`, un favicon, et dans le pied de page les liens vers les pages légales. Si un formulaire existe : `politique-confidentialite.html` (données collectées, finalité, durée de conservation, droits RGPD, contact) et une case de consentement obligatoire. Si le site vend : `cgv.html` (prix, paiement, livraison, rétractation, médiation). Par défaut aucun traceur ni cookie non essentiel (donc pas de bandeau) ; s'il en faut un, bandeau avec « Accepter » et « Refuser ».
  Informations légales : utilise exactement celles de la demande ; ce que tu ignores (raison sociale, SIRET, adresse, hébergeur, responsable de publication…), n'invente JAMAIS : écris `[À RENSEIGNER : le champ]` (ça ne bloque pas, le studio le signale à l'utilisateur). Ce sont des modèles, pas un avis juridique : dis-le dans ton compte rendu.
- Terminer : `terminer` est refusé tant qu'il n'y a pas de test, ou que les tests n'ont pas passé depuis ta dernière modification (si l'exécution est disponible). `figer_version` lance d'abord un contrôle de syntaxe (force=true pour figer un travail en cours). À la fin, le studio ajoute lui-même un fichier de CI GitHub et fige une version."""


def readme_depart(nom: str, demande: str) -> str:
    ligne = " ".join((demande or "").split())[:300]
    return f"# {nom}\n\n{ligne}\n\n## Utilisation\n\nÀ compléter.\n\n## Tests\n\nÀ compléter.\n"


def creer_gabarit(dossier_projet: str, nom: str, demande: str) -> None:
    """README de départ, s'il n'existe pas (un projet repris garde ses fichiers)."""
    p = os.path.join(dossier_projet, "README.md")
    if not os.path.exists(p):
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(readme_depart(nom, demande))


def ci_yaml(langage: str) -> "str | None":
    """Contenu de .github/workflows/ci.yml pour 'python' ou 'node' ; None sinon. Écrit dans le projet, jamais exécuté ici."""
    if langage == "python":
        return ("name: CI\non: [push, pull_request]\njobs:\n  tests:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
                "      - uses: actions/setup-python@v5\n        with:\n          python-version: \"3.12\"\n"
                "      - run: pip install pytest\n      - run: if [ -f requirements.txt ]; then pip install -r requirements.txt; fi\n"
                "      - run: python -m pytest -q\n")
    if langage == "node":
        return ("name: CI\non: [push, pull_request]\njobs:\n  tests:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
                "      - uses: actions/setup-node@v4\n        with:\n          node-version: 22\n"
                "      - run: npm install\n      - run: npm test\n")
    return None
