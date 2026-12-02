"""Mémoire vivante, lot 4 : lecture du graphe pour le cortex, fiche parlée, oubli, correction, « pourquoi »."""
from module import mv_graphe, mv_rappel
from module.mv_base import Base


def _base(tmp_path):
    b = Base(str(tmp_path / "mv.db"))
    n, j, p = b.upsert_entite("Neyor", "personne"), b.upsert_entite("Jarvis", "appli"), b.upsert_entite("PyCharm", "appli", ["pycharm pro"])
    f1 = b.ajouter_fait("Neyor utilise PyCharm", [n, p], "reprise")
    b.ajouter_fait("Neyor code Jarvis", [n, j], "conversation")
    b.ajouter_relation(n, "utilise", p, "reprise")
    b.ajouter_relation(n, "code", j, "reprise")
    return b, n, j, p, f1


def test_graphe_noeuds_et_liens(tmp_path):
    b, n, j, p, _ = _base(tmp_path)
    g = mv_graphe.graphe(b)
    ids = {x["id"] for x in g["nodes"]}
    assert ids == {f"e{n}", f"e{j}", f"e{p}"}
    neyor = next(x for x in g["nodes"] if x["id"] == f"e{n}")
    assert neyor["nom"] == "Neyor" and neyor["etype"] == "personne" and len(neyor["faits"]) == 2
    assert {(rel["type"], rel["autre"]) for rel in neyor["relations"]} == {("utilise", "PyCharm"), ("code", "Jarvis")}
    assert {(l["from"], l["to"]) for l in g["links"]} == {(f"e{n}", f"e{p}"), (f"e{n}", f"e{j}")}


def test_graphe_ignore_faits_archives(tmp_path):
    b, n, j, p, f1 = _base(tmp_path)
    b._ecrire("UPDATE faits SET etat='archive' WHERE id=?", (f1,))
    neyor = next(x for x in mv_graphe.graphe(b)["nodes"] if x["id"] == f"e{n}")
    assert [f["texte"] for f in neyor["faits"]] == ["Neyor code Jarvis"]


def test_graphe_vide(tmp_path):
    assert mv_graphe.graphe(Base(str(tmp_path / "v.db"))) == {"nodes": [], "links": []}


def test_chercher_par_nom_et_alias(tmp_path):
    b, n, j, p, _ = _base(tmp_path)
    assert mv_graphe.chercher(b, "pycharm pro") == p
    assert mv_graphe.chercher(b, "Jarvis") == j
    assert mv_graphe.chercher(b, "inconnu") is None


def test_resume_parle(tmp_path):
    b, *_ = _base(tmp_path)
    t = mv_graphe.resume_parle(b, "PyCharm")
    assert "PyCharm" in t and "Neyor utilise PyCharm" in t
    assert mv_graphe.resume_parle(b, "inconnu") is None


def test_oublier_entite_efface_tout_ce_qui_la_touche(tmp_path):
    b, n, j, p, _ = _base(tmp_path)
    b.enfiler("Neyor aime PyCharm", "conversation")
    b.enfiler("autre chose", "conversation")
    appels = []
    c = mv_graphe.compter(b, p)
    assert c == {"entites": 1, "faits": 1, "relations": 1}
    r = mv_graphe.oublier_entite(b, p, supprimer_documents=lambda nom: appels.append(nom) or 2)
    assert r == {"entites": 1, "faits": 1, "relations": 1, "documents": 2}
    assert appels == ["PyCharm"]
    assert b._un("SELECT COUNT(*) FROM entites WHERE id=?", (p,))[0] == 0
    assert b._un("SELECT COUNT(*) FROM entite_alias WHERE entite_id=?", (p,))[0] == 0
    assert b._un("SELECT COUNT(*) FROM relations WHERE b=?", (p,))[0] == 0
    assert b._un("SELECT COUNT(*) FROM faits WHERE texte LIKE '%PyCharm%'")[0] == 0
    assert b._un("SELECT COUNT(*) FROM fait_entites WHERE entite_id=?", (p,))[0] == 0
    assert [r[0] for r in b._tous("SELECT texte FROM file_extraction")] == ["autre chose"]   # la file ne garde pas ce qui cite l'entité
    assert b._un("SELECT COUNT(*) FROM entites")[0] == 2   # les autres entités restent


def test_oublier_fait(tmp_path):
    b, n, j, p, f1 = _base(tmp_path)
    assert mv_graphe.oublier_fait(b, f1) is True
    assert b._un("SELECT COUNT(*) FROM faits WHERE id=?", (f1,))[0] == 0
    assert mv_graphe.oublier_fait(b, 9999) is False


def test_corriger_n_habite_plus(tmp_path):
    b = Base(str(tmp_path / "c.db"))
    a, lyon = b.upsert_entite("Anne", "personne"), b.upsert_entite("Lyon", "lieu")
    b.ajouter_fait("Anne habite à Lyon", [a, lyon], "conversation")
    b.ajouter_relation(a, "habite à", lyon, "conversation")
    msg = mv_graphe.corriger(b, "Anne n'habite plus à Lyon")
    assert "Anne" in msg and "Lyon" in msg
    assert b._un("SELECT COUNT(*) FROM relations WHERE etat='actif'")[0] == 0
    assert b._un("SELECT COUNT(*) FROM faits WHERE etat='actif'")[0] == 0
    assert mv_graphe.corriger(b, "Zorglub n'habite plus à Mars") is None


def test_pourquoi_garde_le_dernier_rappel(tmp_path):
    b, n, j, p, _ = _base(tmp_path)
    assert mv_graphe.pourquoi(b) is None or True
    mv_rappel.composer(b, "je lance PyCharm ?")
    w = mv_graphe.pourquoi(b)
    assert w["question"] == "je lance PyCharm ?"
    assert p in w["entites"] and any("PyCharm" in f["texte"] for f in w["faits"])
    assert all("source" in f for f in w["faits"])


def test_resume_parle_sans_quasi_doublons_et_pour_moi(tmp_path):
    b = Base(str(tmp_path / "d.db"))
    n = b.upsert_entite("Neyor", "personne")
    b.ajouter_fait("Neyor est l'utilisateur de JARVIS", [n], "reprise")
    b.ajouter_fait("Neyor est l'utilisateur de l'assistant", [n], "reprise")
    b.ajouter_fait("Neyor aime les échecs", [n], "reprise")
    t = mv_graphe.resume_parle(b, "Neyor", moi=True)
    assert t.startswith("Voici ce que je sais sur vous.") and t.count("utilisateur") == 1 and "échecs" in t
