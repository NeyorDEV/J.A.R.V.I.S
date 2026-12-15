"""Détection des claps sur le flux 16 kHz du micro.

Un clap est une montée brutale (bien au-dessus du bruit ambiant), riche en aigus, qui retombe en moins de 100 ms. La voix
monte aussi mais dure ; on analyse par tranches de 8 ms (un bloc micro entier de 64 ms noyait le clap).
"""
import numpy as np

FS = 16000
TRAME = 128                 # 8 ms
SUIVI = 12                  # trames observées après l'attaque (96 ms)
ECART_MIN, ECART_MAX = 0.12, 0.6   # secondes entre les deux claps d'un double ; un troisième annule (frappe, rythme)


class Detecteur:
    def __init__(self, pic_min: int = 3000):
        self.pic_min = pic_min
        self._reste = np.zeros(0)
        self._fond, self._precedente, self._i = 1e4, 1e4, 0
        self._candidat: list = []   # trames (énergie, aigus) depuis une attaque
        self._groupe: list = []     # instants des claps rapprochés

    def alimenter(self, octets: bytes) -> list:
        """Rend les événements du bloc : « clap » (chaque clap), « double » (exactement deux, puis le silence)."""
        x = np.concatenate([self._reste, np.frombuffer(octets, dtype=np.int16).astype(np.float64)])
        n = len(x) // TRAME
        self._reste = x[n * TRAME:]
        sortie: list = []
        for trame in x[:n * TRAME].reshape(n, TRAME):
            self._trame(trame, sortie)
        return sortie

    def _trame(self, x, sortie):
        self._i += 1
        t = self._i * TRAME / FS
        energie = float(np.mean(x * x)) + 1.0
        aigus = float(np.mean(np.diff(x) ** 2)) / energie
        if self._candidat:
            self._candidat.append((energie, aigus))
            if len(self._candidat) > SUIVI:
                sommet = max(e for e, _ in self._candidat[:3])
                retombe = np.mean([e for e, _ in self._candidat[6:]]) < 0.15 * sommet
                if retombe and max(a for _, a in self._candidat[:3]) > 0.25:
                    sortie.append("clap")
                    self._groupe.append(t - SUIVI * TRAME / FS)
                self._candidat = []
        elif np.abs(x).max() >= self.pic_min and energie > 8 * self._fond and energie > 4 * self._precedente:
            self._candidat = [(energie, aigus)]
        else:
            self._fond += (energie - self._fond) * (0.05 if energie < self._fond else 0.005)
        self._precedente = energie
        if self._groupe and not self._candidat and t - self._groupe[-1] > ECART_MAX:
            if len(self._groupe) == 2 and self._groupe[1] - self._groupe[0] >= ECART_MIN:
                sortie.append("double")
            self._groupe = []
