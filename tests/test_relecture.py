"""Commandes longues et relecture par un second modèle. La commande PowerShell réelle ne fait que dormir ou écrire."""
import asyncio
import sys
from types import SimpleNamespace

import pytest

pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxModele, FauxSysteme
from module.agent_pc import AgentPC
from module.agent_pc_outils import OutilsPC
from module.agent_pc_systeme import SystemeReel
from module.relecture import relire


def outils(systeme):
    async def confirmer(q):
        return True
    return OutilsPC(systeme, confirmer, lambda ev, **d: None)


@pytest.mark.parametrize("demande,attendu", [(None, 60), (300, 300), (99999, 900), (1, 5)])
def test_delai_de_commande_borne(demande, attendu):
    s = FauxSysteme()
    asyncio.run(outils(s).executer("executer_commande", {"cmd": "Get-Date", **({} if demande is None else {"delai_s": demande})}))
    assert s.delai == attendu


@pytest.mark.skipif(sys.platform != "win32", reason="PowerShell Windows")
def test_commande_coupee_au_delai_ou_a_l_arret():
    assert "délai" in SystemeReel().powershell("Start-Sleep 30", 2)
    assert "arrêt demandé" in SystemeReel().powershell("Start-Sleep 30", 60, lambda: True)
    assert SystemeReel().powershell("Write-Output bonjour", 30) == "bonjour"


def agent(scenario, avis):
    demandes = []

    async def relecteur(tache, travail):
        demandes.append(travail)
        return avis
    s = FauxSysteme(dossiers=["C:\\Users\\a"])
    modele = FauxModele(scenario)
    return AgentPC(outils(s), modele, ["m"], relecteur=relecteur), modele, demandes


def test_le_relecteur_renvoie_une_fois_au_travail():
    scenario = [("ecrire_fichier", {"chemin": "C:\\Users\\a\\n.txt", "texte": "x"}), ("terminer", {"resume": "fait"}), ("terminer", {"resume": "corrigé"})]
    a, modele, demandes = agent(scenario, "il manque la date")
    assert asyncio.run(a.executer("écris la date")) == "corrigé" and len(demandes) == 1 and "ecrire_fichier" in demandes[0]
    assert "il manque la date" in modele.dernier_resultat()


def test_pas_de_relecture_si_rien_n_est_modifie():
    a, modele, demandes = agent([("liste_fenetres", {}), ("terminer", {"resume": "vu"})], "non")
    assert asyncio.run(a.executer("regarde")) == "vu" and demandes == []


@pytest.mark.parametrize("reponse,attendu", [("OK", ""), ("« OK »", ""), ("Le total est faux.", "Le total est faux.")])
def test_verdict(reponse, attendu):
    async def generer(**k):
        return SimpleNamespace(text=reponse)
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generer)))
    assert asyncio.run(relire(client, "m", "d", "t")) == attendu
    assert asyncio.run(relire(None, "m", "d", "t")) == ""   # relecteur en panne : on laisse passer


def test_script_python_coupe_a_l_arret_et_au_delai(tmp_path):
    from module import agent_pc_script as sc
    options = {"sauvegardes": str(tmp_path / "svg"), "travail": str(tmp_path), "proteges": []}
    assert "arrêt demandé" in sc.executer("import time; time.sleep(30)", arret=lambda: True, **options)
    assert "délai" in sc.executer("import time; time.sleep(30)", delai_s=2, **options)


def test_le_mode_developpeur_peut_lire_et_ecrire_les_tests():
    from module import dev_lecture
    from plugins import developer_resolver as dev
    assert dev._chemin_projet("tests/test_relecture.py") and dev._chemin_projet("tests/../.env") is None
    assert "tests/test_relecture.py" in dev_lecture.chercher("def test_script_python_coupe", dev._chemin_projet, dev.ROOT_DIR)
