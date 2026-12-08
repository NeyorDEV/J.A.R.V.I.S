"""Après « regarde la fenêtre X », « remplis le formulaire » : l'agent PC agit sur cette fenêtre."""
import time

import pytest

pytest.importorskip("cv2")

from module import ecran_contexte as E


@pytest.fixture
def vus(monkeypatch):
    vus = {"devant": [], "titre": "Inscription - Opera"}
    monkeypatch.setattr(E, "_REGARDEE", (42, time.monotonic()))
    monkeypatch.setattr(E, "_observer_fenetre", lambda h: ((0, 0, 800, 600), vus["titre"], False))
    monkeypatch.setattr(E, "_premier_plan", vus["devant"].append)
    return vus


def test_met_la_fenetre_devant_et_le_dit_a_l_agent(vus):
    tache = E.viser("remplir le formulaire avec le nom Neyor")
    assert vus["devant"] == [42] and tache.startswith("remplir le formulaire") and "premier plan" in tache
    assert "Inscription" not in tache   # le titre d'une page web n'entre pas dans la consigne


def test_tache_sans_rapport_inchangee(vus):
    assert E.viser("vide le dossier téléchargements") == "vide le dossier téléchargements" and vus["devant"] == []


def test_fenetre_fermee_ou_trop_ancienne(vus, monkeypatch):
    vus["titre"] = ""
    assert E.viser("remplis le formulaire") == "remplis le formulaire"
    vus["titre"] = "x"
    monkeypatch.setattr(E, "_REGARDEE", (42, time.monotonic() - 600))
    assert E.viser("remplis le formulaire") == "remplis le formulaire" and vus["devant"] == []


@pytest.mark.parametrize("phrase", ["regarde mon écran et remplis moi le formulaire avec Neyor", "Jarvis, regarde la fenêtre inscription puis clique sur Suivant",
                                    "regarde mon écran, coche la case", "regarde ma page et tu peux me remplir le champ ville"])
def test_regarder_et_agir_en_une_phrase(phrase):
    assert E.demande_action(E.norm(phrase))


@pytest.mark.parametrize("phrase", ["regarde mon écran", "regarde mon écran et dis-moi comment remplir ce formulaire", "regarde mon écran et encadre le bouton",
                                    "remplis le formulaire"])
def test_pas_une_action(phrase):
    assert not E.demande_action(E.norm(phrase))


def test_une_phrase_lance_l_agent_sur_la_fenetre(monkeypatch):
    import asyncio
    import builtins

    from plugins import ecran_resolver

    recu = []

    async def agent(cmd):
        recu.append((cmd, E._REGARDEE[0]))
        return "ok"

    monkeypatch.setattr(builtins, "resoudre_agent_pc", agent, raising=False)
    monkeypatch.setattr(E, "_REGARDEE", None)
    monkeypatch.setattr(E, "_ouvertes", lambda: [])
    monkeypatch.setattr(E, "_jarvis_devant", lambda: False, raising=False)
    monkeypatch.setattr(E, "_mettre_devant", lambda *a: None)
    monkeypatch.setattr(E, "_observateur", lambda: E.FenetreSuivie(42))
    phrase = "regarde mon écran et remplis le formulaire"
    assert asyncio.run(ecran_resolver.resoudre_ecran(phrase)) == "ok"
    assert recu == [("agent pc : " + phrase, 42)]


@pytest.mark.parametrize("phrase", ["maintenant regarde la fenetre claude et entoure moi les conversations épinglées", "ok jarvis, regarde mon écran",
                                    "est-ce que tu peux regarder mon écran et encadrer le bouton"])
def test_regarde_avec_des_mots_devant_reste_une_demande_de_cadres(phrase):
    assert E.analyser(E.norm(phrase))[0] == "annoter" and not E.demande_action(E.norm(phrase))


def test_maintenant_regarde_et_remplis_agit():
    assert E.demande_action(E.norm("maintenant regarde mon écran et remplis le formulaire"))


def test_une_autre_fenetre_nommee_n_est_pas_remplacee_par_la_regardee(vus):
    tache = "dans la fenêtre claude, clique sur le bouton"
    assert E.viser(tache) == tache and vus["devant"] == []
    assert E.viser("remplis le formulaire de la fenêtre inscription") != "remplis le formulaire de la fenêtre inscription"


def test_commande_tapee_dans_le_hud_aucune_fenetre_devinee(monkeypatch):
    import asyncio

    # la fenêtre juste derrière le HUD peut être n'importe laquelle (l'explorateur) : l'agent choisit d'après les titres
    monkeypatch.setattr(E, "_ouvertes", lambda: [])
    monkeypatch.setattr(E, "_jarvis_devant", lambda: True, raising=False)
    monkeypatch.setattr(E, "_mettre_devant", lambda *a: pytest.fail("aucune fenêtre ne doit être devinée"))
    monkeypatch.setattr(E, "_REGARDEE", (42, time.monotonic()))
    assert asyncio.run(E.viser_pour_agir("regarde mon écran et remplis le formulaire")) is None
    assert E._REGARDEE is None
