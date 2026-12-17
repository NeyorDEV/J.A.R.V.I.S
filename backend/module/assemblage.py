"""assemblage.py — placer des pièces les unes par rapport aux autres, pour les scripts de l'atelier (`import assemblage`).
Copié à côté du script dans le sous-processus isolé : numpy et trimesh seulement. Chaque fonction rend une copie déplacée de `piece`.
Les contraintes se refont à chaque réglage de cote : changer la hauteur du socle remonte la pièce posée dessus."""
import numpy as np
import trimesh

_AXES = {"x": 0, "y": 1, "z": 2}


def _deplacee(piece: trimesh.Trimesh, delta) -> trimesh.Trimesh:
    p = piece.copy()
    p.apply_translation(np.asarray(delta, dtype=float))
    return p


def placer(piece, x=0.0, y=0.0, z=0.0):
    """Translation simple, en millimètres."""
    return _deplacee(piece, [x, y, z])


def poser_sur(piece, base, jeu=0.0):
    """Pose `piece` sur le dessus de `base` (le dessous de la pièce à `jeu` mm au-dessus), sans changer x ni y."""
    return _deplacee(piece, [0, 0, base.bounds[1][2] + jeu - piece.bounds[0][2]])


def centrer_sur(piece, ref, axes="xy"):
    """Aligne le centre de `piece` sur celui de `ref`, sur les axes demandés (« xy », « z »…)."""
    delta = [0.0, 0.0, 0.0]
    for a in axes:
        i = _AXES[a]
        delta[i] = (ref.bounds[0][i] + ref.bounds[1][i]) / 2 - (piece.bounds[0][i] + piece.bounds[1][i]) / 2
    return _deplacee(piece, delta)


def coaxial(piece, ref, axe="z"):
    """Même axe de révolution que `ref` : centres alignés sur les deux axes perpendiculaires à `axe`."""
    return centrer_sur(piece, ref, "".join(a for a in "xyz" if a != axe))


def a_cote(piece, ref, axe="x", jeu=0.0):
    """Place `piece` juste après `ref` le long de `axe`, avec `jeu` mm d'écart (une pièce mobile a 0,2 mm de jeu)."""
    i = _AXES[axe]
    return _deplacee(piece, [(ref.bounds[1][i] + jeu - piece.bounds[0][i]) if k == i else 0.0 for k in range(3)])


def fusionner(pieces):
    """Une seule pièce (maillage) à partir de la liste : à rendre par build()."""
    return trimesh.util.concatenate(list(pieces))
