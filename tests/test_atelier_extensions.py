"""Atelier 3D : bibliothèque de pièces, bornes de cotes, vérification sur rendus, import STL, copie de projet, verdict d'impression, commandes vocales."""
import asyncio
import struct
from pathlib import Path

import pytest

from module import atelier, atelier_bibliotheque as bib, atelier_comparer, atelier_import as imp, atelier_script as sc
from module.atelier_projets import Projets
from tests.atelier_faux import CUBE, STATS, FauxEffets, bloc

VENV = Path(__file__).resolve().parents[1] / "data" / "atelier" / "venv" / "Scripts" / "python.exe"


def run(c):
    return asyncio.run(c)


@pytest.fixture
def projets(tmp_path):
    return Projets(tmp_path / "atelier")


# ── Bibliothèque ──
@pytest.mark.parametrize("phrase,nom", [("un engrenage", "engrenage"), ("modélise une boîte", "boitier"), ("des rondelles", "rondelle"),
                                          ("une vis puis un écrou", "vis"), ("un pignon de 20 dents", "engrenage")])
def test_bibliotheque_reconnait_la_piece(phrase, nom):
    assert bib.trouver(phrase)[0] == nom


@pytest.mark.parametrize("phrase", ["un support de téléphone", "un visage", "une avis"])
def test_bibliotheque_ignore_le_reste(phrase):
    assert bib.trouver(phrase) is None


def test_chaque_piece_de_la_bibliotheque_est_acceptee_par_le_controle():
    for _, nom, code in bib.PIECES:
        assert sc.verifier_code(code) == [], nom
        assert sc.lire_constantes(code), nom


def test_piece_sans_cote_sort_sans_appel_au_modele(projets):
    f = FauxEffets([])   # aucune réponse du modèle : tout appel lèverait IndexError
    r = run(atelier.lancer("un engrenage", f, projets))
    assert r["ok"] and r["sur"] and not f.appels_modele
    assert projets.lire(r["projet"])[0] == bib.ENGRENAGE


def test_piece_avec_cotes_donne_la_base_au_modele(projets):
    f = FauxEffets(['{"pret": true, "nom": "engrenage"}', bloc(), '{"conforme": true}'])
    r = run(atelier.lancer("un engrenage de 30 dents", f, projets))
    assert r["ok"] and not r.get("sur")
    assert "Base éprouvée" in f.appels_modele[1][1] and "DENTS" in f.appels_modele[1][1]


# ── Cotes bornées ──
BORNEE = "import trimesh\nLARGEUR = 40.0  # plage 20-80\nNB = 3  # plage 2-6\ndef build():\n    return trimesh.creation.box(extents=[LARGEUR, 5, 5])\n"


def test_plages_lues_et_imposees():
    assert sc.lire_plages(BORNEE) == {"LARGEUR": (20.0, 80.0), "NB": (2.0, 6.0)}
    assert "LARGEUR = 60.0  # plage 20-80" in sc.remplacer_constantes(BORNEE, {"LARGEUR": 60})
    with pytest.raises(ValueError, match="accepte de 20 à 80"):
        sc.remplacer_constantes(BORNEE, {"LARGEUR": 100})


def test_le_panneau_recoit_les_bornes_du_modele(projets):
    p = projets.creer("bornee")
    projets.enregistrer(p, BORNEE, _stl(projets), dict(STATS))
    cotes = atelier.etat_atelier(p, projets)["cotes"]
    assert (cotes["LARGEUR"]["min"], cotes["LARGEUR"]["max"]) == (20.0, 80.0)


def _stl(projets):
    f = projets.racine / "t.stl"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(b"solid")
    return f


# ── Vérification sur rendus ──
def test_verification_corrige_une_fois_si_non_conforme(projets):
    f = FauxEffets(['{"pret": true, "nom": "support"}', bloc(), '{"conforme": false, "corrections": "ajoute un trou"}', bloc(CUBE.replace("10.0", "12.0")), '{"conforme": true}'])
    r = run(atelier.lancer("un support", f, projets))
    assert r["ok"] and r["version"] == 2 and "Vérifiée sur des rendus" in r["message"]
    assert "ajoute un trou" in f.appels_modele[3][1] and "un support" in f.appels_modele[3][1]


