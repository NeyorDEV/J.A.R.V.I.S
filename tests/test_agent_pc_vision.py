"""Agent PC, tâche 11 : vision (étage 3) : capture de la fenêtre pilotée, clic par coordonnées, sur une fausse vision."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxModele, FauxSysteme, FauxVision
from module.agent_pc import AgentPC
from module.agent_pc_outils import OutilsPC
from module.agent_pc_vision import convertir


def run(coro):
    return asyncio.run(coro)


def fabrique(reponse=True, fenetre="Lecteur vidéo", **options):
    vision = FauxVision(**options)
    questions = []

    async def confirmer(q):
        questions.append(q)
        return reponse
    o = OutilsPC(FauxSysteme(fenetres=[{"titre": fenetre, "processus": "lecteur.exe", "premier_plan": True}]), confirmer, lambda ev, **d: None, vision=vision)
    o.fenetre_pilotee = fenetre
    return o, vision, questions


@pytest.mark.parametrize("taille", [(800, 600), (1000, 750), (1200, 900)])   # échelle d'affichage 1,0 / 1,25 / 1,5 : l'image est plus ou moins grande que la fenêtre
def test_conversion_des_coordonnees_quel_que_soit_le_dpi(taille):
    iw, ih = taille
    assert convertir(iw // 2, ih // 2, (100, 120, 800, 600), taille) == (500, 420)   # centre de la fenêtre décalée
    assert convertir(0, 0, (100, 120, 800, 600), taille) == (100, 120)


def test_conversion_hors_image_refusee():
    for x, y in ((-1, 5), (5, -1), (1001, 5), (5, 751)):
        with pytest.raises(ValueError):
            convertir(x, y, (100, 120, 800, 600), (1000, 750))


def test_clic_xy_sans_voir_ecran_refuse():
    o, v, q = fabrique()
    assert run(o.executer("cliquer_xy", {"x": 10, "y": 10, "engage": False})).startswith("Refusé") and v.clics == [] and q == []


def test_premier_clic_demande_l_autorisation_puis_engage_decide():
    o, v, q = fabrique()
    run(o.executer("voir_ecran", {}))
    run(o.executer("cliquer_xy", {"x": 500, "y": 375, "engage": False}))
    assert len(q) == 1 and v.clics == [(500, 420)]   # le premier clic par vision est toujours soumis à autorisation
    run(o.executer("cliquer_xy", {"x": 100, "y": 100, "engage": False}))
    assert len(q) == 1 and len(v.clics) == 2           # ensuite engage=false : libre
    run(o.executer("cliquer_xy", {"x": 100, "y": 100, "engage": True}))
    assert len(q) == 2 and len(v.clics) == 3           # engage=true : autorisation
    run(o.executer("cliquer_xy", {"x": 100, "y": 100}))
    assert len(q) == 3                                  # engage absent : par prudence, autorisation


def test_clic_refuse_ne_clique_pas_et_le_prochain_reste_le_premier():
    o, v, q = fabrique(reponse=False)
    run(o.executer("voir_ecran", {}))
    assert run(o.executer("cliquer_xy", {"x": 5, "y": 5, "engage": False})).startswith("Refusé") and v.clics == []
    run(o.executer("cliquer_xy", {"x": 5, "y": 5, "engage": False}))
    assert len(q) == 2   # toujours « premier clic » : l'autorisation est redemandée


def test_clic_hors_de_l_image():
    o, v, q = fabrique()
    run(o.executer("voir_ecran", {}))
    assert run(o.executer("cliquer_xy", {"x": 5000, "y": 5, "engage": False})).startswith("Erreur") and v.clics == []


def test_pas_de_capture_d_une_fenetre_sensible():
    o, v, q = fabrique(fenetre="Ma Banque - Mes comptes")
    assert run(o.executer("voir_ecran", {})).startswith("Refusé") and v.captures == 0 and o.prendre_image() is None


def test_voir_ecran_prepare_l_image_de_la_prochaine_vue():
    o, v, q = fabrique()
    assert "jointe" in run(o.executer("voir_ecran", {}))
    assert o.prendre_image() == b"IMAGE" and o.prendre_image() is None   # donnée une seule fois


def test_l_agent_joint_la_capture_a_la_vue_suivante():
    o, v, q = fabrique()
    modele = FauxModele([("voir_ecran", {}), ("liste_fenetres", {}), ("terminer", {"resume": "ok"})])
    run(AgentPC(o, modele, ["faux"]).executer("tâche"))
    parts = [p for c in modele.contenus[1] for p in (c.parts or [])]
    assert any(getattr(p, "inline_data", None) for p in parts)          # le modèle a reçu l'image au tour suivant
    parts2 = [p for c in modele.contenus[2] for p in (c.parts or [])]
    assert not any(getattr(p, "inline_data", None) for p in parts2)     # et pas au suivant


def test_declarations_vision():
    from module.agent_pc import _declarations
    noms = lambda *a: {f.name for t in _declarations(*a) for f in t.function_declarations}  # noqa: E731
    assert "voir_ecran" not in noms(True, False) and {"voir_ecran", "cliquer_xy"} <= noms(True, True)
