"""Mémoire vivante, lot 3 : vie du graphe (doublons, oubli progressif, contradictions, file, passage de nuit)."""
import time
from datetime import datetime, timedelta

from module import mv_vie
from module.mv_base import Base

JOUR = 86400.0


def _base(tmp_path):
    return Base(str(tmp_path / "mv.db"))


def _noms(b):
    return sorted(r[0] for r in b._tous("SELECT nom FROM entites"))


# ── doublons ──

def test_prenom_fusionne_avec_nom_complet(tmp_path):
    b = _base(tmp_path)
    c, cm, lyon = b.upsert_entite("Clara", "personne"), b.upsert_entite("Clara Martin", "personne"), b.upsert_entite("Lyon", "lieu")
    b.ajouter_fait("Clara aime le cortex", [c], "conversation")
    b.ajouter_relation(c, "habite à", lyon, "conversation")
    assert mv_vie.fusionner_doublons(b) == 1
    assert _noms(b) == ["Clara Martin", "Lyon"]
    v = b.voisinage(b.trouver_entites("Clara Martin")[0])
    assert "Clara aime le cortex" in v["faits"] and ("habite à", "Lyon", True) in v["relations"]
    assert b.trouver_entites("clara") == b.trouver_entites("Clara Martin")   # l'ancien nom reste un alias


def test_deux_clara_complets_ne_fusionnent_pas_avec_le_prenom(tmp_path):
    b = _base(tmp_path)
    for n in ("Clara", "Clara Martin", "Clara Durand"):
        b.upsert_entite(n, "personne")
    assert mv_vie.fusionner_doublons(b) == 0 and len(_noms(b)) == 3


def test_types_differents_ne_fusionnent_pas(tmp_path):
    b = _base(tmp_path)
    b.upsert_entite("Paris", "lieu")
    b.upsert_entite("Paris Match", "objet")
    assert mv_vie.fusionner_doublons(b) == 0


def test_faute_de_frappe_fusionne_si_assez_long(tmp_path):
    b = _base(tmp_path)
    b.upsert_entite("Visual Studio Code", "appli")
    b.upsert_entite("VisualStudio Code", "appli")
    b.upsert_entite("Lyon", "lieu")
    b.upsert_entite("Lyons", "lieu")
    assert mv_vie.fusionner_doublons(b) == 1 and len(_noms(b)) == 3


def test_fusion_sans_relation_a_soi_meme(tmp_path):
    b = _base(tmp_path)
    c, cm = b.upsert_entite("Clara", "personne"), b.upsert_entite("Clara Martin", "personne")
    b.ajouter_relation(c, "connaît", cm, "conversation")
    mv_vie.fusionner_doublons(b)
    assert b._un("SELECT COUNT(*) FROM relations")[0] == 0


# ── oubli progressif ──

def test_vieux_fait_peu_utilise_passe_en_archive(tmp_path):
    b = _base(tmp_path)
    e = b.upsert_entite("Clara", "personne")
    now = time.time()
    vieux = b.ajouter_fait("Clara aime le thé", [e], "conversation", horodatage=now - 400 * JOUR)
    neuf = b.ajouter_fait("Clara teste le cortex", [e], "conversation", horodatage=now - 2 * JOUR)
    b._ecrire("UPDATE entites SET dernier=?", (now - 400 * JOUR,))
    assert mv_vie.estomper(b, now) == 1
    assert b._un("SELECT etat FROM faits WHERE id=?", (vieux,))[0] == "archive"
    assert b._un("SELECT etat FROM faits WHERE id=?", (neuf,))[0] == "actif"
    assert b.voisinage(e)["faits"] == ["Clara teste le cortex"]


def test_fait_confirme_ne_s_estompe_pas(tmp_path):
    b = _base(tmp_path)
    e = b.upsert_entite("Clara", "personne")
    now = time.time()
    f = b.ajouter_fait("Clara est ma sœur", [e], "conversation", horodatage=now - 900 * JOUR)
    b.confirmer_fait(f)
    mv_vie.estomper(b, now)
    assert b._un("SELECT etat FROM faits WHERE id=?", (f,))[0] == "actif"


def test_entite_souvent_utilisee_garde_ses_faits_anciens(tmp_path):
    b = _base(tmp_path)
    e = b.upsert_entite("Clara", "personne")
    now = time.time()
    f = b.ajouter_fait("Clara aime le thé", [e], "conversation", horodatage=now - 200 * JOUR)
    b._ecrire("UPDATE entites SET dernier=?, usages=30 WHERE id=?", (now - JOUR, e))
    mv_vie.estomper(b, now)
    assert b._un("SELECT etat FROM faits WHERE id=?", (f,))[0] == "actif"


def test_importance_monte_avec_l_usage(tmp_path):
    b = _base(tmp_path)
    a, c = b.upsert_entite("Clara", "personne"), b.upsert_entite("Zorg", "sujet")
    b.ajouter_fait("Clara aime le cortex", [a], "conversation")
    b._ecrire("UPDATE entites SET usages=10 WHERE id=?", (a,))
    mv_vie.estomper(b, time.time())
    imp = dict(b._tous("SELECT nom, importance FROM entites"))
    assert imp["Clara"] > imp["Zorg"] and 0 <= imp["Zorg"] <= imp["Clara"] <= 1


# ── contradictions ──

