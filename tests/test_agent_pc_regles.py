"""Agent PC, tâche 1 : classement pur des actions (libre / autoriser / interdit), chemins interdits, PowerShell, champs secrets."""
import sys

import pytest

import core.shared as shared
from core.dossiers import dossier_connu
from module import agent_pc_regles as R


@pytest.mark.parametrize("outil", ["lister_dossier", "chercher_fichiers", "lire_fichier", "info_systeme", "liste_fenetres", "liste_processus", "lire_presse_papiers"])
def test_lecture_est_libre(outil):
    assert R.classer(outil, {"chemin": "C:\\Users\\x"}, {})[0] == "libre"


def test_ecriture_demande_autorisation_et_nomme_source_et_destination():
    v, phrase = R.classer("deplacer", {"src": "C:\\a\\f.txt", "dst": "C:\\b"}, {})
    assert v == "autoriser" and "f.txt" in phrase and "C:\\b" in phrase
    for outil in ("copier", "renommer", "mettre_a_la_corbeille", "ecrire_fichier", "fermer_appli", "ouvrir_appli", "creer_dossier"):
        assert R.classer(outil, {"src": "C:\\a", "dst": "C:\\b", "chemin": "C:\\a", "nom": "x", "nouveau_nom": "y"}, {})[0] == "autoriser"


@pytest.mark.skipif(sys.platform != "win32", reason="chemins Windows : l'agent PC ne tourne que sous Windows")
def test_chemins_systeme_et_projet_refuses():
    for chemin in ("C:\\Windows\\x", "C:\\Program Files\\x", "C:\\Program Files (x86)\\x", "C:\\ProgramData\\x", "C:\\", shared.RACINE_PROJET + "\\backend\\a.py"):
        assert R.chemin_interdit(chemin), chemin
    assert R.chemin_interdit(dossier_connu("Documents") + "\\rapport.txt") == ""
    assert R.chemin_interdit(dossier_connu("Documents") + "\\Été\\café.txt") == ""


def test_ecriture_vers_un_chemin_interdit_est_refusee_sans_demander():
    assert R.classer("deplacer", {"src": "C:\\a\\f.txt", "dst": "C:\\Windows\\f.txt"}, {})[0] == "interdit"
    assert R.classer("ecrire_fichier", {"chemin": shared.RACINE_PROJET + "\\main.py", "texte": "x"}, {})[0] == "interdit"


def test_saisie_dans_champ_secret_interdite():
    assert R.classer("saisir", {"ref": 3, "texte": "x"}, {"champ_secret": True})[0] == "interdit"
    assert R.champ_secret("Mot de passe") and R.champ_secret("Code de sécurité") and R.champ_secret("Nom", est_mot_de_passe=True)
    assert not R.champ_secret("Nom du fichier")


def test_fenetre_sensible_interdit_clic_et_saisie():
    ctx = {"fenetre": "Mon espace banque - Crédit Agricole"}
    for outil in ("cliquer", "saisir", "cliquer_xy"):
        assert R.classer(outil, {}, ctx)[0] == "interdit"


def test_bouton_qui_engage():
    assert R.classer("cliquer", {"ref": 1}, {"nom_cible": "Envoyer"})[0] == "autoriser"
    assert R.classer("cliquer", {"ref": 1}, {"nom_cible": "Confirmer"})[0] == "libre"
    assert R.classer("cliquer", {"ref": 1}, {"nom_cible": "Ouvrir"})[0] == "libre"
    assert R.engage("Supprimer") and not R.engage("Fichier")
    assert R.engage("Enregistrer") and R.engage("Installer") and R.engage("Écraser") and not R.engage("Fermer") and not R.engage("Annuler")


def test_clic_vision():
    assert R.classer("cliquer_xy", {"x": 1, "y": 2}, {"premier_clic_vision": True})[0] == "autoriser"
    assert R.classer("cliquer_xy", {"x": 1, "y": 2}, {"engage": False})[0] == "libre"
    assert R.classer("cliquer_xy", {"x": 1, "y": 2}, {"engage": True})[0] == "autoriser"


def test_touches_dangereuses_interdites():
    assert R.classer("touche", {"combinaison": "shift+delete"}, {})[0] == "interdit"
    assert R.classer("touche", {"combinaison": "ctrl+c"}, {})[0] == "libre"


@pytest.mark.parametrize("cmd,verdict", [
    ("Get-ChildItem C:\\Users", "libre"),
    ("Get-Process | Select-Object Name", "libre"),
    ("Get-ChildItem . | Sort-Object Length | Select-Object -First 5", "libre"),
    ("Remove-Item x", "libre"),   # plus d'autorisation par commande PowerShell (choix de l'utilisateur)
    ("Start-Process notepad", "libre"),
    ("Remove-Item x -Recurse -Force", "interdit"),
    ("Clear-RecycleBin", "interdit"),
    ("Format-Volume -DriveLetter D", "interdit"),
    ("Set-MpPreference -DisableRealtimeMonitoring $true", "interdit"),
    ("reg add HKLM\\Software\\x /v a", "interdit"),
    ("Stop-Service wuauserv", "interdit"),
    ("Set-ExecutionPolicy Unrestricted", "interdit"),
    ("Get-ChildItem . | Remove-Item", "libre"),
    ('(Get-ChildItem -Path "C:\\Users\\x\\Downloads" -File).Count', "libre"),
    ('(Get-ChildItem "C:\\x" -Recurse | Measure-Object).Count', "libre"),
])
def test_powershell(cmd, verdict):
    assert R.commande_ps(cmd)[0] == verdict


def test_executer_commande_suit_commande_ps():
    assert R.classer("executer_commande", {"cmd": "Get-Date"}, {})[0] == "libre"
    assert R.classer("executer_commande", {"cmd": "Clear-RecycleBin"}, {})[0] == "interdit"
