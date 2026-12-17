"""Atelier 3D : points de la conception ajoutés le 16/12 (secours Groq, question reposée, plafond mémoire, plein écran)."""
import asyncio
import os
from types import SimpleNamespace

import pytest

import core.shared as shared
from module import atelier, atelier_script as sc, atelier_ws
from module.atelier_effets import EffetsReels
from module.atelier_projets import Projets
from tests.atelier_faux import CUBE, FauxEffets, bloc, pret, questions


def run(c):
    return asyncio.run(c)


@pytest.fixture
def projets(tmp_path):
    return Projets(tmp_path / "atelier")


# ── Secours Groq ──
def _client(reponse=None, erreur=None, vus=None):
    def create(**k):
        if vus is not None:
            vus.append(k)
        if erreur:
            raise erreur
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reponse))])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)),
                           models=SimpleNamespace(generate_content=create))


def test_groq_prend_le_relais_quand_gemini_tombe(monkeypatch):
    vus = []
    monkeypatch.setattr(shared, "client", _client(erreur=OSError("503")), raising=False)
    monkeypatch.setattr(shared, "groq_client", _client("code de secours", vus=vus), raising=False)
    assert EffetsReels("").modele("consigne", "demande") == "code de secours"
    assert "consigne" in vus[0]["messages"][0]["content"]


def test_pas_de_groq_pour_des_photos(monkeypatch):
    pytest.importorskip("google.genai")   # absent de la CI
    monkeypatch.setattr(shared, "client", None, raising=False)
    monkeypatch.setattr(shared, "groq_client", _client("non"), raising=False)
    with pytest.raises(RuntimeError, match="Gemini"):
        EffetsReels("").modele("c", "d", images=[b"j"])


def test_sans_aucun_moteur(monkeypatch):
    monkeypatch.setattr(shared, "client", None, raising=False)
    monkeypatch.setattr(shared, "groq_client", None, raising=False)
    with pytest.raises(RuntimeError):
        EffetsReels("").modele("c", "d")


# ── Question reposée ──
@pytest.mark.parametrize("mauvaise", ["il fait beau aujourd'hui", "0", "moins 5", "900 millimètres", "-3 mm"])
def test_reponse_absurde_ou_hors_sujet_question_reposee(projets, mauvaise):
    f = FauxEffets([questions("longueur ?"), bloc()], reponses_user=[mauvaise, "30 mm"])
    run(atelier.modeliser("un truc", f, projets))
    assert len(f.questions_posees) == 2 and "30 mm" in f.appels_modele[1][1] and f"-> {mauvaise}" not in f.appels_modele[1][1]


def test_deux_reponses_absurdes_donnent_la_valeur_usuelle(projets):
    f = FauxEffets([questions("longueur ?"), bloc()], reponses_user=["bof", "0"])
    run(atelier.modeliser("un truc", f, projets))
    assert len(f.questions_posees) == 2 and "valeur usuelle retenue : 5 mm" in f.appels_modele[1][1]


@pytest.mark.parametrize("bonne", ["30", "30,5 mm", "vingt millimètres", "M8", "peu importe", "je ne sais pas", "par défaut"])
def test_reponse_correcte_sans_relance(projets, bonne):
    f = FauxEffets([questions("longueur ?"), bloc()], reponses_user=[bonne])
    run(atelier.modeliser("un truc", f, projets))
    assert len(f.questions_posees) == 1


def test_question_sans_mesure_accepte_un_mot(projets):
    q = '{"questions": [{"question": "avec ou sans couvercle ?", "defaut": "avec"}]}'
    f = FauxEffets([q, bloc()], reponses_user=["sans"])
    run(atelier.modeliser("un support", f, projets))
    assert len(f.questions_posees) == 1 and "sans" in f.appels_modele[1][1]


# ── Plafond mémoire du script ──
@pytest.mark.skipif(not os.environ.get("PY_CAO") or os.name != "nt", reason="PY_CAO et Windows")
def test_le_script_ne_peut_pas_manger_toute_la_memoire(tmp_path):
    gourmand = "import numpy as np\nimport trimesh\ndef build():\n    a = np.ones(700_000_000)\n    return trimesh.creation.box()\n"   # 5,6 Go
    r = sc.executer_script(gourmand, tmp_path / "g", os.environ["PY_CAO"])
    assert not r.ok and "MemoryError" in r.erreur
    assert sc.executer_script(CUBE, tmp_path / "c", os.environ["PY_CAO"]).ok


# ── Plein écran ──
def test_ouvrir_l_atelier_passe_en_plein_ecran(projets):
    run(atelier.lancer("un cube", FauxEffets([pret("cube"), bloc()]), projets))
    f = FauxEffets([])
    run(atelier_ws.gerer({"type": "atelier_ouvrir", "projet": "cube"}, f, projets))
    assert f.etats[-1]["plein_ecran"] is True
