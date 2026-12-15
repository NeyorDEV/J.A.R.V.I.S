"""atelier_rendu.py — lancé DANS le venv isolé de l'atelier (python -I) : rendus orthographiques d'un STL (dessus, face, côté) en PNG,
pour que le modèle compare la pièce générée aux photos de l'objet. N'importe rien de JARVIS.
Usage : python -I atelier_rendu.py piece.stl dossier_sortie n  ->  écrit vue_0.png… et imprime la liste des fichiers en JSON."""
import io
import json
import sys

import numpy as np
import trimesh
from PIL import Image, ImageDraw

TAILLE = 384
MAX_FACES = 20000   # peintre en Python : au-delà, un échantillon suffit pour une silhouette
# (nom, colonnes de l'écran : x, y, profondeur ; la plus grande profondeur est la plus proche de la caméra)
VUES = [("dessus", (0, 1, 2), (1, 1, 1)), ("face", (0, 2, 1), (1, 1, -1)), ("cote", (1, 2, 0), (1, 1, 1))]


def rendre(stl: str, sortie: str, n: int) -> list[str]:
    m = trimesh.load(stl, force="mesh")
    choisies = np.arange(len(m.faces))
    if len(choisies) > MAX_FACES:
        choisies = np.random.default_rng(0).choice(len(choisies), MAX_FACES, replace=False)
    faces = m.faces[choisies]
    tri = m.vertices[faces]                                   # (f, 3, 3)
    normales = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    normales /= np.maximum(np.linalg.norm(normales, axis=1, keepdims=True), 1e-12)
    # Arêtes à dessiner : les vives seulement. Les diagonales d'une face plate feraient voir au modèle des formes qui n'existent pas.
    vives = m.face_adjacency[m.face_adjacency_angles > np.radians(25)]
    aretes = m.face_adjacency_edges[m.face_adjacency_angles > np.radians(25)]
    par_face: dict[int, list] = {}
    for (f1, f2), arete in zip(vives, aretes):
        for f in (f1, f2):
            par_face.setdefault(int(f), []).append(m.vertices[arete])
    fichiers = []
    for i, (_, (cx, cy, cp), signe) in enumerate(VUES[:n]):
        x, y, p = tri[:, :, cx] * signe[0], tri[:, :, cy] * signe[1], tri[:, :, cp] * signe[2]
        echelle = (TAILLE * 0.86) / max(np.ptp(x), np.ptp(y), 1e-9)
        mx, my = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
        px = (x - mx) * echelle + TAILLE / 2
        py = TAILLE / 2 - (y - my) * echelle
        img = Image.new("RGB", (TAILLE, TAILLE), (245, 245, 245))
        dessin = ImageDraw.Draw(img)
        lumiere = np.abs(normales[:, cp] * signe[2]) * 0.7 + 0.3   # plus la face regarde la caméra, plus elle est claire
        for f in np.argsort(p.mean(axis=1)):                      # loin d'abord
            g = int(60 + 140 * lumiere[f])
            dessin.polygon([(px[f, k], py[f, k]) for k in range(3)], fill=(g, g, g))
            for seg in par_face.get(int(choisies[f]), ()):   # juste après sa face : ce qui est devant la recouvrira
                ax, ay = seg[:, cx] * signe[0], seg[:, cy] * signe[1]
                dessin.line([((ax[k] - mx) * echelle + TAILLE / 2, TAILLE / 2 - (ay[k] - my) * echelle) for k in (0, 1)], fill=(30, 30, 30))
        tampon = io.BytesIO()
        img.save(tampon, "PNG")
        chemin = f"{sortie}/vue_{i}.png"
        with open(chemin, "wb") as fh:
            fh.write(tampon.getvalue())
        fichiers.append(chemin)
    return fichiers


if __name__ == "__main__":
    print(json.dumps(rendre(sys.argv[1], sys.argv[2], int(sys.argv[3]))))