def test_verification_en_panne_ne_fait_pas_echouer_la_piece(projets):
    f = FauxEffets(['{"pret": true, "nom": "support"}', bloc()])   # plus de réponse pour la comparaison
    r = run(atelier.lancer("un support", f, projets))
    assert r["ok"] and r["version"] == 1


def test_sans_rendu_pas_de_verification(projets):
    f = FauxEffets(['{"pret": true, "nom": "support"}', bloc()])
    f.sans_rendu = True
    r = run(atelier_comparer.affiner(run(atelier.modeliser("un support", f, projets))["projet"], [], f, projets, tours=2, demande="un support"))
    assert r == {"tours": 0, "conforme": False}


# ── Import STL ──
def _stl_binaire(chemin: Path, triangles):
    chemin.write_bytes(b"\0" * 80 + struct.pack("<I", len(triangles)) + b"".join(struct.pack("<12fH", 0, 0, 0, *sum(t, ()), 0) for t in triangles))


TETRAEDRE = [((0, 0, 0), (10, 0, 0), (0, 10, 0)), ((0, 0, 0), (0, 0, 10), (10, 0, 0)), ((0, 0, 0), (0, 10, 0), (0, 0, 10)), ((10, 0, 0), (0, 0, 10), (0, 10, 0))]


def test_import_stl_binaire_donne_un_script_valide(tmp_path):
    _stl_binaire(tmp_path / "tetra.stl", TETRAEDRE)
    code = imp.code_depuis_stl(tmp_path / "tetra.stl")
    assert sc.verifier_code(code) == [] and "FACES" in code and sc.lire_constantes(code) == {}


def test_import_stl_ascii(tmp_path):
    (tmp_path / "a.stl").write_text("solid a\n" + "".join(f"facet normal 0 0 0\nouter loop\n" + "".join(f"vertex {x} {y} {z}\n" for x, y, z in t) + "endloop\nendfacet\n" for t in TETRAEDRE) + "endsolid a\n")
    assert len(imp.lire_stl(tmp_path / "a.stl")) == 4


def test_import_refuse_un_fichier_illisible_ou_trop_gros(tmp_path, monkeypatch):
    (tmp_path / "x.stl").write_text("n'importe quoi")
    with pytest.raises(imp.ImportImpossible):
        imp.lire_stl(tmp_path / "x.stl")
    monkeypatch.setattr(imp, "MAX_TRIANGLES", 2)
    _stl_binaire(tmp_path / "t.stl", TETRAEDRE)
    with pytest.raises(imp.ImportImpossible, match="trop détaillé"):
        imp.lire_stl(tmp_path / "t.stl")


def test_trouver_fichier_par_mots(tmp_path):
    (tmp_path / "Support Téléphone v2.stl").write_bytes(b"")
    (tmp_path / "autre.stl").write_bytes(b"")
    assert imp.trouver_fichier("support telephone", [tmp_path, None]).name == "Support Téléphone v2.stl"
    assert imp.trouver_fichier("introuvable", [tmp_path]) is None


def test_importer_cree_le_projet(tmp_path, projets):
    _stl_binaire(tmp_path / "tetra.stl", TETRAEDRE)
    f = FauxEffets([])
    r = run(atelier.importer(tmp_path / "tetra.stl", f, projets))
    assert r["ok"] and r["projet"] == "tetra" and atelier.projet_courant == "tetra" and f.etats[-1]["projet"] == "tetra"
    assert "SOMMETS" in projets.lire("tetra")[0]


# ── Projets : chercher et dupliquer ──
def test_chercher_et_dupliquer(projets):
    a = projets.creer("boitier")
    projets.enregistrer(a, CUBE, _stl(projets), dict(STATS))
    projets.enregistrer(a, CUBE.replace("10.0", "20.0"), _stl(projets), dict(STATS))
    assert projets.chercher("le boîtier") == "boitier" and projets.chercher("vis") is None and projets.chercher("de la") is None
    b = projets.dupliquer("boitier", "boitier")
    assert b == "boitier-2" and "20.0" in projets.lire(b)[0] and [v["n"] for v in projets.versions(b)] == [1] and len(projets.versions("boitier")) == 2


