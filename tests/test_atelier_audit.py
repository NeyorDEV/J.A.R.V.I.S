"""Atelier 3D : défauts trouvés à l'audit du 15/12/2026 (un test par défaut)."""
import asyncio

import pytest

from core import confirmation
from module import atelier, atelier_script as sc, atelier_ws
from module.atelier_projets import Projets
from module.atelier_script import Resultat
from plugins import atelier_resolver as res
from tests.atelier_faux import CUBE, FauxEffets, bloc, pret, questions


def run(c):
    return asyncio.run(c)


@pytest.fixture
def projets(tmp_path):
    return Projets(tmp_path / "atelier")


@pytest.fixture(autouse=True)
def _propre(monkeypatch):
    monkeypatch.setattr(atelier, "projet_courant", None)
    monkeypatch.setattr(atelier, "_occupe", False)
    monkeypatch.setattr(atelier, "_tache", None)


@pytest.fixture
def vus(monkeypatch):
    v = []
    monkeypatch.setattr(res, "_lancer_en_tache", lambda demande, modif=None: v.append((demande, modif)) or "ok")
    monkeypatch.setattr(res, "_lancer_scan_en_tache", lambda: v.append(("SCAN", None)) or "ok")
    return v


def _creer(projets, f=None):
    return run(atelier.lancer("un cube", f or FauxEffets([pret("cube"), bloc()]), projets))


# ── Façons de demander ──
@pytest.mark.parametrize("phrase", [
    "modélisez-moi une bague", "modéliser un crochet de porte", "peux-tu modéliser un boîtier pour Raspberry Pi ?",
    "est-ce que tu peux me modéliser un porte-clés", "tu peux me modéliser une poignée", "pourrais-tu modéliser un adaptateur",
    "je voudrais que tu modélises une entretoise", "j'aimerais modéliser un pied de meuble", "s'il te plaît modélise-moi un joint",
    "modélise-moi un joint s'il te plaît", "modélise-moi le support de ma caméra", "modélise-moi la pièce cassée de mon étagère",
    "modélise-moi mon prénom en relief", "modélise-moi 4 entretoises de 5 mm", "modélise-moi deux cales", "hey jarvis, modélise un bouchon",
    "fais-moi une modélisation 3D d'un crochet", "fais-moi un support de casque en 3D", "crée-moi un modèle 3D d'une clé",
    "crée une pièce 3D pour fixer un tube", "crée-moi un objet 3D en forme d'étoile", "génère un modèle 3D d'un engrenage",
    "génère-moi un STL d'un support de stylo", "dessine-moi un boîtier en 3D", "conçois-moi une équerre en 3D",
    "fabrique-moi un porte-savon en 3D", "fais-moi un fichier STL pour un crochet", "je veux imprimer en 3D un support de manette, modélise-le",
])
def test_demande_de_modelisation_comprise(vus, phrase):
    assert run(res.resoudre_atelier(phrase)) == "ok", phrase
    assert vus and vus[0][1] is None


@pytest.mark.parametrize("phrase", ["scan cet objet", "peux-tu scanner cet objet", "scanne ça en 3D", "regarde ce que je te montre"])
def test_demande_de_scan_comprise(vus, phrase):
    assert run(res.resoudre_atelier(phrase)) == "ok" and vus == [("SCAN", None)]


@pytest.mark.parametrize("phrase", [
    "génère une image en 3D d'un dragon", "crée-moi un site en 3D", "modélise la situation financière de l'entreprise",
    "fais-moi un modèle d'email", "scanne ça", "comment modéliser une pièce sur Fusion 360", "montre la maison en 3D",
])
def test_phrases_voisines_laissees_aux_autres(vus, phrase):
    assert run(res.resoudre_atelier(phrase)) is None and vus == []


def test_la_demande_garde_ses_accents(vus):
    run(res.resoudre_atelier("modélise-moi une équerre renforcée"))
    assert vus == [("une équerre renforcée", None)]


