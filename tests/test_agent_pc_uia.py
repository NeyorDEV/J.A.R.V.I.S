"""Agent PC, tâche 8 : UI Automation (étage 2), sur un faux arbre de contrôles."""
import asyncio

import pytest

# CI minimale (pytest, requests, defusedxml seulement) : sans les dépendances de l'appli, ces tests s'ignorent
pytest.importorskip("google.genai")
pytest.importorskip("chess")

from agent_pc_faux import FauxModele, FauxSysteme, FauxUIA
from module.agent_pc import AgentPC
from module.agent_pc_outils import OutilsPC
from module.agent_pc_uia import formater_arbre

BLOC = "Sans titre - Bloc-notes"


def run(coro):
    return asyncio.run(coro)


def fabrique(fenetres, reponse=True, actions=None, protegees=(), systeme=None):
    uia = FauxUIA(fenetres, actions, protegees)
    questions = []

    async def confirmer(q):
        questions.append(q)
        return reponse
    return OutilsPC(systeme or FauxSysteme(), confirmer, lambda ev, **d: None, uia=uia), uia, questions


def test_lire_fenetre_numerote_et_plafonne():
    uia = FauxUIA({BLOC: [{"nom": f"B{i}"} for i in range(5)]})
    d = uia.lire_fenetre(BLOC, max_elements=3)
    assert list(d["elements"]) == [1, 2, 3] and d["elements"][1]["nom"] == "B0"
    assert "[3]" in formater_arbre(d) and "[4]" not in formater_arbre(d)


def test_champ_secret_marque_et_sans_valeur():
    o, uia, q = fabrique({"Connexion": [{"nom": "Identifiant", "role": "champ", "valeur": "neyor"}, {"nom": "Mot de passe", "role": "champ", "secret": True, "valeur": "hunter2"}]})
    r = run(o.executer("voir_fenetre", {"titre": "Connexion"}))
    assert "Identifiant" in r and "neyor" in r and "hunter2" not in r and "secret" in r.lower()


def test_saisir_dans_un_champ_secret_refuse_sans_demander():
    o, uia, q = fabrique({"Connexion": [{"nom": "Mot de passe", "role": "champ", "secret": True}]})
    run(o.executer("voir_fenetre", {"titre": "Connexion"}))
    r = run(o.executer("saisir", {"ref": 1, "texte": "hunter2"}))
    assert r.startswith("Refusé") and uia.saisies == [] and q == []


def test_saisir_dans_un_champ_dont_le_nom_evoque_un_secret():
    o, uia, q = fabrique({"Paiement": [{"nom": "Numéro de carte", "role": "champ"}]})
    run(o.executer("voir_fenetre", {"titre": "Paiement"}))
    assert run(o.executer("saisir", {"ref": 1, "texte": "4970"})).startswith("Refusé") and uia.saisies == []


def test_bouton_qui_engage_demande_l_autorisation():
    o, uia, q = fabrique({"Mails": [{"nom": "Supprimer"}, {"nom": "Annuler"}]})
    run(o.executer("voir_fenetre", {"titre": "Mails"}))
    run(o.executer("cliquer", {"ref": 2}))
    assert q == [] and uia.clics == ["Annuler"]
    run(o.executer("cliquer", {"ref": 1}))
    assert len(q) == 1 and "Supprimer" in q[0] and uia.clics == ["Annuler", "Supprimer"]


def test_bouton_qui_engage_refuse_ne_clique_pas():
    o, uia, q = fabrique({"Mails": [{"nom": "Envoyer"}]}, reponse=False)
    run(o.executer("voir_fenetre", {"titre": "Mails"}))
    assert run(o.executer("cliquer", {"ref": 1})).startswith("Refusé") and uia.clics == []


def test_touche_dangereuse_refusee():
    o, uia, q = fabrique({BLOC: []})
    assert run(o.executer("touche", {"combinaison": "shift+delete"})).startswith("Refusé") and uia.touches == []
    run(o.executer("touche", {"combinaison": "ctrl+s"}))
    assert uia.touches == ["ctrl+s"]


