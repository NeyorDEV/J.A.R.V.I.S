"""agent_pc_msaa.py — Lecture de secours des fenêtres qu'UI Automation refuse (Opera GX : COMError 0x80040201) par l'ancienne accessibilité Windows (MSAA).

Les contrôles rendus imitent ceux d'uiautomation (Name, ControlTypeName, BoundingRectangle, GetValuePattern…) : agent_pc_uia.py les traite pareil.
Aucune règle de sécurité ici : agent_pc_regles.py les applique avant chaque action.
"""
import ctypes

MAX_NOEUDS = 4000
_TYPES = {43: "ButtonControl", 62: "SplitButtonControl", 42: "EditControl", 44: "CheckBoxControl", 46: "ComboBoxControl", 34: "ListItemControl", 12: "MenuItemControl",
          37: "TabItemControl", 30: "HyperlinkControl", 45: "RadioButtonControl", 36: "TreeItemControl", 15: "DocumentControl", 41: "TextControl", 29: "DataItemControl"}
_PROTEGE, _HORS_ECRAN, _INVISIBLE = 0x20000000, 0x10000, 0x8000


class _Rect:
    def __init__(self, x, y, l, h):
        self.left, self.top, self._l, self._h = x, y, l, h

    def width(self):
        return self._l

    def height(self):
        return self._h


def _lu(fn, defaut):
    try:
        v = fn()
        return defaut if v is None else v
    except Exception:  # noqa: BLE001
        return defaut


class Controle:
    def __init__(self, acc, role: int, nom: str, etat: int = 0):
        self._acc, self.Name, self.ControlTypeName = acc, nom, _TYPES.get(role, "")
        self.IsPassword, self.IsOffscreen = bool(etat & _PROTEGE), bool(etat & (_HORS_ECRAN | _INVISIBLE))

    @property
    def BoundingRectangle(self):
        return _Rect(*_lu(lambda: self._acc.accLocation(0), (0, 0, 0, 0)))

    def GetInvokePattern(self):
        return self

    def Invoke(self):
        self._acc.accDoDefaultAction(0)

    def GetValuePattern(self):
        return self

    @property
    def Value(self):
        return _lu(lambda: self._acc.accValue(0), "")

    def SetValue(self, texte):
        self._acc._set__accValue(0, texte)
        if self.Value != texte:   # la page n'a pas pris la valeur : l'appelant tape au clavier
            raise ValueError("valeur non prise")

    def Click(self, simulateMove=False):
        import uiautomation as auto
        r = self.BoundingRectangle
        auto.Click(r.left + r.width() // 2, r.top + r.height() // 2)

    def SendKeys(self, texte, waitTime=0.01):
        import uiautomation as auto
        auto.SendKeys(texte, waitTime=waitTime)


def _enfants(acc):
    from comtypes.automation import VARIANT
    from comtypes.gen.Accessibility import IAccessible
    nombre = _lu(lambda: acc.accChildCount, 0)
    if not nombre:
        return []
    tableau, recus = (VARIANT * nombre)(), ctypes.c_long()
    ctypes.oledll.oleacc.AccessibleChildren(acc, 0, nombre, tableau, ctypes.byref(recus))
    sortie = []
    for v in tableau[:recus.value]:
        try:
            sortie.append(v.value.QueryInterface(IAccessible))
        except Exception as _exc_silencieuse:  # noqa: BLE001
            from core.trace_erreurs import noter
            noter("module/agent_pc_msaa.py:82", _exc_silencieuse)
    return sortie


def parcourir(racine, enfants=_enfants):
    """Les contrôles dans l'ordre d'affichage."""
    pile, vus = [racine], 0
    while pile and vus < MAX_NOEUDS:
        acc = pile.pop()
        vus += 1
        yield Controle(acc, _lu(lambda: acc.accRole(0), 0), str(_lu(lambda: acc.accName(0), "")), _lu(lambda: acc.accState(0), 0))
        pile.extend(reversed(_lu(lambda: enfants(acc), [])))


def controles(hwnd):
    import comtypes.client
    comtypes.client.GetModule("oleacc.dll")
    from comtypes.gen.Accessibility import IAccessible
    racine = ctypes.POINTER(IAccessible)()
    ctypes.oledll.oleacc.AccessibleObjectFromWindow(hwnd, 0, ctypes.byref(IAccessible._iid_), ctypes.byref(racine))   # 0 = OBJID_WINDOW
    return parcourir(racine)
