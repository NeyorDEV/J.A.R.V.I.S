"""Mémoire vivante, lot 2 : commandes vocales des sources (« arrête d'apprendre depuis mes mails ») et carte d'information du premier lancement."""
import asyncio

import pytest

from module import mv_sources
from module.mv_base import Base
from plugins import memoire_vivante_resolver as R


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setattr(mv_sources, "_config_path", lambda: str(tmp_path / "jarvis_config.json"))
    return tmp_path


@pytest.mark.parametrize("phrase,attendu", [
    ("arrête d'apprendre depuis mes mails", ("regler", ["mails"], False)),
    ("n'apprends plus de mon agenda", ("regler", ["agenda"], False)),
    ("jarvis, ne retiens plus les analyses d'écran", ("regler", ["ecran"], False)),
    ("reprends l'apprentissage des mails", ("regler", ["mails"], True)),
    ("apprends de nouveau depuis les réunions", ("regler", ["reunion"], True)),
    ("arrête d'apprendre depuis les colis et les mails", ("regler", ["mails", "colis"], False)),   # ordre de la table des sources
    ("arrête d'apprendre", ("regler", list(mv_sources.SOURCES), False)),
    ("que apprends-tu", ("etat",)),
    ("sur quoi tu apprends", ("etat",)),
])
def test_analyser(phrase, attendu):
    assert R.analyser(phrase) == attendu


@pytest.mark.parametrize("phrase", ["quelle heure est-il", "ouvre mes mails", "apprends-moi à cuisiner", "lis mes mails"])
def test_phrases_etrangeres_ignorees(phrase):
    assert R.analyser(phrase) is None


def test_resoudre_coupe_la_source(cfg):
    r = asyncio.run(R.resoudre_memoire_vivante("arrête d'apprendre depuis mes mails"))
    assert "mails" in r.lower() and mv_sources.active("mails") is False and mv_sources.active("agenda") is True


def test_resoudre_etat_liste_les_sources(cfg):
    mv_sources.regler("ecran", False)
    r = asyncio.run(R.resoudre_memoire_vivante("sur quoi tu apprends"))
    assert "agenda" in r.lower() and "écran" in r.lower() and "coupé" in r.lower()


def test_resoudre_phrase_etrangere_renvoie_none(cfg):
    assert asyncio.run(R.resoudre_memoire_vivante("quelle heure est-il")) is None


def test_carte_info_envoyee_une_seule_fois(tmp_path):
    base, envoyees = Base(str(tmp_path / "mv.db")), []
    assert mv_sources.annoncer_une_fois(base, envoyees.append, lambda: True) is True
    assert mv_sources.annoncer_une_fois(base, envoyees.append, lambda: True) is False
    assert len(envoyees) == 1 and envoyees[0]["action"] == "ctx_card"
    assert "mails" in envoyees[0]["text"].lower() and "mot de passe" in envoyees[0]["text"].lower()


def test_carte_info_attend_un_hud_connecte(tmp_path):
    base, envoyees = Base(str(tmp_path / "mv.db")), []
    assert mv_sources.annoncer_une_fois(base, envoyees.append, lambda: False) is False
    assert envoyees == [] and base.meta("carte_info_vue") is None


# ── lot 4 : « que sais-tu sur X », « oublie tout sur X », « pourquoi tu as dit ça », « corrige : … », « montre-moi la mémoire » ──
from module import mv_graphe, mv_rappel   # noqa: E402


@pytest.mark.parametrize("phrase,attendu", [
    ("que sais-tu sur Neyor", ("savoir", "neyor")),
    ("qu'est-ce que tu sais sur PyCharm ?", ("savoir", "pycharm ?")),
    ("dis-moi ce que tu sais de Google Maps", ("savoir", "google maps")),
    ("oublie tout sur Google Maps", ("oublier", "google maps")),
    ("efface tout ce que tu sais sur Jarvis", ("oublier", "jarvis")),
    ("pourquoi tu as dit ça", ("pourquoi",)),
    ("pourquoi tu m'as dit ça ?", ("pourquoi",)),
    ("d'où tu tiens ça", ("pourquoi",)),
    ("corrige : Anne n'habite plus à Lyon", ("corriger", "anne n habite plus a lyon")),
    ("montre-moi la mémoire", ("montrer",)),
])
def test_analyser_lot4(phrase, attendu):
    assert R.analyser(phrase) == attendu


