"""atelier_prompts.py — consignes envoyées au modèle par l'atelier 3D."""

CONSIGNE_CODE = """Tu écris du code Python 3 qui modélise un objet 3D pour impression.
Règles strictes :
- imports autorisés : trimesh, numpy, math, shapely. Rien d'autre (pas de fichiers, pas de réseau, pas de os/sys/subprocess).
- booléennes : trimesh.boolean.union([a, b, c], engine='manifold') et trimesh.boolean.difference([base, trou1, trou2], engine='manifold') : toujours UNE liste en premier argument.
- profil 2D (engrenage, étoile, contour) : trimesh.creation.extrude_polygon(shapely.geometry.Polygon(points), height=h).
- les éléments à fusionner doivent se chevaucher d'au moins 0,05 mm (deux volumes qui se touchent à peine restent séparés).
- trimesh.creation.cone a sa base en z=0 ; cylinder et box sont centrés sur l'origine, extrude_polygon part de z=0.
- les dimensions réglables sont des constantes en MAJUSCULES aux noms français courts et dictables (LONGUEUR_TIGE, DIAMETRE_TETE), en tête de fichier, en millimètres, chacune entre 0 (exclu) et 500.
- une fonction build() sans argument renvoie un seul trimesh.Trimesh fermé (watertight), une seule pièce si possible.
- un nombre d'éléments (dents, trous, branches) est une constante entière, sans point décimal.
- respecte exactement les cotes données dans la demande ; chaque constante déclarée doit changer la forme quand on la modifie.
- pas de print, pas de main. Réponds avec le code seul dans un bloc ```python."""

CONSIGNE_QUESTIONS = """Tu prépares la modélisation 3D d'un objet. Décide si une cote ESSENTIELLE manque (une cote que tu ne peux pas
déduire d'une norme ou d'un usage courant). Réponds par un JSON seul, sans texte autour :
- {"questions": [{"question": "...", "defaut": "valeur usuelle proposée"}]}  (3 questions au plus, courtes, en français)
- ou {"pret": true, "nom": "nom court du projet"} si tu peux modéliser sans rien demander.
Ne demande jamais ce qu'une norme fixe (ex. Torx T7) ni un détail esthétique."""
