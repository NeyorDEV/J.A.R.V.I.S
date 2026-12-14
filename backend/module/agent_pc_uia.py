"""agent_pc_uia.py — Agent PC, étage 2 : UI Automation. L'agent lit les contrôles d'une fenêtre (boutons, champs, menus), numérotés comme les éléments de page de l'agent web, et agit par numéro.

`UIA` est l'interface ; `UIAReel` utilise la bibliothèque `uiautomation` (tous les appels COM sur UN SEUL fil dédié : les contrôles ne survivent pas à un changement de fil) ;
les tests utilisent `FauxUIA` (tests/agent_pc_faux.py). Aucune règle de sécurité ici : agent_pc_regles.py / agent_pc_outils.py les appliquent avant chaque appel.
"""
import re
from concurrent.futures import ThreadPoolExecutor

MAX_ELEMENTS = 120
DELAI_S = 30


class FenetreJarvis(Exception):
    """La fenêtre de JARVIS lui-même : jamais pilotée."""


class FenetreProtegee(Exception):
    """Fenêtre lancée « en administrateur » : Windows interdit à un processus normal de la piloter."""


class UIA:
    def lire_fenetre(self, titre=None, max_elements: int = MAX_ELEMENTS) -> dict: raise NotImplementedError
    def element(self, ref: int): raise NotImplementedError
    def cliquer(self, ref: int) -> str: raise NotImplementedError
    def saisir(self, ref: int, texte: str, valider: bool = False) -> str: raise NotImplementedError
    def choisir(self, ref: int, option: str) -> str: raise NotImplementedError
    def defiler(self, sens: str) -> str: raise NotImplementedError
    def touche(self, combinaison: str) -> str: raise NotImplementedError


def formater_arbre(d: dict) -> str:
    """Texte donné au modèle : un contrôle par ligne, `[n] rôle « nom » = valeur` ; la valeur d'un champ secret n'est jamais donnée."""
    lignes = [f"Fenêtre « {d['titre']} » :"]
    for ref, e in d["elements"].items():
        valeur = f" = {e['valeur'][:60]}" if e.get("valeur") and not e.get("secret") else ""
        secret = " [champ secret : je n'y saisis rien]" if e.get("secret") else ""
        lignes.append(f"[{ref}] {e['role']} « {e['nom'][:60]} »{valeur}{secret}")
    if len(lignes) == 1:
        lignes.append("(aucun contrôle lisible)")
    return "\n".join(lignes)


_ROLES = {"ButtonControl": "bouton", "SplitButtonControl": "bouton", "EditControl": "champ", "CheckBoxControl": "case", "ComboBoxControl": "liste",
          "ListItemControl": "élément", "MenuItemControl": "menu", "TabItemControl": "onglet", "HyperlinkControl": "lien", "RadioButtonControl": "radio",
          "TreeItemControl": "arbre", "DocumentControl": "document", "TextControl": "texte", "DataItemControl": "ligne"}
_MODIFICATEURS = {"ctrl": "{Ctrl}", "control": "{Ctrl}", "alt": "{Alt}", "shift": "{Shift}", "maj": "{Shift}", "win": "{Win}"}
_TOUCHES = {"enter": "{Enter}", "entree": "{Enter}", "entrée": "{Enter}", "tab": "{Tab}", "esc": "{Esc}", "echap": "{Esc}", "échap": "{Esc}", "suppr": "{Delete}", "delete": "{Delete}",
            "backspace": "{Back}", "space": "{Space}", "espace": "{Space}", "up": "{Up}", "down": "{Down}", "left": "{Left}", "right": "{Right}", "home": "{Home}", "end": "{End}",
            "pageup": "{PageUp}", "pagedown": "{PageDown}"}


def sequence_touches(combinaison: str) -> str:
    """« ctrl+shift+s » -> « {Ctrl}{Shift}s » (syntaxe de uiautomation.SendKeys)."""
    morceaux = [m.strip().lower() for m in re.split(r"\+", combinaison) if m.strip()]
    if not morceaux:
        raise ValueError("combinaison vide")
    *mods, touche = morceaux
    for m in mods:
        if m not in _MODIFICATEURS:
            raise ValueError(f"modificateur inconnu : {m}")
    if touche in _TOUCHES:
        cle = _TOUCHES[touche]
    elif re.fullmatch(r"f(?:[1-9]|1[0-2])", touche):
        cle = "{" + touche.upper() + "}"
    elif len(touche) == 1:
        cle = touche
    else:
        raise ValueError(f"touche inconnue : {touche}")
    return "".join(_MODIFICATEURS[m] for m in mods) + cle