# ── Verdicts d'impression ──
@pytest.mark.parametrize("imp_,dims,pieces,attendu", [
    ({"surplomb_pct": 2.0, "meilleure_pct": 2.0, "meilleure": "telle quelle"}, [10, 10, 10], 1, "sans supports"),
    ({"surplomb_pct": 30.0, "meilleure_pct": 5.0, "meilleure": "retournée tête en bas"}, [10, 10, 10], 1, "Mieux vaut la poser retournée tête en bas"),
    ({"surplomb_pct": 30.0, "meilleure_pct": 29.0, "meilleure": "x"}, [250, 10, 10], 3, "Prévoyez des supports"),
])
def test_verdict_impression(imp_, dims, pieces, attendu):
    phrase = atelier.phrase_impression({"impression": imp_, "dims": dims, "pieces": pieces})
    assert attendu in phrase and (("220" in phrase) == (dims[0] > 220)) and (("3 morceaux" in phrase) == (pieces == 3))


def test_verdict_sans_analyse_et_dimensions():
    assert "Je n'ai pas cette analyse" in atelier.phrase_impression({})
    assert atelier.phrase_dimensions({"dims": [40, 30, 12], "volume": 14400}) == "La pièce mesure 40.0 par 30.0 par 12.0 millimètres, pour 14.4 centimètres cubes."


@pytest.mark.skipif(not VENV.exists(), reason="venv de l'atelier absent (CI)")
def test_les_pieces_de_la_bibliotheque_sortent_fermees_avec_leur_analyse(tmp_path):
    for _, nom, code in bib.PIECES:
        r = sc.executer_script(code, tmp_path / nom, str(VENV))
        assert r.ok, (nom, r.erreur)
        assert r.stats["pieces"] == 1 and 0 <= r.stats["impression"]["surplomb_pct"] <= 100, nom
        assert r.stats["impression"]["meilleure_pct"] <= r.stats["impression"]["surplomb_pct"]


# ── Export 3MF ──
def test_export_3mf_est_un_zip_valide(tmp_path, projets):
    import zipfile
    import xml.etree.ElementTree as ET
    _stl_binaire(tmp_path / "t.stl", TETRAEDRE)
    p = projets.creer("tetra")
    projets.enregistrer(p, CUBE, tmp_path / "t.stl", dict(STATS))
    out = projets.exporter(p, 1, tmp_path / "sortie", "3mf")
    assert out.name == "tetra-v1.3mf" and projets.exporter(p, 1, tmp_path / "sortie", "3mf").name == "tetra-v1-2.3mf"
    with zipfile.ZipFile(out) as z:
        assert sorted(z.namelist()) == ["3D/3dmodel.model", "[Content_Types].xml", "_rels/.rels"]
        racine = ET.fromstring(z.read("3D/3dmodel.model"))
    ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    assert racine.get("unit") == "millimeter" and len(racine.findall(".//m:vertex", ns)) == 4 and len(racine.findall(".//m:triangle", ns)) == 4


# ── Assemblage ──
ASSEMBLAGE = '''import assemblage
import trimesh

SOCLE = 10.0
HAUT = 20.0
JEU = 0.2


def build():
    socle = trimesh.creation.box(extents=[40, 40, SOCLE])
    tige = trimesh.creation.cylinder(radius=5, height=HAUT, sections=32)
    tige = assemblage.coaxial(assemblage.poser_sur(tige, socle, jeu=-0.1), socle)
    cote = assemblage.a_cote(trimesh.creation.box(extents=[10, 10, 10]), socle, axe="x", jeu=JEU)
    return assemblage.fusionner([socle, tige, cote])
'''


def test_le_controle_accepte_assemblage_et_refuse_le_reste():
    assert sc.verifier_code(ASSEMBLAGE) == []
    assert sc.verifier_code("import assemblage_pirate\ndef build():\n    pass\n")


@pytest.mark.skipif(not VENV.exists(), reason="venv de l'atelier absent (CI)")
def test_assemblage_pose_et_place_vraiment(tmp_path):
    r = sc.executer_script(ASSEMBLAGE, tmp_path / "a", str(VENV))
    assert r.ok, r.erreur
    # socle 40 de large + 0,2 de jeu + cube de 10 ; tige posée sur le socle (hauteur 10 + 20 - 0,1 de recouvrement)
    assert r.stats["dims"][0] == pytest.approx(50.2, abs=0.01) and r.stats["dims"][2] == pytest.approx(29.9, abs=0.01)
    plus_haut = sc.executer_script(ASSEMBLAGE.replace("SOCLE = 10.0", "SOCLE = 15.0"), tmp_path / "b", str(VENV))
    assert plus_haut.stats["dims"][2] == pytest.approx(34.9, abs=0.01)   # la tige suit le socle


