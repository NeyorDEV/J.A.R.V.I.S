"""atelier_3mf.py — export 3MF (format des slicers modernes : unités en millimètres, un seul fichier) à partir du STL d'une version.
Écrit à la main (un zip de trois fichiers XML) : ni lxml ni trimesh côté JARVIS."""
import zipfile
from pathlib import Path

from module.atelier_import import lire_stl

_TYPES = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
_RELS = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def ecrire_3mf(stl: Path, sortie: Path) -> Path:
    """Convertit le STL en 3MF (sommets confondus fusionnés) ; ImportImpossible si le STL est illisible."""
    index, sommets, faces = {}, [], []
    for tri in lire_stl(stl, max_triangles=2_000_000):
        f = []
        for p in tri:
            cle = tuple(round(c, 4) for c in p)
            if cle not in index:
                index[cle] = len(sommets)
                sommets.append(cle)
            f.append(index[cle])
        if len(set(f)) == 3:
            faces.append(f)
    v = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in sommets)
    t = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in faces)
    modele = ('<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
              f'<resources><object id="1" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object></resources>'
              '<build><item objectid="1"/></build></model>')
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("3D/3dmodel.model", modele)
    return Path(sortie)
