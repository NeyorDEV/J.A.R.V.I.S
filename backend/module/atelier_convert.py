"""atelier_convert.py — lancé DANS le venv isolé de l'atelier (python -I) : GLB / OBJ / PLY -> STL, simplifié à `max_faces` triangles.
N'importe rien de JARVIS. Usage : python -I atelier_convert.py entree.glb sortie.stl max_faces  ->  dernière ligne de stdout = nombre de faces."""
import sys

import numpy as np
import trimesh


def regrouper(m: "trimesh.Trimesh", max_faces: int) -> "trimesh.Trimesh":
    """Simplification par grille (sommets proches fusionnés), sans dépendance : la grille s'élargit jusqu'à passer sous `max_faces`."""
    pas = float(m.extents.max()) / 250 or 1.0
    while True:
        cles = np.round(m.vertices / pas).astype(np.int64)
        _, premier, inverse = np.unique(cles, axis=0, return_index=True, return_inverse=True)
        faces = inverse.reshape(-1)[m.faces]
        faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
        if len(faces) <= max_faces:
            return trimesh.Trimesh(vertices=m.vertices[premier], faces=faces, process=True)
        pas *= 1.2


def convertir(entree: str, sortie: str, max_faces: int) -> int:
    m = trimesh.load(entree, force="mesh")
    if len(m.faces) > max_faces:
        try:
            m = m.simplify_quadric_decimation(face_count=max_faces)   # plus fidèle, mais demande fast_simplification
        except Exception:  # noqa: BLE001  absent du venv : la grille suffit pour un maillage de photo
            m = regrouper(m, max_faces)
    m.merge_vertices()
    m.export(sortie)
    return len(m.faces)


if __name__ == "__main__":
    print(convertir(sys.argv[1], sys.argv[2], int(sys.argv[3])))
