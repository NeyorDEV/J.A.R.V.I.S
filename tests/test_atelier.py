"""Atelier 3D : questions de cotes, génération en deux essais, réglage sans modèle, modification."""
import asyncio

import pytest

from module import atelier
from module.atelier_projets import Projets
from module.atelier_script import Resultat
from tests.atelier_faux import CUBE, FauxEffets, bloc, pret, questions


@pytest.fixture
def projets(tmp_path):
    return Projets(tmp_path / "atelier")


def run(c):
    return asyncio.run(c)


def test_extraire_code_retire_les_barrieres():
    assert atelier.extraire_code("blabla\n```python\nA = 1\n```\nfin") == "A = 1\n"
    assert atelier.extraire_code("A = 1\n") == "A = 1\n"
    assert atelier.extraire_code("") == ""


def test_questions_tronquees_a_trois(projets):
    f = FauxEffets([questions("a?", "b?", "c?", "d?"), bloc()], reponses_user=["1", "2", "3"])
    r = run(atelier.modeliser("un truc", f, projets))
    assert r["ok"] and len(f.questions_posees) == 3


def test_reponse_vide_retient_la_valeur_usuelle(projets):
    f = FauxEffets([questions("longueur ?"), bloc()], reponses_user=[""])
    run(atelier.modeliser("un truc", f, projets))
    assert "5 mm" in f.appels_modele[1][1]


def test_modeliser_enregistre_une_version(projets):
    f = FauxEffets([pret("mon cube"), bloc()])
    r = run(atelier.modeliser("un cube", f, projets))
    assert r == {"ok": True, "projet": "mon-cube", "version": 1, "message": r["message"]}
    assert projets.lire("mon-cube")[0].startswith("import trimesh")
    assert any(e.get("phase") for e in f.etats)


def test_deuxieme_essai_recoit_l_erreur(projets):
    f = FauxEffets([pret(), bloc(), bloc()], [Resultat(False, erreur="boum"), Resultat(True)])
    r = run(atelier.modeliser("un cube", f, projets))
    assert r["ok"] and len(f.appels_executer) == 2
    assert "boum" in f.appels_modele[2][1]


def test_echec_apres_deux_essais_n_enregistre_rien(projets):
    f = FauxEffets([pret(), bloc(), bloc()], [Resultat(False, erreur="a"), Resultat(False, erreur="b")])
    r = run(atelier.modeliser("un cube", f, projets))
    assert not r["ok"] and not projets.racine.exists() or not list(projets.racine.iterdir())


def test_code_interdit_n_est_pas_execute(projets):
    mauvais = "import os\ndef build():\n    return None\n"
    f = FauxEffets([pret(), bloc(mauvais), bloc(mauvais)])
    r = run(atelier.modeliser("un cube", f, projets))
    assert not r["ok"] and f.appels_executer == []


def test_cote_absurde_refusee_avant_execution(projets):
    gros = CUBE.replace("10.0", "10000.0")
    f = FauxEffets([pret(), bloc(gros), bloc(gros)])
    r = run(atelier.modeliser("un cube", f, projets))
    assert not r["ok"] and f.appels_executer == []


def test_reponse_sans_code_echoue_proprement(projets):
    f = FauxEffets([pret(), "désolé, je ne sais pas", "toujours pas"])
    r = run(atelier.modeliser("un cube", f, projets))
    assert not r["ok"] and f.appels_executer == []


def test_json_invalide_une_seule_relance(projets):
    f = FauxEffets(["pas du json", pret(), bloc()])
    assert run(atelier.modeliser("un cube", f, projets))["ok"]


def _projet_cube(projets):
    f = FauxEffets([pret("cube"), bloc()])
    run(atelier.modeliser("un cube", f, projets))
    return "cube"


def test_regler_sans_modele(projets):
    nom = _projet_cube(projets)
    f = FauxEffets([])
    r = atelier.regler(nom, {"SIDE": 20}, f, projets)
    assert r["ok"] and r["version"] == 2 and f.appels_modele == []
    assert "SIDE = 20" in projets.lire(nom)[0]


def test_regler_echec_garde_la_version_courante(projets):
    nom = _projet_cube(projets)
    f = FauxEffets([], [Resultat(False, erreur="x")])
    assert not atelier.regler(nom, {"SIDE": 20}, f, projets)["ok"]
    assert [v["n"] for v in projets.versions(nom)] == [1]
    assert not atelier.regler(nom, {"SIDE": 0}, f, projets)["ok"]
    assert [v["n"] for v in projets.versions(nom)] == [1]


def test_modifier_cree_une_version_de_plus(projets):
    nom = _projet_cube(projets)
    f = FauxEffets([bloc(CUBE.replace("10.0", "12.0"))])
    r = run(atelier.modifier(nom, "plus grand", f, projets))
    assert r["ok"] and r["version"] == 2
    assert "SIDE = 10.0" in f.appels_modele[0][1]  # le modèle reçoit le code courant