# ── Modèle organique (service externe) ──
class _Rep:
    def __init__(self, code=200, json_=None, lignes=(), contenu=b""):
        self.status_code, self._json, self._lignes, self.content = code, json_, lignes, contenu

    def json(self):
        return self._json

    def iter_lines(self, decode_unicode=True):
        return iter(self._lignes)


class _Http:
    def __init__(self, glb=b"x" * 200, echec_generate=False):
        self.appels, self.glb, self.echec = [], glb, echec_generate

    def post(self, url, **kw):
        self.appels.append(("POST", url))
        if url.endswith("/upload"):
            return _Rep(json_=["/tmp/photo.jpg"])
        return _Rep(json_={"event_id": "e1"})

    def get(self, url, **kw):
        self.appels.append(("GET", url))
        if url.endswith("/e1") and "/preprocess/" in url:
            return _Rep(lignes=["event: complete", 'data: [{"path": "/tmp/propre.png"}]'])
        if url.endswith("/e1"):
            if self.echec:
                return _Rep(lignes=["event: error", "data: null"])
            return _Rep(lignes=["event: complete", 'data: [{"path": "/tmp/m.obj", "url": "https://x/m.obj"}, {"path": "/tmp/m.glb", "url": "https://x/m.glb"}]'])
        return _Rep(contenu=self.glb)


def test_image3d_enchaine_envoi_preprocess_generate_telechargement():
    from module import atelier_image3d as i3d
    http = _Http()
    assert i3d.generer(b"jpg", http) == b"x" * 200
    urls = [u for _, u in http.appels]
    assert urls[0].endswith("/upload") and urls[1].endswith("/call/preprocess") and "/call/preprocess/" in urls[2] and urls[3].endswith("/call/generate") and urls[-1] == "https://x/m.glb"
    assert all(u.startswith(i3d.HOTE) or u == "https://x/m.glb" for _, u in http.appels)   # rien n'est envoyé ailleurs


def test_image3d_erreur_du_service_se_dit():
    from module import atelier_image3d as i3d
    with pytest.raises(i3d.Image3DImpossible, match="saturée"):
        i3d.generer(b"jpg", _Http(echec_generate=True))

    class Coupe:
        def post(self, *a, **k):
            raise ConnectionError("hors ligne")
    with pytest.raises(i3d.Image3DImpossible, match="injoignable"):
        i3d.generer(b"jpg", Coupe())


def test_organique_importe_le_maillage_recu(tmp_path, projets):
    _stl_binaire(tmp_path / "recu.stl", TETRAEDRE)
    f = FauxEffets([])
    f.image_vers_stl = lambda photo: tmp_path / "recu.stl"
    r = run(atelier.organique(b"jpg", f, projets))
    assert r["ok"] and r["projet"] == "objet-organique" and "service externe" in r["message"] and not (tmp_path / "recu.stl").exists()


def test_organique_service_en_panne(projets):
    from module import atelier_image3d as i3d

    def panne(photo):
        raise i3d.Image3DImpossible("Le service est injoignable (ConnectionError).")
    f = FauxEffets([])
    f.image_vers_stl = panne
    r = run(atelier.organique(b"jpg", f, projets))
    assert not r["ok"] and "injoignable" in r["message"]


@pytest.mark.skipif(not VENV.exists(), reason="venv de l'atelier absent (CI)")
def test_conversion_simplifie_un_gros_maillage(tmp_path):
    import subprocess
    script = tmp_path / "essai.py"
    script.write_text("import trimesh\ntrimesh.creation.icosphere(subdivisions=5).export('grosse.stl')\n")
    subprocess.run([str(VENV), str(script)], cwd=tmp_path, check=True)   # 20 480 triangles
    p = subprocess.run([str(VENV), "-I", str(Path(atelier_convert_chemin())), "grosse.stl", "petite.stl", "3000"], cwd=tmp_path, capture_output=True, text=True, check=True)
    assert 100 < int(p.stdout.strip().splitlines()[-1]) <= 3000 and (tmp_path / "petite.stl").exists()


def atelier_convert_chemin():
    return Path(__file__).resolve().parents[1] / "backend" / "module" / "atelier_convert.py"
