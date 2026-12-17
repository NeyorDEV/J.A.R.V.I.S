"""atelier_import.py — « importe le fichier support.stl » : un STL du PC devient un projet de l'atelier (tourner, éclater, mesurer, exporter).

Le script de l'atelier n'a pas le droit de lire un fichier : le maillage est donc copié DANS le script (sommets et triangles), comme une
pièce écrite à la main. Le STL est lu ici, avec la bibliothèque standard seulement. Pas de cote réglable : un maillage importé n'est pas paramétrique."""
import re
import struct
from pathlib import Path

MAX_TRIANGLES = 30000   # au-delà, le script serait énorme (et le HUD lent) : refusé avec un message clair
MAX_OCTETS = 50 * 1024 * 1024


class ImportImpossible(Exception):
    """Fichier illisible ou trop gros : le message se dit tel quel."""


def lire_stl(chemin: Path, max_triangles: int | None = None) -> list[tuple]:
    """Triangles d'un STL binaire ou ASCII : liste de 3 sommets (x, y, z)."""
    chemin = Path(chemin)
    max_triangles = max_triangles or MAX_TRIANGLES
    if chemin.stat().st_size > MAX_OCTETS:
        raise ImportImpossible("Ce fichier dépasse 50 mégaoctets.")
    donnees = chemin.read_bytes()
    if len(donnees) >= 84 and 84 + 50 * struct.unpack_from("<I", donnees, 80)[0] == len(donnees):   # taille cohérente : binaire
        n = struct.unpack_from("<I", donnees, 80)[0]
        if n > max_triangles:
            raise ImportImpossible(f"Ce modèle a {n} triangles : au-delà de {max_triangles}, c'est trop détaillé pour l'atelier.")
        triangles = []
        for i in range(n):
            v = struct.unpack_from("<12f", donnees, 84 + 50 * i)
            triangles.append(((v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11])))
        return triangles
    texte = donnees.decode("utf-8", errors="replace")
    points = [tuple(map(float, m)) for m in re.findall(r"vertex\s+(\S+)\s+(\S+)\s+(\S+)", texte)]
    if not points or len(points) % 3:
        raise ImportImpossible("Je n'arrive pas à lire ce fichier STL.")
    if len(points) // 3 > max_triangles:
        raise ImportImpossible(f"Ce modèle a {len(points) // 3} triangles : au-delà de {max_triangles}, c'est trop détaillé pour l'atelier.")
    return [tuple(points[i:i + 3]) for i in range(0, len(points), 3)]


def code_depuis_stl(chemin: Path, max_triangles: int | None = None) -> str:
    """Script d'atelier qui reconstruit le maillage ; sommets confondus fusionnés, arrondis au micron."""
    index, sommets, faces = {}, [], []
    for tri in lire_stl(chemin, max_triangles):
        f = []
        for p in tri:
            cle = tuple(round(c, 3) for c in p)
            if cle not in index:
                index[cle] = len(sommets)
                sommets.append(cle)
            f.append(index[cle])
        if len(set(f)) == 3:   # triangle dégénéré écarté
            faces.append(tuple(f))
    if not faces:
        raise ImportImpossible("Ce fichier ne contient aucun triangle exploitable.")
    return ("import trimesh\n\n# Maillage importé : pas de cote réglable.\n"
            f"SOMMETS = {sommets!r}\nFACES = {faces!r}\n\n\n"
            "def build():\n    return trimesh.Trimesh(vertices=SOMMETS, faces=FACES, process=True)\n")


def trouver_fichier(nom: str, dossiers: list[Path]) -> Path | None:
    """Premier .stl dont le nom (sans accent ni casse) contient les mots dits ; le plus récent s'il y en a plusieurs."""
    import unicodedata

    def norm(t: str) -> str:
        return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")).strip()
    mots = norm(nom).split()
    if not mots:
        return None
    trouves = []
    for d in dossiers:
        if d and Path(d).is_dir():
            trouves += [f for f in Path(d).glob("*.stl") if set(mots) <= set(norm(f.stem).split())]
    return max(trouves, key=lambda f: f.stat().st_mtime) if trouves else None
