"""agent_pc_outils.py — Agent PC : exécute un outil APRÈS classement (agent_pc_regles), autorisation (voix + HUD) et avec journal.

`OutilsPC.executer(nom, args)` rend toujours un texte court pour le modèle : un échec commence par « Refusé », « Erreur », « Impossible » ou « Aucun »
(mêmes préfixes que `_ECHECS` de l'agent web : l'agent voit alors l'écran au lieu de deviner).
"""
import asyncio
import os
import re

from module import agent_pc_regles as regles
from module.agent_pc_systeme import Systeme

OUTILS_ETAGE1 = {"lister_dossier", "chercher_fichiers", "lire_fichier", "info_systeme", "liste_fenetres", "liste_processus", "lire_presse_papiers",
                 "creer_dossier", "deplacer", "copier", "renommer", "mettre_a_la_corbeille", "ecrire_fichier", "ouvrir_appli", "fermer_appli",
                 "activer_fenetre", "ecrire_presse_papiers", "executer_commande", "attendre"}
OUTILS_UIA = {"voir_fenetre", "cliquer", "saisir", "choisir", "defiler", "touche"}
OUTILS_VISION = {"voir_ecran", "cliquer_xy"}
_CLES_CHEMIN = ("chemin", "src", "dst", "racine")
_ECRITURES = {"creer_dossier", "deplacer", "copier", "renommer", "mettre_a_la_corbeille", "ecrire_fichier", "ouvrir_appli", "fermer_appli",
              "ecrire_presse_papiers", "executer_commande"}


def chemin_reel(c: str) -> str:
    """« Documents\\x » -> le vrai dossier Documents (souvent sous OneDrive) ; sinon variables d'environnement et ~ développés."""
    from core.dossiers import dossier_connu
    c = (c or "").strip().strip('"')
    m = re.match(r"^([^\\/]*)[\\/](.*)$", c)
    tete, reste = (m.group(1), m.group(2)) if m else (c, "")
    base = dossier_connu(tete) if tete and ":" not in tete else None
    if base:
        return os.path.join(base, reste) if reste else base
    return os.path.expanduser(os.path.expandvars(c))