class UIAReel(UIA):
    def __init__(self):
        self._refs: dict = {}
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agent-pc-uia", initializer=self._init_fil)
        self._com = None

    def _init_fil(self):
        import uiautomation as auto
        self._com = auto.UIAutomationInitializerInThread()   # COM prêt pour ce fil (retenu tant que le fil vit)

    def _sur_le_fil(self, fn, *a):
        return self._pool.submit(fn, *a).result(timeout=DELAI_S)

    # ── lecture ──
    def lire_fenetre(self, titre=None, max_elements=MAX_ELEMENTS):
        return self._sur_le_fil(self._lire, titre, max_elements)

    def _lire(self, titre, max_elements):
        import uiautomation as auto
        import win32gui
        racine = auto.ControlFromHandle(win32gui.GetForegroundWindow()) if not titre else auto.WindowControl(searchDepth=1, SubName=titre)
        if not titre and racine is None:
            raise LookupError("aucune fenêtre au premier plan")
        if titre and not racine.Exists(0, 0):
            raise LookupError(f"aucune fenêtre « {titre} »")
        from module.fenetres_pc import est_fenetre_jarvis
        if est_fenetre_jarvis(racine.NativeWindowHandle):
            raise FenetreJarvis(racine.Name)
        try:
            elements = self._relever((c for c, _p in auto.WalkControl(racine, includeTop=False, maxDepth=25)), max_elements)   # champs d'une page web vers 13-15
        except Exception as e:  # noqa: BLE001
            if type(e).__name__ != "COMError":
                raise
            from module import agent_pc_msaa   # Opera GX refuse UI Automation : ancienne accessibilité
            elements = self._relever(agent_pc_msaa.controles(racine.NativeWindowHandle), max_elements)
        if not elements:
            # shortcut: une fenêtre sans aucun contrôle lisible est tenue pour protégée (administrateur) ; Windows ne permet pas de le distinguer autrement sans élévation
            raise FenetreProtegee(racine.Name)
        r = racine.BoundingRectangle
        return {"titre": racine.Name, "rect": (r.left, r.top, r.width(), r.height()), "elements": elements}

    def _relever(self, controles, max_elements):
        from module.agent_pc_regles import champ_secret
        self._refs = {}
        elements = {}
        for c in controles:
            role = _ROLES.get(c.ControlTypeName)
            nom = (c.Name or "").strip()
            if role is None or c.IsOffscreen or (not nom and role != "champ"):
                continue
            ref = len(elements) + 1
            secret = champ_secret(nom, bool(getattr(c, "IsPassword", False)))
            valeur = ""
            if role == "champ" and not secret:
                try:
                    valeur = c.GetValuePattern().Value or ""
                except Exception:  # noqa: BLE001
                    valeur = ""
            r = c.BoundingRectangle
            self._refs[ref] = c
            elements[ref] = {"nom": nom, "role": role, "rect": (r.left, r.top, r.width(), r.height()), "secret": secret, "valeur": valeur}
            if len(elements) >= max_elements:
                break
        return elements

    def element(self, ref):
        c = self._refs.get(ref)
        if c is None:
            return None
        return self._sur_le_fil(self._decrire, c)

    def _decrire(self, c):
        from module.agent_pc_regles import champ_secret
        nom = (c.Name or "").strip()
        r = c.BoundingRectangle
        return {"nom": nom, "role": _ROLES.get(c.ControlTypeName, "?"), "secret": champ_secret(nom, bool(getattr(c, "IsPassword", False))), "valeur": "",
                "rect": (r.left, r.top, r.width(), r.height())}

    # ── actions ──
    def cliquer(self, ref):
        return self._sur_le_fil(self._cliquer, ref)

    def _cliquer(self, ref):
        c = self._refs.get(ref)
        if c is None:
            return f"Aucun élément n°{ref} : relis la fenêtre."
        try:
            c.GetInvokePattern().Invoke()
        except Exception:  # noqa: BLE001
            c.Click(simulateMove=False)
        return f"Cliqué sur « {(c.Name or '')[:40]} »."

    def saisir(self, ref, texte, valider=False):
        return self._sur_le_fil(self._saisir, ref, texte, valider)

    def _saisir(self, ref, texte, valider):
        import uiautomation as auto
        c = self._refs.get(ref)
        if c is None:
            return f"Aucun élément n°{ref} : relis la fenêtre."
        try:
            c.GetValuePattern().SetValue(texte)
        except Exception:  # noqa: BLE001
            c.Click(simulateMove=False)
            auto.SendKeys("{Ctrl}a", waitTime=0.05)
            c.SendKeys(texte, waitTime=0.01)
        if valider:
            auto.SendKeys("{Enter}")
        return f"Champ « {(c.Name or '')[:40]} » rempli."

    def choisir(self, ref, option):
        return self._sur_le_fil(self._choisir, ref, option)

    def _choisir(self, ref, option):
        c = self._refs.get(ref)
        if c is None:
            return f"Aucun élément n°{ref} : relis la fenêtre."
        try:
            c.GetExpandCollapsePattern().Expand()
        except Exception as _exc_silencieuse:  # noqa: BLE001
            from core.trace_erreurs import noter
            noter("module/agent_pc_uia.py:191", _exc_silencieuse)
        item = c.ListItemControl(SubName=option)
        if item.Exists(1, 0.2):
            item.Click(simulateMove=False)
        else:
            c.SendKeys(option + "{Enter}")
        return f"Option « {option[:40]} » choisie."

    def defiler(self, sens):
        return self._sur_le_fil(self._defiler, sens)

    def _defiler(self, sens):
        import uiautomation as auto
        r = auto.GetForegroundControl().BoundingRectangle
        auto.MoveTo((r.left + r.right) // 2, (r.top + r.bottom) // 2, moveSpeed=10)
        (auto.WheelUp if sens == "haut" else auto.WheelDown)(wheelTimes=5)
        return f"Défilé vers le {'haut' if sens == 'haut' else 'bas'}."

    def touche(self, combinaison):
        return self._sur_le_fil(self._touche, combinaison)

    def _touche(self, combinaison):
        import uiautomation as auto
        auto.SendKeys(sequence_touches(combinaison))
        return f"Touche {combinaison} envoyée."
