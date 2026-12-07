"""Doublures de l'écran annoté : aucun vrai overlay, aucune vraie capture."""


class FauxOverlay:
    def __init__(self, ouvre=True):
        self.ouvre = ouvre
        self.appels = []   # ("afficher", traces) / ("effacer",)

    def afficher(self, traces):
        if not self.ouvre:
            return False
        self.appels.append(("afficher", list(traces)))
        return True

    def deplacer(self, traces):
        self.appels.append(("deplacer", list(traces)))

    def effacer(self):
        self.appels.append(("effacer",))

    def actif(self):
        return bool(self.appels) and self.appels[-1][0] == "afficher"
