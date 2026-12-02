"""Studio, tâche 6 : état de Docker, installation et démarrage guidés (tout injecté, aucun Docker réel)."""
import asyncio
import subprocess

from module import studio_execution as X


def run(c):
    return asyncio.run(c)


def _run_pret(args, t=30):
    return 0, "ok"


def _run_arrete(args, t=30):
    return 1, "Cannot connect to the Docker daemon"


def _run_absent(args, t=30):
    raise FileNotFoundError("docker")


def test_etat_absent_arrete_pret():
    assert X.etat_docker(_run_absent, existe=lambda p: False) == "absent"
    assert X.etat_docker(_run_absent, existe=lambda p: True) == "arrete"
    assert X.etat_docker(_run_arrete) == "arrete"
    assert X.etat_docker(_run_pret) == "pret"

    def lent(args, t=30):
        raise subprocess.TimeoutExpired(args, t)
    assert X.etat_docker(lent) == "arrete"


class Env:
    def __init__(self, reponse=True):
        self.questions, self.journal, self.winget_appels, self.demarre = [], [], [], 0
        self.reponse = reponse

    async def confirmer(self, q):
        self.questions.append(q)
        return self.reponse

    def j(self, ev, **d):
        self.journal.append((ev, d))

    def demarrer(self):
        self.demarre += 1


async def pas_de_pause(s):
    return None


def test_pret_ne_demande_rien():
    e = Env()
    assert run(X.preparer_docker(e.confirmer, run=_run_pret, journal=e.j)) == ("pret", "")
    assert e.questions == []


def test_installation_refusee_ne_lance_rien():
    e = Env(reponse=False)
    etat, phrase = run(X.preparer_docker(e.confirmer, run=_run_absent, winget=lambda a: e.winget_appels.append(a) or (0, ""), journal=e.j, existe=lambda p: False))
    assert etat == "absent" and e.winget_appels == [] and "ne pourra pas" in phrase
    assert e.journal[0][1] == {"action": "installer", "accepte": False}


def test_installation_acceptee_lance_winget_avec_l_id_docker_une_seule_fois():
    e = Env()
    etat, phrase = run(X.preparer_docker(e.confirmer, run=_run_absent, winget=lambda a: e.winget_appels.append(a) or (0, ""), journal=e.j, existe=lambda p: False))
    assert len(e.winget_appels) == 1 and "Docker.DockerDesktop" in e.winget_appels[0] and e.winget_appels[0][0] == "winget"
    assert "redémarrer" in phrase and "WSL" in phrase and "conditions" in phrase
    assert etat in ("absent", "arrete")


def test_installation_echouee_le_dit():
    e = Env()
    etat, phrase = run(X.preparer_docker(e.confirmer, run=_run_absent, winget=lambda a: (1, "boom"), journal=e.j, existe=lambda p: False))
    assert etat == "absent" and "échoué" in phrase


def test_demarrage_refuse():
    e = Env(reponse=False)
    etat, phrase = run(X.preparer_docker(e.confirmer, run=_run_arrete, journal=e.j, demarrer=e.demarrer, attendre=pas_de_pause))
    assert etat == "arrete" and e.demarre == 0


def test_demarrage_accepte_attend_puis_pret():
    e = Env()
    n = {"k": 0}

    def run_progressif(args, t=30):
        n["k"] += 1
        return (0, "") if n["k"] >= 4 else (1, "")   # 1er appel = état initial, puis prêt au 4e
    etat, phrase = run(X.preparer_docker(e.confirmer, run=run_progressif, journal=e.j, demarrer=e.demarrer, attendre=pas_de_pause))
    assert (etat, phrase) == ("pret", "Docker est prêt.") and e.demarre == 1


def test_demarrage_delai_depasse_rend_arrete():
    e = Env()
    etat, phrase = run(X.preparer_docker(e.confirmer, run=_run_arrete, journal=e.j, demarrer=e.demarrer, attendre=pas_de_pause))
    assert etat == "arrete" and "temps" in phrase


def test_une_exception_ne_sort_jamais():
    e = Env()

    async def casse(q):
        raise RuntimeError("x")
    etat, phrase = run(X.preparer_docker(casse, run=_run_absent, journal=e.j, existe=lambda p: False))
    assert etat == "absent" and "pas pu" in phrase