@pytest.mark.parametrize("phrase,instruction", [
    ("modifie la pièce : ajoute un trou de 3 mm", "ajoute un trou de 3 mm"), ("change le modèle, plus fin", "plus fin"),
    ("agrandis la pièce de 2 mm", "agrandis la pièce de 2 mm"), ("rends la pièce plus épaisse", "rends la pièce plus épaisse"),
    ("ajoute un trou de 3 mm sur la pièce", "ajoute un trou de 3 mm sur la pièce"),
])
def test_modification_en_langage_courant(vus, monkeypatch, phrase, instruction):
    monkeypatch.setattr(atelier, "projet_courant", "cube")
    assert run(res.resoudre_atelier(phrase)) == "ok" and vus == [(instruction, "cube")]


@pytest.mark.parametrize("phrase", ["change le modèle de voix", "change le modèle de langage", "ajoute du lait à la liste"])
def test_modification_ne_vole_pas(vus, monkeypatch, phrase):
    monkeypatch.setattr(atelier, "projet_courant", "cube")
    assert run(res.resoudre_atelier(phrase)) is None and vus == []


# ── Commandes vocales de la pièce ──
@pytest.fixture
def messages(monkeypatch):
    v = []

    async def faux(data, *a, **k):
        v.append(data)

    monkeypatch.setattr(atelier_ws, "gerer", faux)
    return v


@pytest.mark.parametrize("phrase,attendu", [
    ("reviens à la version 2", {"type": "atelier_version", "projet": "cube", "n": 2}),
    ("exporte la pièce en STL", {"type": "atelier_export", "projet": "cube"}),
])
def test_commandes_vocales_de_la_piece(monkeypatch, messages, phrase, attendu):
    monkeypatch.setattr(atelier, "projet_courant", "cube")
    monkeypatch.setattr(res, "_numeros", lambda p: [1, 2, 3])

    async def scenario():
        r = await res.resoudre_atelier(phrase)
        await asyncio.sleep(0)
        return r

    assert run(scenario()) and messages == [attendu]


@pytest.mark.parametrize("phrase", ["reviens à la version précédente", "annule la dernière modification"])
def test_version_precedente(monkeypatch, messages, phrase):
    monkeypatch.setattr(atelier, "projet_courant", "cube")
    monkeypatch.setattr(res, "_numeros", lambda p: [1, 2, 3])

    async def scenario():
        await res.resoudre_atelier(phrase)
        await asyncio.sleep(0)

    run(scenario())
    assert messages == [{"type": "atelier_version", "projet": "cube", "n": 2}]


def test_version_inconnue_est_dite(monkeypatch, messages):
    monkeypatch.setattr(atelier, "projet_courant", "cube")
    monkeypatch.setattr(res, "_numeros", lambda p: [1])
    assert "pas" in run(res.resoudre_atelier("reviens à la version 9")) and messages == []


def test_sans_piece_les_commandes_de_piece_sont_laissees(messages):
    for p in ("reviens à la version 2", "exporte la pièce", "ferme l'atelier de Paul"):
        assert run(res.resoudre_atelier(p)) is None


# ── Occupé, arrêt ──
def test_atelier_actif_des_la_tache_lancee_et_arretable(monkeypatch):
    async def scenario():
        async def long(*a, **k):
            await asyncio.sleep(5)

        monkeypatch.setattr(res, "_travail_scan", long)
        await res.resoudre_atelier("scanne cet objet")   # venv, question d'échelle, photos : avant lancer()
        actif = atelier.atelier_actif()
        refus = await res.resoudre_atelier("modélise-moi un cube")
        stop = await res.resoudre_atelier("arrête la modélisation")
        await asyncio.sleep(0.01)
        return actif, refus, stop, atelier.atelier_actif()

    actif, refus, stop, apres = run(scenario())
    assert actif and "déjà" in refus and stop and not apres


