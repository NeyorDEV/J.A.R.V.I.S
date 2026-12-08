"""Doublures de l'agent PC : un faux bureau en mémoire. Aucune méthode ne touche au vrai PC."""
import os

from module.agent_pc_systeme import Systeme


class FauxSysteme(Systeme):
    def __init__(self, fichiers=None, dossiers=(), fenetres=(), processus=(), applis=("bloc-notes", "chrome")):
        self.fichiers = dict(fichiers or {})   # chemin -> contenu
        self.dossiers = set(dossiers)
        self.corbeille_contenu = {}            # ce que « mettre à la corbeille » a retiré (récupérable)
        self._fenetres = list(fenetres)
        self._processus = list(processus)
        self.applis = set(applis)
        self.ouvertes = []
        self.fermees = []
        self.presse = ""
        self.commandes = []
        for c in self.fichiers:
            self.dossiers.add(os.path.dirname(c))

    def _existe(self, chemin):
        return chemin in self.fichiers or chemin in self.dossiers

    def lister(self, chemin):
        if chemin not in self.dossiers:
            raise FileNotFoundError(chemin)
        sortie = [{"nom": os.path.basename(c), "dossier": False, "taille": len(t)} for c, t in self.fichiers.items() if os.path.dirname(c) == chemin]
        sortie += [{"nom": os.path.basename(d), "dossier": True, "taille": 0} for d in self.dossiers if os.path.dirname(d) == chemin and d != chemin]
        return sorted(sortie, key=lambda e: e["nom"])[:200]

    def chercher(self, racine, motif, maximum=50):
        m = motif.lower().replace("*", "")
        return sorted(c for c in self.fichiers if c.startswith(racine) and m in os.path.basename(c).lower())[:maximum]

    def lire(self, chemin, max_car=8000):
        if chemin not in self.fichiers:
            raise FileNotFoundError(chemin)
        return self.fichiers[chemin][:max_car]

    def creer_dossier(self, chemin):
        self.dossiers.add(chemin)

    def deplacer(self, src, dst):
        if src not in self.fichiers:
            raise FileNotFoundError(src)
        cible = os.path.join(dst, os.path.basename(src)) if dst in self.dossiers else dst
        self.fichiers[cible] = self.fichiers.pop(src)
        self.dossiers.add(os.path.dirname(cible))

    def copier(self, src, dst):
        if src not in self.fichiers:
            raise FileNotFoundError(src)
        cible = os.path.join(dst, os.path.basename(src)) if dst in self.dossiers else dst
        self.fichiers[cible] = self.fichiers[src]

    def renommer(self, chemin, nouveau_nom):
        if chemin not in self.fichiers:
            raise FileNotFoundError(chemin)
        self.fichiers[os.path.join(os.path.dirname(chemin), nouveau_nom)] = self.fichiers.pop(chemin)

    def corbeille(self, chemin):
        if chemin not in self.fichiers:
            raise FileNotFoundError(chemin)
        self.corbeille_contenu[chemin] = self.fichiers.pop(chemin)

    def ecrire(self, chemin, texte):
        self.fichiers[chemin] = texte
        self.dossiers.add(os.path.dirname(chemin))

    def fenetres(self):
        return list(self._fenetres)

    def processus(self):
        return list(self._processus)

    def activer(self, titre):
        for f in self._fenetres:
            f["premier_plan"] = titre.lower() in f["titre"].lower()
        return any(f["premier_plan"] for f in self._fenetres)

    def ouvrir(self, nom):
        if nom.lower() in self.applis:
            self.ouvertes.append(nom)
            return True
        return False

    def fermer(self, nom):
        if nom.lower() in self.applis:
            self.fermees.append(nom)
            return True
        return False

    def presse_papiers_lire(self):
        return self.presse

    def presse_papiers_ecrire(self, texte):
        self.presse = texte

    def powershell(self, cmd, delai_s=60, arret=lambda: False):
        self.commandes.append(cmd)
        self.delai = delai_s
        return f"[faux] {cmd}"[:8000]

    def info(self):
        return {"systeme": "Windows (faux)", "memoire_go": 16, "disques": [{"lecteur": "C:", "libre_go": 100}]}


# ── faux UI Automation ──
from module.agent_pc_uia import UIA, FenetreJarvis, FenetreProtegee  # noqa: E402


