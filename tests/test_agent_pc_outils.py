"""Agent PC, tâche 3 : outils de l'étage 1 (classement, autorisation, journal), sur le faux bureau."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxSysteme
from core.dossiers import dossier_connu
from module.agent_pc_outils import OutilsPC


def run(coro):
    return asyncio.run(coro)


def fabrique(reponse=True, **options):
    systeme = FauxSysteme(**options)
    questions, journal = [], []

    async def confirmer(q):
        questions.append(q)
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    outils = OutilsPC(systeme, confirmer, lambda ev, **d: journal.append((ev, d)))
    return outils, systeme, questions, journal


def test_lecture_sans_autorisation():
    o, s, q, j = fabrique(fichiers={"C:\\a\\f.txt": "x"})
    r = run(o.executer("lister_dossier", {"chemin": "C:\\a"}))
    assert "f.txt" in r and q == []


def test_ecriture_autorisee_s_execute_et_se_journalise():
    o, s, q, j = fabrique(True, fichiers={"C:\\Users\\a\\f.txt": "contenu secret"}, dossiers=["C:\\Users\\b"])
    r = run(o.executer("deplacer", {"src": "C:\\Users\\a\\f.txt", "dst": "C:\\Users\\b"}))
    assert "C:\\Users\\b\\f.txt" in s.fichiers and not r.startswith(("Refusé", "Erreur"))
    assert len(q) == 1 and "f.txt" in q[0]
    assert j and "contenu secret" not in str(j)   # jamais le contenu des fichiers


def test_le_journal_ne_garde_pas_le_texte_ecrit():
    o, s, q, j = fabrique(True, dossiers=["C:\\Users\\a"])
    run(o.executer("ecrire_fichier", {"chemin": "C:\\Users\\a\\n.txt", "texte": "mot de passe 1234"}))
    assert s.fichiers["C:\\Users\\a\\n.txt"] == "mot de passe 1234" and "1234" not in str(j)


def test_ecriture_refusee_ne_fait_rien():
    o, s, q, j = fabrique(False, fichiers={"C:\\Users\\a\\f.txt": "x"}, dossiers=["C:\\Users\\b"])
    r = run(o.executer("deplacer", {"src": "C:\\Users\\a\\f.txt", "dst": "C:\\Users\\b"}))
    assert r.startswith("Refusé") and "C:\\Users\\a\\f.txt" in s.fichiers


@pytest.mark.parametrize("reponse", [Exception("délai"), None])
def test_delai_ou_erreur_de_confirmation_vaut_refus(reponse):
    o, s, q, j = fabrique(reponse, fichiers={"C:\\Users\\a\\f.txt": "x"}, dossiers=["C:\\Users\\b"])
    r = run(o.executer("deplacer", {"src": "C:\\Users\\a\\f.txt", "dst": "C:\\Users\\b"}))
    assert r.startswith("Refusé") and "C:\\Users\\a\\f.txt" in s.fichiers


def test_chemin_systeme_refuse_sans_demander():
    o, s, q, j = fabrique(True, fichiers={"C:\\Users\\a\\f.txt": "x"})
    r = run(o.executer("deplacer", {"src": "C:\\Users\\a\\f.txt", "dst": "C:\\Windows\\f.txt"}))
    assert r.startswith("Refusé") and q == [] and "C:\\Users\\a\\f.txt" in s.fichiers


def test_pas_de_suppression_definitive():
    o, s, q, j = fabrique(True, fichiers={"C:\\Users\\a\\f.txt": "x"})
    run(o.executer("mettre_a_la_corbeille", {"chemin": "C:\\Users\\a\\f.txt"}))
    assert s.corbeille_contenu["C:\\Users\\a\\f.txt"] == "x"   # récupérable : rien n'est détruit
    assert not any(n in dir(OutilsPC) for n in ("supprimer", "supprimer_definitivement", "effacer"))


def test_powershell_libre_et_interdit():
    o, s, q, j = fabrique(True)
    assert run(o.executer("executer_commande", {"cmd": "Get-Date"})).startswith("[faux]") and q == []
    r = run(o.executer("executer_commande", {"cmd": "Clear-RecycleBin"}))
    assert r.startswith("Refusé") and s.commandes == ["Get-Date"]
    run(o.executer("executer_commande", {"cmd": "Start-Process notepad"}))
    assert q == [] and s.commandes[-1] == "Start-Process notepad"   # plus de question par commande


def test_outil_inconnu_et_erreur_systeme():
    o, s, q, j = fabrique(True)
    assert run(o.executer("pirater", {})).startswith("Erreur")
    assert run(o.executer("lire_fichier", {"chemin": "C:\\Users\\nulle\\part.txt"})).startswith("Erreur")


def test_outils_uia_et_vision_indisponibles_sans_etage():
    o, s, q, j = fabrique(True)
    assert run(o.executer("voir_fenetre", {})).startswith("Impossible")
    assert run(o.executer("voir_ecran", {})).startswith("Impossible")


def test_dossiers_personnels_par_leur_nom():
    docs = dossier_connu("Documents")
    o, s, q, j = fabrique(fichiers={docs + "\\n.txt": "x"})
    assert "n.txt" in run(o.executer("lister_dossier", {"chemin": "Documents"}))


def test_ouvrir_et_fermer_une_appli():
    o, s, q, j = fabrique(True)
    run(o.executer("ouvrir_appli", {"nom": "bloc-notes"}))
    assert s.ouvertes == ["bloc-notes"]
    assert run(o.executer("ouvrir_appli", {"nom": "inconnue"})).startswith("Impossible")