def test_reste_occupe_pendant_la_comparaison(projets):
    vu = []

    class F(FauxEffets):
        def rendre(self, stl, n=3):
            vu.append(atelier.atelier_actif())
            return [b"png"]

    f = F([pret("cube"), bloc(), '{"conforme": true}'])
    run(atelier.lancer("un cube", f, projets, images=[b"j"]))
    assert vu == [True]


def test_studio_et_agent_pc_refuses_pendant_l_atelier(monkeypatch):
    from plugins import agent_pc_resolver, studio_resolver
    monkeypatch.setattr(atelier, "_occupe", True)
    assert "atelier" in run(studio_resolver.resoudre_studio("studio : un outil de tri"))
    assert "atelier" in run(agent_pc_resolver.resoudre_agent_pc("agent pc : range le bureau"))


def test_arreter_l_atelier_n_est_pas_pris_comme_reponse(monkeypatch):
    monkeypatch.setattr(confirmation, "_bandeau", lambda *a: None)
    monkeypatch.setattr(confirmation.parole, "parler", lambda *a, **k: None)
    async def scenario():
        t = asyncio.create_task(confirmation.demander_reponse("Longueur ?", timeout=1))
        await asyncio.sleep(0.01)
        consomme = confirmation.resoudre_confirmation_vocale("arrête l'atelier")
        return consomme, await t

    assert run(scenario()) == (False, None)


# ── Le HUD ne reste jamais sur « génération en cours » ──
def test_echec_de_modification_rend_la_piece_au_hud(projets):
    _creer(projets)
    f = FauxEffets([bloc(), bloc()], [Resultat(False, erreur="a"), Resultat(False, erreur="b")])
    run(atelier.lancer("plus fin", f, projets, "cube"))
    assert f.etats[-1]["actif"] is False and f.etats[-1]["phase"] == "atelier"


def test_erreur_du_modele_libere_le_hud(projets):
    f = FauxEffets([])
    with pytest.raises(IndexError):
        run(atelier.lancer("un cube", f, projets))
    assert f.etats[-1]["actif"] is False


def test_arret_libere_le_hud(projets):
    class F(FauxEffets):
        async def demander(self, q):
            await asyncio.sleep(5)

    f = F([questions("longueur ?")])

    async def scenario():
        t = asyncio.create_task(atelier.lancer("un truc", f, projets))
        await asyncio.sleep(0.2)
        atelier.arreter()
        with pytest.raises(asyncio.CancelledError):
            await t

    run(scenario())
    assert f.etats[-1]["actif"] is False and not atelier.atelier_actif()


def test_comparaison_qui_plante_garde_la_piece(projets):
    f = FauxEffets([pret("cube"), bloc()])   # aucune 3e réponse : le modèle « plante » à la comparaison
    r = run(atelier.lancer("un cube", f, projets, images=[b"j"]))
    assert r["ok"] and f.etats[-1]["phase"] == "atelier"


# ── Questions ──
def test_question_dite_une_seule_fois(projets):
    f = FauxEffets([questions("longueur ?"), bloc()], reponses_user=["3"])
    _creer(projets, f)
    assert "longueur ?" not in f.dit   # effets.demander la dit déjà (core/confirmation.demander_reponse)


@pytest.mark.parametrize("reponse", ["annule", "laisse tomber", "stop"])
def test_annuler_pendant_une_question_abandonne(projets, reponse):
    f = FauxEffets([questions("longueur ?"), bloc()], reponses_user=[reponse])
    r = _creer(projets, f)
    assert not r["ok"] and "abandonne" in r["message"] and len(f.appels_modele) == 1


@pytest.mark.parametrize("brut", ['{"questions": "longueur ?"}', '{"questions": null, "nom": "vis"}', "n'importe quoi"])
def test_reponse_bancale_aux_questions(projets, brut):
    f = FauxEffets([brut, brut, bloc()] if brut.startswith("n") else [brut, bloc()])
    assert _creer(projets, f)["ok"] and f.questions_posees == []


