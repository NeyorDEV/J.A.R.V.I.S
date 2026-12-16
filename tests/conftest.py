"""Les tests importent le code du backend tel quel (sans lancer JARVIS) : core.*, module.*, plugins.*."""
import os
import sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RACINE, "backend"))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _langue_francaise_isolee(monkeypatch, tmp_path):
    """La langue vient de jarvis_config.json (celle de l'utilisateur) : chaque test repart en français, avec une config temporaire que « definir() » peut écrire sans toucher à la vraie."""
    from core import i18n
    monkeypatch.setattr(i18n, "_langue", "fr")
    monkeypatch.setattr(i18n, "_CONFIG", str(tmp_path / "jarvis_config.json"))
    monkeypatch.setattr(i18n, "_console_memo", {})


@pytest.fixture(autouse=True)
def _sauvegardes_agent_isolees(monkeypatch, tmp_path):
    """Les tests ne laissent rien dans data/sauvegardes_agent : « annule la dernière modification » y annulait un fichier de test."""
    from module import agent_pc_script
    monkeypatch.setattr(agent_pc_script, "SAUVEGARDES", str(tmp_path / "sauvegardes_agent"))


@pytest.fixture(autouse=True)
def _etats_persistants_isoles(monkeypatch, tmp_path):
    """Dernière tâche d'agent et cartes proactives : jamais dans le vrai data/."""
    from core import traces
    from module import agent_pc, proactif
    monkeypatch.setattr(traces, "FICHIER", str(tmp_path / "traces.jsonl"))
    monkeypatch.setattr(agent_pc, "FICHIER_TACHE", str(tmp_path / "agent_pc_dernier.json"))
    monkeypatch.setattr(proactif, "FICHIER", str(tmp_path / "proactif.json"))


@pytest.fixture(autouse=True)
def _pas_de_bandeau_a_l_ecran(monkeypatch):
    """Les demandes d'accord testées ne s'affichent jamais sur le vrai écran."""
    try:
        from core import confirmation
    except ImportError:
        return
    monkeypatch.setattr(confirmation, "_bandeau", lambda message: None, raising=False)


def _empreinte_donnees_reelles():
    """Empreinte des vrais fichiers de l'utilisateur (config, journal, data/ hors Vue de Dieu) ; vide si le dossier n'existe pas (CI)."""
    import hashlib
    resultat = {}
    cibles = [os.path.join(RACINE, "jarvis_config.json"), os.path.join(RACINE, "jarvis_audit.log")]
    for dossier, sous, fichiers in os.walk(os.path.join(RACINE, "data")):
        sous[:] = [d for d in sous if d not in ("gods_eye_view", "chroma_db")]
        cibles += [os.path.join(dossier, f) for f in fichiers if not f.endswith(".log")]
    for c in cibles:
        try:
            with open(c, "rb") as fh:
                resultat[c] = hashlib.md5(fh.read()).hexdigest()
        except OSError:
            pass
    return resultat


def _jarvis_tourne() -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", 8765), timeout=0.3):
            return True
    except OSError:
        return False


@pytest.fixture(scope="session", autouse=True)
def _tests_n_ecrivent_pas_dans_les_vraies_donnees():
    """Garde-fou : si un test modifie jarvis_config.json, le journal ou un fichier de data/, la session échoue en le nommant.
    Désactivé quand JARVIS tourne (il écrit lui-même dans ces fichiers)."""
    if _jarvis_tourne():
        yield
        return
    avant = _empreinte_donnees_reelles()
    yield
    apres = _empreinte_donnees_reelles()
    touches = sorted(c for c in set(avant) | set(apres) if avant.get(c) != apres.get(c))
    if touches:
        pytest.fail("Des tests ont modifié les vraies données de l'utilisateur :\n  " + "\n  ".join(touches), pytrace=False)


@pytest.fixture(autouse=True)
def _journal_d_audit_isole(monkeypatch, tmp_path):
    """Les tests écrivaient des centaines de lignes (appareil_appaire, ...) dans le vrai jarvis_audit.log, que lisent « qu'est-ce que tu as fait hier » et les habitudes."""
    from core import audit_log
    monkeypatch.setattr(audit_log, "_LOG_PATH", str(tmp_path / "jarvis_audit.log"))