class OutilsPC:
    def __init__(self, systeme: Systeme, confirmer, journal, uia=None, vision=None):
        """confirmer : coroutine(question) -> bool ; journal : fonction(evenement, **details) ; uia / vision : étages 2 et 3 (None tant qu'ils ne sont pas branchés)."""
        self.systeme, self._confirmer, self._journal, self.uia, self.vision = systeme, confirmer, journal, uia, vision
        self.fenetre_pilotee = ""   # titre de la fenêtre pilotée ou au premier plan (renseigné par la boucle)
        self.sur_attente = None     # fonction(en_attente: bool, question: str) : prévient le panneau du HUD qu'une autorisation est attendue
        self._image = None          # capture demandée par voir_ecran, donnée au modèle avec la prochaine vue (une seule fois)
        self._ecran_vu = False      # cliquer_xy n'existe qu'après un voir_ecran de la même tâche
        self._clic_vision_fait = False   # le premier clic par vision d'une tâche est toujours soumis à autorisation
        self.titre_vue = None       # None : pas d'arbre UIA dans la vue ; "" : fenêtre au premier plan ; sinon morceau du titre (fixé par voir_fenetre)

    def prendre_image(self):
        """La capture à joindre à la prochaine vue (une seule fois), ou None."""
        image, self._image = self._image, None
        return image

    def _contexte(self, nom: str, args: dict) -> dict:
        ctx = {"fenetre": self.fenetre_pilotee}
        if nom == "cliquer_xy":
            ctx["premier_clic_vision"] = not self._clic_vision_fait
            ctx["engage"] = bool(args.get("engage", True))   # sans précision, par prudence : l'action engage
        if nom in OUTILS_UIA and self.uia is not None and isinstance(args.get("ref"), (int, float)):
            e = self.uia.element(int(args["ref"]))
            if e:
                ctx["nom_cible"] = e["nom"]
                ctx["champ_secret"] = regles.champ_secret(e["nom"], bool(e.get("secret")))
        return ctx

    async def executer(self, nom: str, args: dict) -> str:
        args = dict(args or {})
        if nom not in OUTILS_ETAGE1 | OUTILS_UIA | OUTILS_VISION:
            return f"Erreur : outil inconnu : {nom}."
        for c in _CLES_CHEMIN:
            if isinstance(args.get(c), str):
                args[c] = chemin_reel(args[c])
        if nom == "cliquer_xy" and not self._ecran_vu:
            return "Refusé : appelle voir_ecran avant de cliquer par coordonnées."
        verdict, phrase = regles.classer(nom, args, self._contexte(nom, args))
        if verdict == regles.INTERDIT:
            return f"Refusé : {phrase}."
        if verdict == regles.AUTORISER:
            if self.sur_attente:
                self.sur_attente(True, phrase)
            try:
                accepte = bool(await self._confirmer(phrase))
            except Exception:  # noqa: BLE001
                accepte = False   # délai, erreur d'affichage : pas de réponse = pas d'autorisation
            finally:
                if self.sur_attente:
                    self.sur_attente(False, "")
            self._journal("agent_pc_autorisation", outil=nom, accepte=accepte)
            if not accepte:
                return "Refusé : l'utilisateur n'a pas autorisé cette action."
        if nom in OUTILS_UIA and self.uia is None or nom in OUTILS_VISION and self.vision is None:
            return "Impossible : outil indisponible."
        from module.agent_pc_uia import FenetreJarvis, FenetreProtegee
        try:
            resultat = await asyncio.to_thread(self._appliquer, nom, args) if nom != "attendre" else await self._attendre(args)
        except FenetreJarvis:
            return "Refusé : je ne pilote jamais la fenêtre de JARVIS."
        except FenetreProtegee:
            return "Impossible : cette fenêtre est protégée (lancée en administrateur) : Windows ne me permet pas de la piloter. Dis-le à l'utilisateur."
        except Exception as e:  # noqa: BLE001
            return f"Erreur : {type(e).__name__} : {e}"
        if nom in _ECRITURES:   # jamais le contenu des fichiers ni le texte écrit
            self._journal("agent_pc_action", outil=nom, cible=str(args.get("chemin") or args.get("src") or args.get("nom") or "")[:200])
        return resultat

    async def _attendre(self, args: dict) -> str:
        s = max(0.0, min(10.0, float(args.get("secondes", 1) or 1)))
        await asyncio.sleep(s)
        return f"Attendu {s:g} s."

    def _appliquer(self, nom: str, a: dict) -> str:
        s = self.systeme
        if nom == "lister_dossier":
            e = s.lister(a["chemin"])
            return f"{len(e)} élément(s) :\n" + "\n".join(f"- {'[dossier] ' if x['dossier'] else ''}{x['nom']}" + ("" if x["dossier"] else f" ({x['taille']} o)") for x in e) if e else "Aucun élément : dossier vide."
        if nom == "chercher_fichiers":
            t = s.chercher(a["racine"], a.get("motif", ""), 50)
            return "\n".join(t) if t else "Aucun fichier trouvé."
        if nom == "lire_fichier":
            return s.lire(a["chemin"], 8000)
        if nom == "info_systeme":
            i = s.info()
            return f"{i['systeme']}, {i['memoire_go']} Go de mémoire ; disques : " + ", ".join(f"{d['lecteur']} {d['libre_go']} Go libres" for d in i["disques"])
        if nom == "liste_fenetres":
            f = s.fenetres()
            return "\n".join(f"- {x['titre']} ({x['processus']}){' [premier plan]' if x['premier_plan'] else ''}" for x in f) if f else "Aucune fenêtre."
        if nom == "liste_processus":
            return ", ".join(p["nom"] for p in s.processus()) or "Aucun processus."
        if nom == "lire_presse_papiers":
            return s.presse_papiers_lire() or "Le presse-papiers est vide."
        if nom == "creer_dossier":
            s.creer_dossier(a["chemin"])
            return "Dossier créé."
        if nom == "deplacer":
            s.deplacer(a["src"], a["dst"])
            return "Déplacé."
        if nom == "copier":
            s.copier(a["src"], a["dst"])
            return "Copié."
        if nom == "renommer":
            s.renommer(a["chemin"], a["nouveau_nom"])
            return "Renommé."
        if nom == "mettre_a_la_corbeille":
            s.corbeille(a["chemin"])
            return "Mis à la corbeille (récupérable)."
        if nom == "ecrire_fichier":
            s.ecrire(a["chemin"], str(a.get("texte", "")))
            return "Fichier écrit."
        if nom == "ouvrir_appli":
            return "Application ouverte." if s.ouvrir(a["nom"]) else "Impossible : application introuvable."
        if nom == "fermer_appli":
            return "Application fermée." if s.fermer(a["nom"]) else "Impossible : application introuvable ou déjà fermée."
        if nom == "activer_fenetre":
            return "Fenêtre au premier plan." if s.activer(a["titre"]) else "Aucune fenêtre ne correspond."
        if nom == "ecrire_presse_papiers":
            s.presse_papiers_ecrire(str(a.get("texte", "")))
            return "Presse-papiers mis à jour."
        if nom == "executer_commande":
            return s.powershell(a["cmd"]) or "(aucune sortie)"
        if nom in OUTILS_UIA:
            return self._uia(nom, a)
        if nom == "voir_ecran":
            image = self.vision.capturer(self.fenetre_pilotee)
            if image is None:
                return "Refusé : cette fenêtre est sensible (banque, coffre-fort, mots de passe) ou c'est celle de JARVIS : je ne la photographie pas."
            self._image, self._ecran_vu = image, True
            return "Capture jointe à la prochaine vue : repère les coordonnées dans l'image."
        if nom == "cliquer_xy":
            r = self.vision.cliquer_xy(int(a.get("x", -1)), int(a.get("y", -1)))
            self._clic_vision_fait = True
            return r
        return f"Erreur : outil non branché : {nom}."

    def _uia(self, nom: str, a: dict) -> str:
        from module.agent_pc_uia import formater_arbre
        u = self.uia
        if nom == "voir_fenetre":
            d = u.lire_fenetre(a.get("titre") or None)
            self.titre_vue = a.get("titre") or ""
            self.fenetre_pilotee = d["titre"]
            return formater_arbre(d)
        ref = int(a.get("ref", 0))
        if nom == "cliquer":
            return u.cliquer(ref)
        if nom == "saisir":
            return u.saisir(ref, str(a.get("texte", "")), bool(a.get("valider")))
        if nom == "choisir":
            return u.choisir(ref, str(a.get("option", "")))
        if nom == "defiler":
            return u.defiler("haut" if a.get("sens") == "haut" else "bas")
        return u.touche(str(a.get("combinaison", "")))
