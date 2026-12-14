"""Corrections issues de l'essai de la palette de commandes : chaque phrase fait ce qu'elle annonce (rien n'agit sur le vrai PC)."""
import asyncio

import pytest

pytest.importorskip("google.genai")   # la CI n'installe pas l'appli


def run(coro):
    return asyncio.run(coro)


# ---------- âge, caméra, scène ----------

def test_age_du_createur(monkeypatch):
    from core import shared
    from plugins import perso_resolver as p
    monkeypatch.setattr(shared, "ACTIVE_SPEAKER", "neyor", raising=False)
    monkeypatch.setattr(p, "_age_du_createur", lambda: 19)
    assert "19 ans" in run(p.resoudre_perso("J'ai quel âge ?"))


def test_age_inconnu_pour_un_invite(monkeypatch):
    from core import shared
    from plugins import perso_resolver as p
    monkeypatch.setattr(shared, "ACTIVE_SPEAKER", "guest", raising=False)
    monkeypatch.setattr(p, "_age_du_createur", lambda: 19)
    assert "ne connais pas" in run(p.resoudre_perso("J'ai quel âge ?"))


def test_regarde_moi_lance_la_camera(monkeypatch):
    import module.vision_module as vm
    from plugins import perso_resolver as p
    vus = []

    async def faux(q=None):
        vus.append(q)
        return "Vous souriez."
    monkeypatch.setattr(vm, "vision_camera", faux)
    assert run(p.resoudre_perso("Regarde-moi")) == "Vous souriez."
    assert vus == ["Regarde-moi"]


def test_scene_va_a_home_assistant(monkeypatch):
    import core.ha_mcp_client as ha
    from plugins import perso_resolver as p
    ordres = []

    async def faux(instruction):
        ordres.append(instruction)
        return "ok"
    monkeypatch.setattr(ha, "executer_action_ha", faux)
    run(p.resoudre_perso("Active la scène cinéma"))
    assert len(ordres) == 1 and ordres[0].endswith("cinema")


@pytest.mark.parametrize("phrase", ["quel âge a la Lune", "regarde la télé", "active le mode cinéma", "active la scène"])
def test_perso_ignore_le_reste(phrase):
    from plugins import perso_resolver as p
    assert run(p.resoudre_perso(phrase)) is None


# ---------- protection en temps réel ----------

@pytest.fixture
def av(monkeypatch):
    from core import shared
    from plugins import protection_resolver as pr
    ecrit = []
    monkeypatch.setattr("core.micro._ecrire_config", lambda d: ecrit.append(d))
    monkeypatch.setattr(shared, "AV_LIVE_PROTECTION_ENABLED", False, raising=False)
    questions = []

    async def confirmer(ws, q, *a, **k):
        questions.append(q)
        return av.reponse
    av.reponse = True
    monkeypatch.setattr("core.confirmation.demander_confirmation", confirmer)
    av.ecrit, av.questions, av.shared, av.pr = ecrit, questions, shared, pr
    return av


def test_active_la_protection(av):
    assert "activée" in run(av.pr.resoudre_protection("Active la protection en temps réel"))
    assert av.ecrit == [{"av_live_protection": True}] and av.shared.AV_LIVE_PROTECTION_ENABLED is True


def test_desactiver_demande_confirmation(av):
    av.shared.AV_LIVE_PROTECTION_ENABLED = True
    av.reponse = False
    assert "laisse" in run(av.pr.resoudre_protection("Désactive la protection antivirus"))
    assert av.ecrit == [] and av.shared.AV_LIVE_PROTECTION_ENABLED is True
    av.reponse = True
    assert "désactivée" in run(av.pr.resoudre_protection("Désactive la protection antivirus"))
    assert av.ecrit == [{"av_live_protection": False}]


def test_etat_securite_live(av):
    assert "désactivée" in run(av.pr.resoudre_protection("Sécurité live"))


# ---------- zoom sans carte, reprise sans tâche ----------

def test_zoom_sans_globe_ne_lance_pas_zoom(monkeypatch):
    from core import shared
    from module import globe_local as g
    monkeypatch.setattr(shared, "GLOBE_VISIBLE", False, raising=False)
    for phrase in ("Zoome", "Dézoome", "zoom"):
        assert "Aucune carte" in run(g.traiter_globe_local(phrase))