@pytest.mark.parametrize("nom", ['embout 1/4"', "..\\..\\x", "con", "a" * 300, "Pièce à l'étage"])
def test_nom_propose_par_le_modele(projets, nom):
    import json
    r = _creer(projets, FauxEffets([json.dumps({"pret": True, "nom": nom}), bloc()]))
    assert r["ok"] and len(r["projet"]) <= 60 and r["projet"] not in ("con", "pi-ce")


def test_accents_du_nom():
    from module.atelier_projets import nettoyer_nom
    assert nettoyer_nom("Pièce à l'étage") == "piece-a-l-etage"


# ── Cotes ──
CODE_COTES = "import trimesh\nNB_DENTS = 12\nLARGEUR = 20.0; HAUT = 5.0\ndef build():\n    return trimesh.creation.box(extents=[LARGEUR, HAUT, NB_DENTS])\n"


def test_cote_entiere_reste_entiere_et_decimale_reste_decimale():
    c = sc.remplacer_constantes(CODE_COTES, {"NB_DENTS": 14.37, "LARGEUR": 20.0})
    assert "NB_DENTS = 14\n" in c and "LARGEUR = 20.0; HAUT = 5.0" in c


def test_etat_signale_les_cotes_entieres(projets):
    _creer(projets, FauxEffets([pret("cube"), bloc(CODE_COTES)]))
    cotes = atelier.etat_atelier("cube", projets)["cotes"]
    assert cotes["NB_DENTS"]["entier"] and not cotes["LARGEUR"]["entier"]


def test_deux_reglages_simultanes_ne_s_ecrasent_pas(projets):
    _creer(projets)

    class F(FauxEffets):
        def executer(self, code, dossier):
            import time
            time.sleep(0.1)
            return super().executer(code, dossier)

    f = F([])

    async def scenario():
        await asyncio.gather(*(atelier_ws.gerer({"type": "atelier_regler", "projet": "cube", "valeurs": {"SIDE": v}}, f, projets) for v in (11, 12)))

    run(scenario())
    assert [v["n"] for v in projets.versions("cube")] == [1, 2, 3]


def test_reglage_refuse_pendant_une_generation(projets, monkeypatch):
    _creer(projets)
    monkeypatch.setattr(atelier, "_occupe", True)
    f = FauxEffets([])
    run(atelier_ws.gerer({"type": "atelier_regler", "projet": "cube", "valeurs": {"SIDE": 11}}, f, projets))
    assert f.appels_executer == [] and f.dit


# ── Sûreté du script ──
@pytest.mark.parametrize("ligne", [
    "x = np.savetxt('C:/a', [1])", "x = np.fromfile('C:/a')", "x = np.load('C:/a', allow_pickle=True)", "x = trimesh.load('C:/a')",
    "x = trimesh.util.os.getcwd()", "from trimesh.util import os", "import trimesh.interfaces.blender", "x = np.ctypeslib",
    "np.zeros(1).tofile('C:/a')", "trimesh.creation.box().export('C:/a.stl')", "trimesh.creation.box().show()",
])
def test_acces_au_disque_ou_au_systeme_refuses(ligne):
    assert sc.verifier_code(ligne + "\nimport numpy as np\nimport trimesh\ndef build():\n    return 1\n"), ligne


def test_le_code_ordinaire_reste_accepte():
    assert sc.verifier_code(CUBE) == [] and sc.verifier_code(CODE_COTES) == []


# ── Trouvé aux essais réels (vrai Gemini) ──
def test_le_venv_sait_extruder_un_profil():
    from module import atelier_env
    assert {"shapely", "mapbox_earcut"} <= set(atelier_env.PAQUETS)
    assert sc.verifier_code("import shapely\nimport trimesh\ndef build():\n    return 1\n") == []


def test_piece_en_trop_de_morceaux_est_refaite_une_fois(projets):
    eclatee = Resultat(True, None, {"ferme": True, "volume": 1.0, "dims": [1, 1, 1], "pieces": 21})
    f = FauxEffets([pret(), bloc(), bloc()], [eclatee, Resultat(True)])
    assert _creer(projets, f)["ok"] and len(f.appels_executer) == 2 and "21" in f.appels_modele[2][1]


