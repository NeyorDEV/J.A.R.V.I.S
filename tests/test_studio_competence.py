"""Studio, tâche 12 : promotion d'un projet en compétence (dossier data/skills redirigé vers un dossier temporaire)."""
import asyncio
import os
import shutil

import pytest

from module import skills
from module.studio_outils import OutilsDev
from module.studio_projets import Projets

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _faire(tmp_path, reponse=True):
    q = []

    async def confirmer(x):
        q.append(x)
        return reponse
    P = Projets(str(tmp_path / "sb"))
    n = P.creer("outil")
    comp = tmp_path / "skills"
    return OutilsDev(P, n, confirmer, lambda ev, **d: None, dossier_competences=str(comp)), q, comp


def run(o, outil, **a):
    return asyncio.run(o.executer(outil, a))


def _projet(o):
    run(o, "ecrire", chemin="main.py", texte="print('salut')\n")
    os.makedirs(os.path.join(o.dossier, ".deps"), exist_ok=True)
    with open(os.path.join(o.dossier, ".deps", "lourd.py"), "w") as f:
        f.write("x")


def test_copie_sans_git_ni_deps_et_skill_md_lisible(tmp_path, monkeypatch):
    o, q, comp = _faire(tmp_path)
    _projet(o)
    r = run(o, "promouvoir_competence", nom="compteur", description="Compte\ndes mots", declencheurs="compte les mots, nombre de mots")
    assert "NON approuvée" in r and len(q) == 1
    cible = comp / "compteur"
    assert (cible / "scripts" / "main.py").exists()
    assert not (cible / "scripts" / ".git").exists() and not (cible / "scripts" / ".deps").exists() and not (cible / "scripts" / ".gitignore").exists()
    monkeypatch.setattr(skills, "DOSSIER_SKILLS", str(comp))
    monkeypatch.setattr(skills, "_FICHIER_APPROBATIONS", str(comp / "_approbations.json"))
    s = skills.lister()
    assert "compteur" in s and s["compteur"]["script"] == "scripts/main.py" and s["compteur"]["description"] == "Compte des mots"
    assert skills.etat("compteur") == "non_approuve"   # jamais approuvée par le studio


def test_nom_existant_refuse(tmp_path):
    o, q, comp = _faire(tmp_path)
    _projet(o)
    (comp / "deja").mkdir(parents=True)
    assert run(o, "promouvoir_competence", nom="deja", description="x").startswith("Refusé")


@pytest.mark.parametrize("nom", ["../x", "A B", "", "x" * 60])
def test_nom_invalide_refuse(tmp_path, nom):
    o, q, comp = _faire(tmp_path)
    _projet(o)
    assert run(o, "promouvoir_competence", nom=nom, description="x").startswith("Refusé") and not comp.exists()


def test_script_hors_projet_ou_absent(tmp_path):
    o, q, comp = _faire(tmp_path)
    _projet(o)
    assert run(o, "promouvoir_competence", nom="a", description="x", script="../x.py").startswith("Refusé")
    assert run(o, "promouvoir_competence", nom="a", description="x", script="nope.py").startswith("Aucun")
    assert run(o, "promouvoir_competence", nom="a", description="x", script="main.txt").startswith("Refusé")


def test_refus_utilisateur_ne_copie_rien(tmp_path):
    o, q, comp = _faire(tmp_path, reponse=False)
    _projet(o)
    assert run(o, "promouvoir_competence", nom="a", description="x").startswith("Refusé") and not comp.exists()