def test_la_fenetre_de_jarvis_n_est_jamais_pilotee():
    o, uia, q = fabrique({"J.A.R.V.I.S Interface": [{"nom": "x"}]})
    assert run(o.executer("voir_fenetre", {"titre": "Interface"})).startswith("Refusé")


def test_fenetre_protegee_administrateur():
    o, uia, q = fabrique({"Gestionnaire des tâches": [{"nom": "x"}]}, protegees=["Gestionnaire des tâches"])
    r = run(o.executer("voir_fenetre", {"titre": "tâches"}))
    assert r.startswith("Impossible") and "administrateur" in r


def test_element_inconnu_et_fenetre_inconnue():
    o, uia, q = fabrique({BLOC: [{"nom": "Zone"}]})
    run(o.executer("voir_fenetre", {"titre": "Bloc"}))
    assert run(o.executer("cliquer", {"ref": 9})).startswith("Aucun")
    assert run(o.executer("voir_fenetre", {"titre": "Photoshop"})).startswith(("Erreur", "Aucun"))


def test_l_agent_saisit_et_enregistre_dans_un_faux_bloc_notes():
    systeme = FauxSysteme(dossiers=["C:\\Users\\neyor\\Documents"], fenetres=[{"titre": BLOC, "processus": "notepad.exe", "premier_plan": True}])

    def enregistrer(uia):
        systeme.ecrire("C:\\Users\\neyor\\Documents\\note.txt", uia.fenetres[BLOC][0]["valeur"])
    o, uia, q = fabrique({BLOC: [{"nom": "Zone de texte", "role": "champ"}, {"nom": "Enregistrer"}]}, actions={"Enregistrer": enregistrer}, systeme=systeme)
    scenario = [("voir_fenetre", {"titre": "Bloc-notes"}), ("saisir", {"ref": 1, "texte": "Courses : pain, lait"}), ("cliquer", {"ref": 2}), ("terminer", {"resume": "Note enregistrée."})]
    agent = AgentPC(o, FauxModele(scenario), ["faux"])
    assert run(agent.executer("écris une note dans le bloc-notes")) == "Note enregistrée."
    assert systeme.fichiers["C:\\Users\\neyor\\Documents\\note.txt"] == "Courses : pain, lait"
    assert len(q) == 1 and "Enregistrer" in q[0]   # l'enregistrement a demandé l'autorisation


def test_sequences_de_touches():
    import pytest
    from module.agent_pc_uia import sequence_touches
    assert sequence_touches("ctrl+shift+s") == "{Ctrl}{Shift}s" and sequence_touches("alt+F4") == "{Alt}{F4}" and sequence_touches("enter") == "{Enter}"
    for mauvaise in ("", "ctrl+", "bidule+a", "ctrl+azerty"):
        with pytest.raises(ValueError):
            sequence_touches(mauvaise)


def test_declarations_selon_les_etages():
    from module.agent_pc import _declarations
    noms = lambda *a: {f.name for t in _declarations(*a) for f in t.function_declarations}  # noqa: E731
    assert "voir_fenetre" not in noms() and {"voir_fenetre", "cliquer", "saisir", "touche"} <= noms(True)


def test_la_vue_redonne_l_arbre_de_la_fenetre_pilotee():
    systeme = FauxSysteme(fenetres=[{"titre": BLOC, "processus": "notepad.exe", "premier_plan": True}])
    o, uia, q = fabrique({BLOC: [{"nom": "Zone de texte", "role": "champ"}]}, systeme=systeme)
    modele = FauxModele([("voir_fenetre", {"titre": "Bloc-notes"}), ("liste_fenetres", {}), ("terminer", {"resume": "ok"})])
    run(AgentPC(o, modele, ["faux"]).executer("tâche"))
    assert "Zone de texte" in str(modele.contenus[2])   # au tour suivant, l'arbre est dans la vue sans rappeler voir_fenetre
