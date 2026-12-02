"""Mémoire vivante, tâche 1 : la base SQLite du graphe (entités, faits, relations, file d'extraction)."""
import threading

from module.mv_base import Base, TYPES, normaliser


def _base(tmp_path):
    return Base(str(tmp_path / "mv.db"))


def test_entite_fusionnee_par_casse_et_accent(tmp_path):
    b = _base(tmp_path)
    assert b.upsert_entite("Éloïse", "personne") == b.upsert_entite("eloise", "personne")


def test_alias_retrouve_la_meme_entite(tmp_path):
    b = _base(tmp_path)
    a = b.upsert_entite("Clara", "personne", alias=["ma soeur"])
    assert b.upsert_entite("Ma Sœur", "personne") == a


def test_type_inconnu_devient_sujet(tmp_path):
    b = _base(tmp_path)
    i = b.upsert_entite("Zorglub", "licorne")
    assert b.voisinage(i)["entite"]["type"] == "sujet" and "sujet" in TYPES


def test_trouver_entites_mot_entier(tmp_path):
    b = _base(tmp_path)
    art, lea = b.upsert_entite("Art", "sujet"), b.upsert_entite("Léa", "personne")
    assert b.trouver_entites("je vais partir, c'est idéal") == []
    assert b.trouver_entites("parle-moi d'art et de lea") == [art, lea]


def test_fait_sans_doublon(tmp_path):
    b = _base(tmp_path)
    c = b.upsert_entite("Clara", "personne")
    f1 = b.ajouter_fait("Clara aime le thé", [c], "conversation")
    f2 = b.ajouter_fait("clara aime le the", [c], "conversation")
    assert f1 == f2
    assert b._un("SELECT usages FROM faits WHERE id=?", (f1,))[0] == 2


def test_voisinage_contient_faits_et_relations(tmp_path):
    b = _base(tmp_path)
    c, p = b.upsert_entite("Clara", "personne"), b.upsert_entite("Cortex", "projet")
    b.ajouter_fait("Clara teste le cortex", [c, p], "conversation", horodatage=1)
    b.ajouter_fait("Clara a fini la vue", [c], "conversation", horodatage=2)
    b.ajouter_relation(c, "travaille sur", p, "conversation")
    v = b.voisinage(c)
    assert v["faits"][0] == "Clara a fini la vue"
    assert ("travaille sur", "Cortex", True) in v["relations"]
    assert ("travaille sur", "Clara", False) in b.voisinage(p)["relations"]


def test_file_abandon_apres_trois_echecs(tmp_path):
    b = _base(tmp_path)
    i = b.enfiler("bonjour", "conversation")
    for _ in range(3):
        assert [x["id"] for x in b.prochains(5)] == [i]
        b.terminer(i, False)
    assert b.prochains(5) == []
    j = b.enfiler("autre", "fait")
    b.terminer(j, True)
    assert b.prochains(5) == []


def test_ecritures_concurrentes(tmp_path):
    b = _base(tmp_path)
    c = b.upsert_entite("Clara", "personne")
    erreurs = []

    def ecrire(n):
        try:
            for k in range(50):
                b.ajouter_fait(f"fait {n}-{k}", [c], "conversation")
        except Exception as e:  # noqa: BLE001
            erreurs.append(e)

    fils = [threading.Thread(target=ecrire, args=(n,)) for n in range(8)]
    [f.start() for f in fils]
    [f.join() for f in fils]
    assert not erreurs
    assert b._un("SELECT COUNT(*) FROM faits")[0] == 400


def test_normaliser():
    assert normaliser("  Éloïse   LÉA ") == "eloise lea"