def test_nouvelle_adresse_remplace_l_ancienne(tmp_path):
    b = _base(tmp_path)
    c, lyon, paris = b.upsert_entite("Clara", "personne"), b.upsert_entite("Lyon", "lieu"), b.upsert_entite("Paris", "lieu")
    ancien = b.ajouter_fait("Clara habite à Lyon", [c, lyon], "conversation")
    b.ajouter_relation(c, "habite à", lyon, "conversation")
    b.ajouter_relation(c, "habite à", paris, "conversation")
    msg = mv_vie.appliquer_contradiction(b, c, "habite à", paris)
    assert msg and "Lyon" in msg and "Paris" in msg
    assert b._un("SELECT etat FROM faits WHERE id=?", (ancien,))[0] == "remplace"
    assert ("habite à", "Lyon", True) not in b.voisinage(c)["relations"] and ("habite à", "Paris", True) in b.voisinage(c)["relations"]
    assert b.meta("a_signaler")[0]["sujet"] == "Clara"


def test_relation_non_exclusive_garde_les_deux(tmp_path):
    b = _base(tmp_path)
    c, p1, p2 = b.upsert_entite("Clara", "personne"), b.upsert_entite("Cortex", "projet"), b.upsert_entite("Jarvis", "projet")
    b.ajouter_relation(c, "travaille sur", p1, "conversation")
    b.ajouter_relation(c, "travaille sur", p2, "conversation")
    assert mv_vie.appliquer_contradiction(b, c, "travaille sur", p2) is None
    assert len(b.voisinage(c)["relations"]) == 2


def test_extraction_applique_les_contradictions(tmp_path):
    from module import mv_extraction as ex
    b = _base(tmp_path)
    r1 = {"entites": [{"nom": "Clara", "type": "personne"}, {"nom": "Lyon", "type": "lieu"}], "faits": [{"texte": "Clara habite à Lyon", "entites": ["Clara", "Lyon"]}],
          "relations": [{"de": "Clara", "type": "habite à", "vers": "Lyon"}]}
    r2 = {"entites": [{"nom": "Clara", "type": "personne"}, {"nom": "Paris", "type": "lieu"}], "faits": [{"texte": "Clara habite à Paris", "entites": ["Clara", "Paris"]}],
          "relations": [{"de": "Clara", "type": "habite à", "vers": "Paris"}]}
    ex.ranger(b, r1, "conversation")
    ex.ranger(b, r2, "conversation")
    v = b.voisinage(b.trouver_entites("Clara")[0])
    assert v["faits"] == ["Clara habite à Paris"] and v["relations"] == [("habite à", "Paris", True)]


def test_signaler_annonce_les_sujets_importants_puis_vide(tmp_path):
    b = _base(tmp_path)
    c, lyon, paris = b.upsert_entite("Clara", "personne"), b.upsert_entite("Lyon", "lieu"), b.upsert_entite("Paris", "lieu")
    b.ajouter_relation(c, "habite à", lyon, "conversation")
    b.ajouter_relation(c, "habite à", paris, "conversation")
    mv_vie.appliquer_contradiction(b, c, "habite à", paris)
    envoyees = []
    b._ecrire("UPDATE entites SET importance=0.9 WHERE id=?", (c,))
    assert mv_vie.signaler(b, envoyees.append) == 1
    assert envoyees[0]["action"] == "ctx_card" and "Lyon" in envoyees[0]["text"]
    assert mv_vie.signaler(b, envoyees.append) == 0


def test_signaler_ignore_les_sujets_mineurs(tmp_path):
    b = _base(tmp_path)
    c, lyon, paris = b.upsert_entite("Clara", "personne"), b.upsert_entite("Lyon", "lieu"), b.upsert_entite("Paris", "lieu")
    b.ajouter_relation(c, "habite à", lyon, "conversation")
    b.ajouter_relation(c, "habite à", paris, "conversation")
    mv_vie.appliquer_contradiction(b, c, "habite à", paris)
    b._ecrire("UPDATE entites SET importance=0.1 WHERE id=?", (c,))
    envoyees = []
    assert mv_vie.signaler(b, envoyees.append) == 0 and envoyees == [] and b.meta("a_signaler") == []


# ── file et passage de nuit ──

def test_purge_des_elements_abandonnes_anciens(tmp_path):
    b = _base(tmp_path)
    vieux, recent, bon = b.enfiler("a", "x"), b.enfiler("b", "x"), b.enfiler("c", "x")
    now = time.time()
    b._ecrire("UPDATE file_extraction SET tentatives=3, cree=? WHERE id=?", (now - 10 * JOUR, vieux))
    b._ecrire("UPDATE file_extraction SET tentatives=3, cree=? WHERE id=?", (now - JOUR, recent))
    assert mv_vie.purger_file(b, now) == 1
    assert sorted(r[0] for r in b._tous("SELECT id FROM file_extraction")) == [recent, bon]


def test_consolider_une_fois_par_jour(tmp_path):
    b = _base(tmp_path)
    b.upsert_entite("Clara", "personne")
    b.upsert_entite("Clara Martin", "personne")
    nuit = datetime(2026, 12, 2, 3, 30)
    assert mv_vie.consolider(b, nuit)["doublons"] == 1
    assert mv_vie.consolider(b, nuit + timedelta(hours=5)) is None
    assert mv_vie.consolider(b, nuit + timedelta(days=1))["doublons"] == 0


def test_consolider_ne_leve_jamais(tmp_path, monkeypatch):
    b = _base(tmp_path)
    monkeypatch.setattr(mv_vie, "fusionner_doublons", lambda base: 1 / 0)
    assert mv_vie.consolider(b, datetime(2026, 12, 2, 3, 30)) is None