def test_zoom_avec_globe_visible_agit(monkeypatch):
    from core import shared
    from module import globe_local as g
    envoyes = []

    async def faux(**k):
        envoyes.append(k)
    monkeypatch.setattr(shared, "GLOBE_VISIBLE", True, raising=False)
    monkeypatch.setattr(g, "envoyer_commande_globe", faux)
    run(g.traiter_globe_local("Zoome"))
    assert envoyes == [{"globe_action": "zoom_in"}]


def test_reprendre_sans_tache_recente(monkeypatch):
    from module import agent_pc
    from plugins import agent_pc_resolver as r
    monkeypatch.setattr(agent_pc, "reprise", lambda *a, **k: None)
    assert "pas de tâche" in run(r.resoudre_agent_pc("Reprends la tâche"))


# ---------- télé : reprendre la lecture ----------

def test_reprends_la_tele(monkeypatch):
    from plugins import tv_resolver as tv
    cmds = []

    async def faux(c):
        cmds.append(c)
        return True
    monkeypatch.setenv("TV_IP", "127.0.0.1")
    monkeypatch.setattr(tv, "adb_command", faux)
    assert "reprise" in run(tv.resoudre_tv_localement("Reprends la télé")).lower()
    assert cmds == ["input keyevent 126"]


def test_reprends_la_tele_non_configuree(monkeypatch):
    from plugins import tv_resolver as tv
    monkeypatch.delenv("TV_IP", raising=False)
    assert "configurée" in run(tv.resoudre_tv_localement("Reprends la télé"))


# ---------- notes et tâches locales ----------

@pytest.fixture
def listes(tmp_path, monkeypatch):
    from plugins import list_manager as lm
    monkeypatch.setattr(lm, "_LISTES_PATH", str(tmp_path / "listes.json"))
    lm._ecrire_listes({"courses": ["lait"], "notes": ["appeler Léo"], "todo": ["payer le loyer"]})
    notifs = []

    async def rien():
        notifs.append(1)
    monkeypatch.setattr(lm, "_notifier_web", rien)
    reponse = {"v": True}

    async def confirmer(ws, q, *a, **k):
        lm.questions.append(q)
        return reponse["v"]
    lm.questions, lm.reponse = [], reponse
    monkeypatch.setattr("core.confirmation.demander_confirmation", confirmer)
    return lm


def test_efface_mes_notes_confirme(listes):
    assert "effacées" in run(listes.resoudre_listes_locales("Efface mes notes"))
    assert listes._relire_listes()["notes"] == [] and listes._relire_listes()["todo"] == ["payer le loyer"]
    assert listes.questions == ["Effacer toutes vos notes ?"]


def test_efface_mes_notes_refuse(listes):
    listes.reponse["v"] = False
    run(listes.resoudre_listes_locales("Efface mes notes"))
    assert listes._relire_listes()["notes"] == ["appeler Léo"]


def test_efface_mes_taches(listes):
    run(listes.resoudre_listes_locales("Efface mes tâches"))
    assert listes._relire_listes() == {"courses": ["lait"], "notes": ["appeler Léo"], "todo": []}


def test_montre_mes_taches_les_lit(listes):
    assert "payer le loyer" in run(listes.resoudre_listes_locales("Montre mes tâches"))


def test_fichier_notes_n_est_pas_la_liste(listes):
    assert run(listes.resoudre_listes_locales("Ouvre le fichier notes")) is None


# ---------- garde-fou du routeur d'intentions ----------

@pytest.mark.parametrize("phrase,fonction,attendu", [
    ("Active les parkings", "afficher_widget", False),
    ("Montre la météo", "afficher_widget", True),
    ("Reprends la télé", "controle_musique", False),
    ("Reprends la musique", "controle_musique", True),
    ("Baisse le volume du HomePod", "volume", False),
    ("Baisse le volume", "volume", True),
    ("Zoome", "lancer_application", False),
    ("Ouvre Zoom", "lancer_application", True),
    ("Éteins la lumière", "tv", True),
])
def test_intention_coherente(phrase, fonction, attendu):
    from core.intent_dispatcher import intention_coherente
    assert intention_coherente(phrase, fonction) is attendu


