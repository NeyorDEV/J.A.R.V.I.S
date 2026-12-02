"""Doublures du studio : aucun conteneur, aucun Docker."""
from module.studio_execution import Resultat


class FauxExecuteur:
    """Même interface que ExecuteurDocker. `resultats` : liste de Resultat rendus dans l'ordre (le dernier se répète)."""

    def __init__(self, resultats=None):
        self.resultats = list(resultats or [Resultat(0, "", 0.1, False)])
        self.appels = []          # (dossier, commande, reseau)
        self.serveurs = []        # (dossier, commande, port)
        self.arretes = 0

    def executer(self, dossier_projet, commande, reseau=False, delai=120):
        self.appels.append((dossier_projet, commande, reseau))
        n = len(self.appels) - 1
        return self.resultats[min(n, len(self.resultats) - 1)]

    def lancer_serveur(self, dossier_projet, commande, port):
        self.serveurs.append((dossier_projet, commande, port))
        return "jarvis-studio-faux"

    def arreter_tout(self):
        self.arretes += 1


DESIGN_MD = "# Design\n\n## Couleurs\n- Encre #1b2a41\n- Lagon #0f766e\n- Sable #e8e2d0\n- Corail #e4572e\n\n## Typographie\nSerif pour les titres, sans pour le texte.\n\n## Mise en page\nTitre à gauche, texte en colonne étroite.\n\n## Principes\nUn seul élément marquant : le premier écran.\n\n## Hypothèses\nSite vitrine pour des lecteurs locaux ; à fournir : logo et photos.\n"


def ecrire_site_complet(dossier):
    """Écrit dans `dossier` un petit site qui passe `verifier_site` (index, mentions légales, 404, css animé, favicon)."""
    import os

    def page(titre, pied=""):
        return (f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{titre}</title><meta name="viewport" content="width=device-width">'
                f'<meta name="description" content="{titre}"><meta property="og:title" content="{titre}"><meta property="og:description" content="{titre}"><link rel="stylesheet" href="style.css"><link rel="icon" href="favicon.svg"></head>'
                f"<body><h1>{titre}</h1><p>Bienvenue sur le site du club.</p>{pied}</body></html>")
    fichiers = {"index.html": page("Club", '<footer><a href="mentions-legales.html">Mentions légales</a></footer>'), "mentions-legales.html": page("Mentions légales"),
                "404.html": page("Page introuvable"), "style.css": ":root{--encre:#1b2a41}a{transition:color .2s}@media (prefers-reduced-motion: reduce){a{transition:none}}", "DESIGN.md": DESIGN_MD,
                "favicon.svg": "<svg xmlns='http://www.w3.org/2000/svg'/>", "sitemap.xml": "<urlset/>", "robots.txt": "Sitemap: sitemap.xml"}
    for nom, contenu in fichiers.items():
        with open(os.path.join(dossier, nom), "w", encoding="utf-8") as f:
            f.write(contenu)