@pytest.fixture
def mv(tmp_path, monkeypatch):
    b = Base(str(tmp_path / "mv.db"))
    n, p = b.upsert_entite("Neyor", "personne"), b.upsert_entite("PyCharm", "appli")
    b.ajouter_fait("Neyor utilise PyCharm", [n, p], "reprise")
    b.ajouter_relation(n, "utilise", p, "reprise")
    envoyes, journal = [], []
    monkeypatch.setattr(R, "_base", lambda: b)
    monkeypatch.setattr(R, "_diffuser", envoyes.append)
    monkeypatch.setattr(R, "consigner", lambda ev, **d: journal.append((ev, d)))
    monkeypatch.setattr(mv_graphe, "_supprimer_documents_chroma", lambda nom: 0)
    return b, n, p, envoyes, journal


def _dire(phrase):
    return asyncio.run(R.resoudre_memoire_vivante(phrase))


def test_savoir_connu_et_inconnu(mv):
    assert "Neyor utilise PyCharm" in _dire("que sais-tu sur PyCharm")
    assert _dire("que sais-tu sur la météo") is None   # inconnu : la question passe au LLM


def test_oublier_confirme_efface_et_previent_le_hud(mv, monkeypatch):
    b, n, p, envoyes, journal = mv
    vus = []

    async def oui(ws, msg, **kw):
        vus.append((msg, kw.get("details")))
        return True
    monkeypatch.setattr(R, "demander_confirmation", oui)
    r = _dire("oublie tout sur PyCharm")
    assert "PyCharm" in r and b._un("SELECT COUNT(*) FROM entites WHERE id=?", (p,))[0] == 0
    assert "PyCharm" in vus[0][0] and vus[0][1]
    assert {"action": "cortex_update", "deleted_id": f"e{p}"} in envoyes
    assert journal and journal[0][0] == "memoire_oubli" and "PyCharm" not in str(journal)   # aucune ligne de contenu au journal


def test_oublier_refuse_ne_touche_a_rien(mv, monkeypatch):
    b, n, p, envoyes, journal = mv

    async def non(ws, msg, **kw):
        return False
    monkeypatch.setattr(R, "demander_confirmation", non)
    assert "n'efface rien" in _dire("oublie tout sur PyCharm")
    assert b._un("SELECT COUNT(*) FROM entites")[0] == 2 and not envoyes and not journal


def test_oublier_inconnu_renvoie_none(mv):
    assert _dire("oublie tout sur Zorglub") is None


def test_pourquoi_sans_rappel_puis_avec(mv):
    b, n, p, envoyes, _ = mv
    mv_graphe._dernier_rappel.clear()
    assert "aucun souvenir" in _dire("pourquoi tu as dit ça")
    mv_rappel.composer(b, "je lance PyCharm ?")
    r = _dire("pourquoi tu as dit ça")
    assert "Neyor utilise PyCharm" in r
    msg = next(e for e in envoyes if e.get("action") == "cortex_pourquoi")
    assert f"e{p}" in msg["entites"] and msg["faits"][0]["texte"] == "Neyor utilise PyCharm"


def test_corriger_efface_le_lien_et_rafraichit(mv):
    b, n, p, envoyes, _ = mv
    assert "corrigé" in _dire("corrige : Neyor n'utilise plus PyCharm")
    assert b._un("SELECT COUNT(*) FROM relations WHERE etat='actif'")[0] == 0
    assert {"action": "cortex_refresh"} in envoyes


def test_montrer_ouvre_le_cortex(mv):
    assert "mémoire" in _dire("montre-moi la mémoire").lower()
    assert {"action": "open_cortex"} in mv[3]


def test_pourquoi_apres_que_sais_tu(mv):
    b, n, p, envoyes, _ = mv
    mv_graphe._dernier_rappel.clear()
    _dire("que sais-tu sur PyCharm")
    assert "Neyor utilise PyCharm" in _dire("pourquoi tu as dit ça")


def test_que_sais_tu_sur_moi_designe_le_locuteur(mv, monkeypatch):
    monkeypatch.setattr(mv_graphe, "_locuteur", lambda: "Neyor")
    assert "Neyor utilise PyCharm" in _dire("que sais-tu sur moi")
    mv_graphe._dernier_rappel.clear()
    mv_rappel.composer(mv[0], "quelles sont mes habitudes ?")
    assert mv[1] in mv_graphe._dernier_rappel["entites"]


def test_oublie_tout_sur_moi_ne_vise_pas_le_locuteur(mv, monkeypatch):
    monkeypatch.setattr(mv_graphe, "_locuteur", lambda: "Neyor")
    assert _dire("oublie tout sur moi") is None