# ---------- couches de la Vue de Dieu quand elle est fermée ----------

def test_active_les_parkings_vue_fermee(monkeypatch):
    from plugins import vue_de_dieu_resolver as v
    appels = []

    async def ouvrir():
        return "J'active la vue de Dieu. Le chargement prend quelques secondes."

    async def activer(noms):
        appels.append(noms)
    monkeypatch.setattr(v.vdd, "installee", lambda: True)
    monkeypatch.setattr(v.vdd, "ouverte", False, raising=False)
    monkeypatch.setattr(v, "_ouvrir_vue", ouvrir)
    monkeypatch.setattr(v, "_activer_apres_ouverture", activer)

    async def go():
        r = await v._couche_vue_fermee("active les parkings")
        await asyncio.sleep(0)
        return r
    assert "parkings" in run(go()) and appels == [["parkings"]]


def test_desactive_les_parkings_vue_fermee():
    from plugins import vue_de_dieu_resolver as v
    assert "pas ouverte" in run(v._couche_vue_fermee("désactive les parkings".replace("é", "e")))


def test_couche_inconnue_laissee_aux_autres():
    from plugins import vue_de_dieu_resolver as v
    assert run(v._couche_vue_fermee("active la meteo")) is None


def test_stop_l_autopilote_arrete_les_agents(monkeypatch):
    from module import agent_pc, agent_web, studio
    from plugins import agent_web_resolver as r
    arretes = []
    for m in (agent_pc, agent_web, studio):
        monkeypatch.setattr(m, "arreter", lambda m=m: arretes.append(m.__name__) or True)
    assert "interromps" in run(r.resoudre_agent_web("Stop l'autopilote")).lower()
    assert len(arretes) == 3


def test_trie_mes_fichiers_n_ouvre_pas_l_explorateur(monkeypatch):
    import subprocess
    from plugins import app_launcher_resolver as a
    lances = []
    monkeypatch.setattr(subprocess, "Popen", lambda *x, **k: lances.append(x))
    assert run(a.resoudre_apps_localement("Trie mes fichiers par type")) is None and lances == []
    assert "Explorateur" in run(a.resoudre_apps_localement("Ouvre mes fichiers")) and len(lances) == 1


def test_les_services_google_ne_partent_pas_vers_un_agent():
    from core.intent_dispatcher import intention_coherente
    for phrase in ("Réponds au dernier email", "Partage le document budget avec Clara", "Crée un Google Doc pour mes notes", "Modifie l'événement de demain à 15 heures"):
        assert not intention_coherente(phrase, "tache_web") and not intention_coherente(phrase, "tache_pc"), phrase
    for phrase in ("Va sur Leboncoin et cherche une PS5", "Trie mes fichiers par type"):
        assert intention_coherente(phrase, "tache_web") and intention_coherente(phrase, "tache_pc"), phrase


def test_ouvrir_la_maison_3d(monkeypatch):
    from module import commandes_locales_sections as s
    envoyes = []
    monkeypatch.setattr(s, "_safe_ws_send", envoyes.append)
    monkeypatch.setattr(s.maison, "charger", lambda: {"pieces": [{"id": "salon"}], "appareils": []})
    monkeypatch.setattr(s.maison, "message_hud", lambda: "plan")
    for phrase in ("ouvre la maison 3d", "ouvre ma maison en 3d", "maison 3d", "montre la maison en 3d", "ouvre la vue 3d de la maison"):
        assert "domotique" in str(run(s._commandes_identite_hud(phrase))), phrase
    assert len(envoyes) == 10   # le plan puis l'ouverture, pour chacune
    monkeypatch.setattr(s.maison, "charger", lambda: {"pieces": [], "appareils": []})
    assert "crée ma maison" in str(run(s._commandes_identite_hud("ouvre la maison 3d"))) and len(envoyes) == 10


def test_ouvrir_les_echecs(monkeypatch):
    from module import echecs_local as e
    async def rien(msg):
        pass
    monkeypatch.setattr(e, "diffuser_echecs", rien)
    for phrase in ("ouvre les échecs", "ouvre le jeu d'échecs", "ouvre l'échiquier 3D", "affiche les echecs"):
        assert "plateau" in str(run(e.resoudre_echecs_localement(phrase))), phrase
