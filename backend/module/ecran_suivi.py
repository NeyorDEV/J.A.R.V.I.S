"""ecran_suivi.py — Retrouve dans la capture du moment ce qu'un cadre entourait à la capture de départ (recherche d'image locale, rien n'est envoyé).

Logique pure : deux images PIL et une boîte (ymin, xmin, ymax, xmax) en 0..1.
"""
import cv2
import numpy as np

ECHELLE = 0.5        # recherche à demi-taille : assez précis (2 px) et rapide
SEUIL = 0.8          # ressemblance minimale pour dire « c'est le même contenu »
EGALITE = 0.03       # parmi des résultats aussi bons (lignes répétées), le plus proche de la dernière position

NOUVEAU = 0.4        # part de la vue jamais analysée à partir de laquelle on la relit
BANDES = 8


def _gris(image):
    petit = image.convert("L").resize((max(1, int(image.width * ECHELLE)), max(1, int(image.height * ECHELLE))))
    return np.asarray(petit)


def immobile(a, b) -> bool:
    """Deux captures successives quasi identiques (un curseur qui clignote compte comme immobile)."""
    x, y = _gris(a), _gris(b)
    return x.shape == y.shape and float((cv2.absdiff(x, y) > 25).mean()) < 0.005


def part_nouvelle(vues, courante) -> float:
    """Part des bandes horizontales non unies de `courante` qu'aucune image de `vues` ne contient."""
    image, anciennes = _gris(courante), [_gris(v) for v in vues]
    hauteur = image.shape[0] // BANDES
    total = neuves = 0
    for i in range(BANDES):
        bande = image[i * hauteur:(i + 1) * hauteur]
        if bande.std() < 5:
            continue
        total += 1
        if not any(bande.shape[0] <= a.shape[0] and bande.shape[1] <= a.shape[1]
                   and float(np.nan_to_num(cv2.matchTemplate(a, bande, cv2.TM_CCOEFF_NORMED), nan=0.0, posinf=0.0, neginf=0.0).max()) >= SEUIL
                   for a in anciennes):
            neuves += 1
    return neuves / total if total else 0.0


def retrouver(depart, courante, boite, derniere):
    """Boîte (0..1 de `courante`) où se trouve maintenant le contenu de `boite` dans `depart`, ou None s'il n'est plus visible.
    `derniere` : sa dernière position connue. Zone unie ou minuscule : rien à suivre, elle reste en place."""
    avant, image = _gris(depart), _gris(courante)
    ymin, xmin, ymax, xmax = boite
    haut, gauche = int(ymin * avant.shape[0]), int(xmin * avant.shape[1])
    modele = avant[haut:int(ymax * avant.shape[0]), gauche:int(xmax * avant.shape[1])]
    if min(modele.shape) < 4 or modele.std() < 5:
        return derniere
    h, w = modele.shape
    if h > image.shape[0] or w > image.shape[1]:
        return None
    scores = np.nan_to_num(cv2.matchTemplate(image, modele, cv2.TM_CCOEFF_NORMED), nan=0.0, posinf=0.0, neginf=0.0)
    meilleur = float(scores.max())
    if meilleur < SEUIL:
        return None
    ys, xs = np.nonzero(scores >= meilleur - EGALITE)
    i = np.argmin((ys - derniere[0] * image.shape[0]) ** 2 + (xs - derniere[1] * image.shape[1]) ** 2)
    y, x = int(ys[i]), int(xs[i])
    return y / image.shape[0], x / image.shape[1], (y + h) / image.shape[0], (x + w) / image.shape[1]
