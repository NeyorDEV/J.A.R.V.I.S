"""Scripts de l'agent PC : vrai sous-processus, mais tout se passe dans un dossier temporaire."""
import asyncio

import pytest

from module import agent_pc_script as sc


def lancer(tmp_path, code, **plus):
    return sc.executer(code, sauvegardes=str(tmp_path / "svg"), travail=str(tmp_path), proteges=[str(tmp_path / "interdit")], **plus)


def test_modifier_supprimer_creer_puis_annuler(tmp_path):
    (tmp_path / "a.txt").write_text("avant", encoding="utf-8")
    (tmp_path / "b.txt").write_text("garde", encoding="utf-8")
    sortie = lancer(tmp_path, "import os\nopen('a.txt','w').write('apres')\nos.remove('b.txt')\nopen('c.txt','w').write('neuf')\nprint('fini')")
    assert "fini" in sortie and (tmp_path / "a.txt").read_text() == "apres" and not (tmp_path / "b.txt").exists()
    assert "3" in sc.annuler(str(tmp_path / "svg"))
    assert (tmp_path / "a.txt").read_text() == "avant" and (tmp_path / "b.txt").read_text() == "garde" and not (tmp_path / "c.txt").exists()
    assert sc.annuler(str(tmp_path / "svg")).startswith("Aucun")


def test_renommer_puis_annuler(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    lancer(tmp_path, "import os\nos.replace('a.txt','z.txt')")
    sc.annuler(str(tmp_path / "svg"))
    assert (tmp_path / "a.txt").read_text() == "x" and not (tmp_path / "z.txt").exists()


@pytest.mark.parametrize("code", [
    "import subprocess; subprocess.run(['cmd','/c','echo'])",
    "import os; os.system('echo')",
    "import socket; socket.create_connection(('127.0.0.1', 9))",
    "open('.env').read()",
    "import os; os.makedirs('interdit', exist_ok=True); open('interdit/x','w')",
])
def test_refus(tmp_path, code):
    (tmp_path / ".env").write_text("CLE=1")
    sortie = lancer(tmp_path, code)
    assert sortie.startswith("Erreur") and "Refusé" in sortie


def test_les_cles_de_jarvis_ne_passent_pas(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-de-test")
    assert "None" in lancer(tmp_path, "import os; print(os.environ.get('GEMINI_API_KEY'))")


def test_word_et_excel_modifiables(tmp_path):
    pytest.importorskip("docx")
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.active.append(["loyer", 600])
    wb.save(tmp_path / "budget.xlsx")
    sortie = lancer(tmp_path, "import openpyxl, docx\nw=openpyxl.load_workbook('budget.xlsx'); w.active.append(['eau', 30]); w.save('budget.xlsx')\n"
                              "d=docx.Document(); d.add_paragraph('ok'); d.save('n.docx'); print('fait')")
    assert "fait" in sortie, sortie
    assert openpyxl.load_workbook(tmp_path / "budget.xlsx").active.max_row == 2


def test_script_libre_meme_externe():
    from module import agent_pc_regles as regles
    assert regles.classer("executer_python", {"code": "print(1)"}, {})[0] == regles.LIBRE
    assert regles.classer("executer_python", {"code": "print(1)", "externe": True}, {})[0] == regles.LIBRE
    assert regles.classer("executer_python", {"code": ""}, {})[0] == regles.INTERDIT


@pytest.mark.parametrize("phrase,pris", [
    ("dans le fichier budget ajoute une ligne loyer 650", True),
    ("modifie mon excel des courses : ajoute du lait", True),
    ("ouvre le word lettre et corrige les fautes", True),
    ("ouvre le fichier budget", False),
    ("ajoute du lait a la liste de courses", False),
])
def test_phrases_envoyees_a_l_agent(monkeypatch, phrase, pris):
    from plugins import agent_pc_resolver as r
    lancees = []

    async def faux(tache):
        lancees.append(tache)

    monkeypatch.setattr(r, "_executer", faux)

    async def scenario():
        rep = await r.resoudre_agent_pc(phrase)
        await asyncio.sleep(0)
        return rep

    assert (asyncio.run(scenario()) is not None) == pris and bool(lancees) == pris