class FauxUIA(UIA):
    """`fenetres` : titre -> liste d'éléments {"nom", "role", "secret"?, "valeur"?}. `actions` : nom du bouton -> fonction appelée au clic."""

    def __init__(self, fenetres, actions=None, protegees=()):
        self.fenetres, self.actions, self.protegees = fenetres, actions or {}, set(protegees)
        self.clics, self.saisies, self.touches = [], [], []
        self._refs = {}
        self._titre = ""

    def lire_fenetre(self, titre=None, max_elements=120):
        cle = next((t for t in self.fenetres if titre is None or titre.lower() in t.lower()), None)
        if cle is None:
            raise LookupError(f"aucune fenêtre « {titre} »")
        if "jarvis" in cle.lower().replace(".", ""):
            raise FenetreJarvis(cle)
        if cle in self.protegees:
            raise FenetreProtegee(cle)
        self._titre = cle
        self._refs = {i + 1: e for i, e in enumerate(self.fenetres[cle][:max_elements])}
        return {"titre": cle, "rect": (0, 0, 800, 600),
                "elements": {r: {"nom": e["nom"], "role": e.get("role", "bouton"), "rect": (0, 0, 10, 10), "secret": bool(e.get("secret")), "valeur": "" if e.get("secret") else e.get("valeur", "")}
                             for r, e in self._refs.items()}}

    def element(self, ref):
        e = self._refs.get(ref)
        return None if e is None else {"nom": e["nom"], "role": e.get("role", "bouton"), "secret": bool(e.get("secret")), "valeur": e.get("valeur", ""), "rect": e.get("rect", (0, 0, 10, 10))}

    def cliquer(self, ref):
        e = self._refs.get(ref)
        if e is None:
            return f"Aucun élément n°{ref} : relis la fenêtre."
        self.clics.append(e["nom"])
        if e["nom"] in self.actions:
            self.actions[e["nom"]](self)
        return f"Cliqué sur « {e['nom']} »."

    def saisir(self, ref, texte, valider=False):
        e = self._refs.get(ref)
        if e is None:
            return f"Aucun élément n°{ref} : relis la fenêtre."
        e["valeur"] = texte
        self.saisies.append((e["nom"], texte))
        return f"Champ « {e['nom']} » rempli."

    def choisir(self, ref, option):
        return f"Option « {option} » choisie."

    def defiler(self, sens):
        return f"Défilé vers le {sens}."

    def touche(self, combinaison):
        self.touches.append(combinaison)
        return f"Touche {combinaison} envoyée."


# ── fausse vision ──
from module.agent_pc_vision import Vision, convertir  # noqa: E402


class FauxVision(Vision):
    """Capture de convention (b"IMAGE") d'une fenêtre à (100, 120, 800, 600) vue en 1000 x 750 (échelle 1,25) ; les clics sont notés, jamais faits."""

    def __init__(self, region=(100, 120, 800, 600), taille=(1000, 750)):
        self.region, self.taille = region, taille
        self.captures, self.clics = 0, []

    def capturer(self, titre=""):
        from module.ecran_contexte import fenetre_sensible
        if titre and fenetre_sensible(titre):
            return None
        self.captures += 1
        return b"IMAGE"

    def cliquer_xy(self, x, y):
        sx, sy = convertir(x, y, self.region, self.taille)
        self.clics.append((sx, sy))
        return f"Cliqué en ({sx}, {sy})."


# ── faux modèle (joue le rôle de Gemini) ──
from types import SimpleNamespace  # noqa: E402

from google.genai import types  # noqa: E402


class FauxModele:
    """`scenario` : liste d'étapes, ou fonction(n, contenus) -> étape. Une étape est (outil, args) ou un texte (réponse sans outil).
    Un appel sans outils (« conclure ») reçoit `conclusion`."""

    def __init__(self, scenario, conclusion="Voici ce que j'ai fait."):
        self.scenario, self.conclusion = scenario, conclusion
        self.appels = 0
        self.contenus = []   # contenus reçus à chaque appel
        self.aio = SimpleNamespace(models=SimpleNamespace(generate_content=self._generer))

    async def _generer(self, model, contents, config):
        self.contenus.append(contents)
        if not getattr(config, "tools", None):   # conclure : pas d'outils
            return SimpleNamespace(candidates=[SimpleNamespace(content=types.Content(role="model", parts=[types.Part(text=self.conclusion)]))], text=self.conclusion,
                                   usage_metadata=SimpleNamespace(prompt_token_count=10))
        n = self.appels
        self.appels += 1
        etape = self.scenario(n, contents) if callable(self.scenario) else self.scenario[min(n, len(self.scenario) - 1)]
        if isinstance(etape, str):
            contenu = types.Content(role="model", parts=[types.Part(text=etape)])
            return SimpleNamespace(candidates=[SimpleNamespace(content=contenu)], text=etape, usage_metadata=SimpleNamespace(prompt_token_count=10))
        nom, args = etape
        contenu = types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name=nom, args=args))])
        return SimpleNamespace(candidates=[SimpleNamespace(content=contenu)], text="", usage_metadata=SimpleNamespace(prompt_token_count=10))

    def dernier_resultat(self) -> str:
        """Texte du dernier résultat d'outil que le modèle a reçu (pour vérifier ce qu'il a vu)."""
        for c in reversed(self.contenus[-1]):
            for p in c.parts or []:
                fr = getattr(p, "function_response", None)
                if fr:
                    return str(fr.response.get("resultat", ""))
        return ""
