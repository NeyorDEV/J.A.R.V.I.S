"""atelier_bibliotheque.py — pièces classiques écrites et vérifiées une fois à la main (vis, écrou, rondelle, engrenage, boîtier, entretoise).

Sans chiffre dans la demande (« modélise-moi un engrenage »), la pièce sort telle quelle, sans appel au modèle : instantané, hors ligne,
toujours fermée. Avec des cotes (« un engrenage de 20 dents »), le script sert de base éprouvée que le modèle adapte.
Chaque script suit les règles de CONSIGNE_CODE (constantes MAJUSCULES, build() sans argument, éléments qui se chevauchent)."""
import re
import unicodedata

VIS = '''import trimesh

DIAMETRE = 6.0
LONGUEUR = 25.0
DIAMETRE_TETE = 10.0
HAUTEUR_TETE = 4.0


def build():
    tige = trimesh.creation.cylinder(radius=DIAMETRE / 2, height=LONGUEUR + 0.1, sections=48)
    tige.apply_translation([0, 0, -LONGUEUR / 2 + 0.05])
    tete = trimesh.creation.cylinder(radius=DIAMETRE_TETE / 2, height=HAUTEUR_TETE, sections=6)
    tete.apply_translation([0, 0, HAUTEUR_TETE / 2])
    return trimesh.boolean.union([tige, tete], engine='manifold')
'''

ECROU = '''import trimesh

DIAMETRE_TROU = 6.0
LARGEUR = 10.0
HAUTEUR = 5.0


def build():
    corps = trimesh.creation.cylinder(radius=LARGEUR / 2, height=HAUTEUR, sections=6)
    trou = trimesh.creation.cylinder(radius=DIAMETRE_TROU / 2, height=HAUTEUR + 2, sections=48)
    return trimesh.boolean.difference([corps, trou], engine='manifold')
'''

RONDELLE = '''import trimesh

DIAMETRE_EXTERIEUR = 12.0
DIAMETRE_TROU = 6.4
EPAISSEUR = 1.6


def build():
    disque = trimesh.creation.cylinder(radius=DIAMETRE_EXTERIEUR / 2, height=EPAISSEUR, sections=64)
    trou = trimesh.creation.cylinder(radius=DIAMETRE_TROU / 2, height=EPAISSEUR + 2, sections=48)
    return trimesh.boolean.difference([disque, trou], engine='manifold')
'''

ENTRETOISE = '''import trimesh

DIAMETRE_EXTERIEUR = 10.0
DIAMETRE_TROU = 5.0
HAUTEUR = 12.0


def build():
    tube = trimesh.creation.cylinder(radius=DIAMETRE_EXTERIEUR / 2, height=HAUTEUR, sections=64)
    trou = trimesh.creation.cylinder(radius=DIAMETRE_TROU / 2, height=HAUTEUR + 2, sections=48)
    return trimesh.boolean.difference([tube, trou], engine='manifold')
'''

ENGRENAGE = '''import math

import shapely.geometry
import trimesh

DENTS = 20
MODULE = 2.0
EPAISSEUR = 6.0
DIAMETRE_AXE = 6.0


def build():
    primitif = MODULE * DENTS / 2
    tete, pied = primitif + MODULE, primitif - 1.25 * MODULE
    pas = 2 * math.pi / DENTS
    points = []
    for i in range(DENTS):
        a = i * pas
        for decalage, rayon in ((0.0, pied), (0.2, tete), (0.5, tete), (0.7, pied)):
            points.append((rayon * math.cos(a + decalage * pas), rayon * math.sin(a + decalage * pas)))
    axe = [((DIAMETRE_AXE / 2) * math.cos(k * math.pi / 24), (DIAMETRE_AXE / 2) * math.sin(k * math.pi / 24)) for k in range(48)]
    roue = shapely.geometry.Polygon(points, [axe])
    return trimesh.creation.extrude_polygon(roue, height=EPAISSEUR)
'''

BOITIER = '''import trimesh

LONGUEUR = 60.0
LARGEUR = 40.0
HAUTEUR = 25.0
PAROI = 2.0


def build():
    exterieur = trimesh.creation.box(extents=[LONGUEUR, LARGEUR, HAUTEUR])
    creux = trimesh.creation.box(extents=[LONGUEUR - 2 * PAROI, LARGEUR - 2 * PAROI, HAUTEUR])
    creux.apply_translation([0, 0, PAROI])
    return trimesh.boolean.difference([exterieur, creux], engine='manifold')
'''

# (mots entiers reconnus dans la demande normalisée, nom, code)
PIECES = [
    (r"vis|boulon", "vis", VIS),
    (r"ecrous?", "ecrou", ECROU),
    (r"rondelles?", "rondelle", RONDELLE),
    (r"entretoises?", "entretoise", ENTRETOISE),
    (r"engrenages?|pignons?|roues? dentees?", "engrenage", ENGRENAGE),
    (r"boitiers?|boites?|coffrets?", "boitier", BOITIER),
]


def _norm(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


def trouver(demande: str) -> tuple[str, str] | None:
    """(nom, code) de la pièce de la bibliothèque dont le nom est dans la demande ; None sinon. La première nommée l'emporte."""
    t = _norm(demande)
    meilleur = None
    for motif, nom, code in PIECES:
        m = re.search(rf"\b(?:{motif})\b", t)
        if m and (meilleur is None or m.start() < meilleur[0]):
            meilleur = (m.start(), nom, code)
    return (meilleur[1], meilleur[2]) if meilleur else None