def test_beaucoup_de_morceaux_voulus_finissent_par_passer(projets):
    douze = Resultat(True, None, {"ferme": True, "volume": 1.0, "dims": [1, 1, 1], "pieces": 12})
    assert _creer(projets, FauxEffets([pret(), bloc(), bloc()], [douze, douze]))["ok"]


def test_une_constante_jamais_lue_n_a_pas_de_curseur(projets):
    code = "import trimesh\nSIDE = 10.0\nMORTE = 3.0\ndef build():\n    return trimesh.creation.box(extents=[SIDE] * 3)\n"
    _creer(projets, FauxEffets([pret("cube"), bloc(code)]))
    assert list(atelier.etat_atelier("cube", projets)["cotes"]) == ["SIDE"]


def test_cote_torx_imposee_au_modele():
    from module import atelier
    texte = atelier.cotes_normalisees("un torx 7")
    assert "T7" in texte and "2,08 mm" in texte and "embout" in texte
    assert "3,95 mm" in atelier.cotes_normalisees("un embout Torx T20")
    assert atelier.cotes_normalisees("un support de 7 cm") == "" and atelier.cotes_normalisees("un torx 99") == ""


def test_cote_reglee_a_la_voix_par_numero_ou_par_nom(monkeypatch):
    import asyncio
    from module import atelier
    from plugins import atelier_resolver as r
    envois = []
    monkeypatch.setattr(atelier, "projet_courant", "embout")
    monkeypatch.setattr(r, "_noms_cotes", lambda p: ["LONGUEUR_TIGE", "DIAMETRE_TETE", "DIAMETRE_TIGE"])
    monkeypatch.setattr(r, "_tache_hud", envois.append)
    monkeypatch.setattr(r, "_annoncer", lambda: None)
    dire = lambda t: asyncio.run(r.resoudre_atelier(t))
    for phrase, nom, v in (("mets la cote 2 à 30", "DIAMETRE_TETE", 30.0), ("mets la cote numéro un à 2,5 mm", "LONGUEUR_TIGE", 2.5),
                           ("passe la longueur de la tige à 40 millimètres", "LONGUEUR_TIGE", 40.0)):
        envois.clear()
        assert dire(phrase) and envois == [{"type": "atelier_regler", "projet": "embout", "valeurs": {nom: v}}], phrase
    envois.clear()
    assert "2 et 3" in dire("mets le diamètre à 5") and not envois   # deux cotes possibles : on demande le numéro
    assert "3 cotes" in dire("mets la cote 9 à 5") and not envois
    assert dire("mets le volume à 50") is None and dire("mets une alarme à 8") is None


def test_demandes_sans_verbe_et_pronoms(monkeypatch):
    import asyncio
    import plugins.atelier_resolver as r
    from module import atelier
    recus = []
    monkeypatch.setattr(r, "_lancer_en_tache", lambda d, p=None: recus.append(("modele", d, p)) or "ok")
    monkeypatch.setattr(r, "_tache_hud", lambda m: recus.append(("hud", m["type"])))
    monkeypatch.setattr(r, "_occupation", lambda: None)
    monkeypatch.setattr(r, "_annoncer", lambda: None)
    monkeypatch.setattr(r, "_noms_cotes", lambda p: ["DIAMETRE", "LONGUEUR"])
    monkeypatch.setattr(atelier, "projet_courant", "vis")
    for phrase in ("je voudrais un support en 3D", "il me faut un support en 3D", "agrandis-la", "fais-la plus grande",
                   "exporte-la en STL", "télécharge le STL"):
        recus.clear()
        assert asyncio.run(r.resoudre_atelier(phrase)) and recus, phrase
    assert "25 millimètres" in asyncio.run(r.resoudre_atelier("mets la cote 2 à 2,5 cm"))
