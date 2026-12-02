"""Studio, tâche 7 : la commande `docker run` (pure) et l'exécuteur (faux `run`, aucun Docker)."""
import os
import subprocess

import pytest

from module import studio_execution as X

DOSSIER = "N:\\JARVIS\\backend\\sandbox\\mon-outil"


def cmd(**kw):
    return X.construire_commande(kw.pop("dossier", DOSSIER), kw.pop("commande", "python main.py"), nom_conteneur="jarvis-studio-t-abc123", image=X.IMAGES["python"], **kw)


def test_un_seul_montage_et_il_est_le_projet():
    a = cmd()
    assert a.count("-v") == 1 and a[a.index("-v") + 1] == DOSSIER + ":/work"
    assert "--mount" not in a


def test_reseau_coupe_par_defaut_ouvert_sur_demande():
    a = cmd()
    assert a[a.index("--network") + 1] == "none"
    assert "--network" not in cmd(reseau=True)


def test_options_de_confinement_presentes():
    a = cmd()
    for o in ("--read-only", "--cap-drop", "--security-opt", "--memory", "--cpus", "--pids-limit", "--user", "--rm"):
        assert o in a
    assert a[a.index("--cap-drop") + 1] == "ALL" and "no-new-privileges" in a
    assert a[a.index("--user") + 1] != "0" and not a[a.index("--user") + 1].startswith("0")


def test_jamais_privileged_ni_socket_ni_host():
    liste = cmd(reseau=True, port=8000)
    a = " ".join(liste)
    for interdit in ("--privileged", "docker.sock", "--network host", "--ipc", "--volumes-from", "--device"):
        assert interdit not in a
    assert "--pid" not in liste and "host" not in liste


def test_aucun_env_de_jarvis(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "secret-gemini")
    a = cmd()
    assert "secret-gemini" not in " ".join(a)
    envs = [a[i + 1] for i, x in enumerate(a) if x == "-e"]
    assert set(envs) <= {"HOME=/tmp", "PYTHONPATH=/work:/work/.deps"}


def test_nom_exotique_reste_un_seul_argument():
    d = 'N:\\mon projet é"x'
    c = "a; b && $(c) | `d`"
    a = X.construire_commande(d, c, nom_conteneur="jarvis-studio-t-abc123", image=X.IMAGES["python"])
    assert a[-3:] == ["sh", "-c", c] and a[a.index("-v") + 1] == d + ":/work" and a.count(c) == 1


def test_port_publie_sur_127_0_0_1_seulement():
    a = cmd(reseau=True, port=8080, detache=True)
    assert a[a.index("-p") + 1] == "127.0.0.1:8080:8080" and "-d" in a


@pytest.mark.parametrize("nom", ["", "-x", "a b", "a;b", "../x"])
def test_nom_de_conteneur_invalide_refuse(nom):
    with pytest.raises(ValueError):
        X.construire_commande(DOSSIER, "x", nom_conteneur=nom, image="i")


def test_choisir_image():
    assert X.choisir_image("npm test") == X.IMAGES["node"] and X.choisir_image("node app.js") == X.IMAGES["node"]
    assert X.choisir_image("python -m pytest") == X.IMAGES["python"] and X.choisir_image("") == X.IMAGES["python"]


class Run:
    def __init__(self, reponses=None, leve=None):
        self.appels, self.reponses, self.leve = [], reponses or {}, leve

    def __call__(self, args, timeout=30):
        self.appels.append(list(args))
        if self.leve and args[1] == "run":
            raise self.leve
        for cle, rep in self.reponses.items():
            if cle in args:
                return rep
        return 0, ""


def test_sortie_tronquee():
    r = Run({"run": (0, "a" * 20000)})
    res = X.ExecuteurDocker(r).executer(DOSSIER, "python x.py")
    assert len(res.sortie) < 6100 and "tronquée" in res.sortie and res.code == 0


def test_delai_depasse_tue_le_conteneur():
    r = Run(leve=subprocess.TimeoutExpired(["docker"], 1))
    res = X.ExecuteurDocker(r).executer(DOSSIER, "python boucle.py", delai=1)
    assert res.delai_depasse and res.code == 124
    rm = [a for a in r.appels if a[:3] == ["docker", "rm", "-f"]]
    assert rm and rm[0][3].startswith("jarvis-studio-")


def test_image_tiree_une_seule_fois():
    r = Run({"inspect": (1, "")})
    ex = X.ExecuteurDocker(r)
    ex.executer(DOSSIER, "python a.py")
    ex.executer(DOSSIER, "python b.py")
    assert sum(1 for a in r.appels if a[1] == "pull") == 1


def test_arreter_tout_supprime_les_conteneurs_studio():
    r = Run({"ps": (0, "abc123\ndef456\n; rm -rf\n")})
    X.ExecuteurDocker(r).arreter_tout()
    rm = [a for a in r.appels if a[:3] == ["docker", "rm", "-f"]]
    assert rm == [["docker", "rm", "-f", "abc123", "def456"]]
    ps = next(a for a in r.appels if a[1] == "ps")
    assert any(x.startswith("name=jarvis-studio-") for x in ps)


def test_serveur_publie_et_rend_le_nom():
    r = Run()
    nom = X.ExecuteurDocker(r).lancer_serveur(DOSSIER, "python -m http.server 8000", 8000)
    run_args = next(a for a in r.appels if a[1] == "run")
    assert nom in run_args and "-d" in run_args and "127.0.0.1:8000:8000" in run_args
