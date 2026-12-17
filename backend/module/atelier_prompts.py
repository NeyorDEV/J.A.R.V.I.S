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
- une constante peut être bornée par un commentaire sur sa ligne : `LARGEUR = 40.0  # plage 20-80` (mm). Fais-le quand certaines valeurs casseraient la pièce.
- les dimensions dérivées se calculent dans build() à partir des constantes, jamais en dur : un curseur ne doit pas casser la pièce.
- assemblage de plusieurs pièces : `import assemblage` fournit des contraintes qui suivent les cotes : poser_sur(piece, base, jeu=0.0), centrer_sur(piece, ref, axes="xy"),
  coaxial(piece, ref, axe="z"), a_cote(piece, ref, axe="x", jeu=0.2), placer(piece, x, y, z), fusionner([pieces]) ; chacune rend une copie déplacée. Un JEU de 0,2 mm entre pièces mobiles
  est une constante. Rends fusionner([...]) à la fin de build().
- pas de print, pas de main. Réponds avec le code seul dans un bloc ```python."""

CONSIGNE_QUESTIONS = """Tu prépares la modélisation 3D d'un objet. Décide si une cote ESSENTIELLE manque (une cote que tu ne peux pas
déduire d'une norme ou d'un usage courant). Réponds par un JSON seul, sans texte autour :
- {"questions": [{"question": "...", "defaut": "valeur usuelle proposée"}]}  (3 questions au plus, courtes, en français)
- ou {"pret": true, "nom": "nom court du projet"} si tu peux modéliser sans rien demander.
Ne demande jamais ce qu'une norme fixe (ex. Torx T7) ni un détail esthétique."""
