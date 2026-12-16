"""Banc de test de la chaîne de résolution locale (core/traitement._resoudre_localement).

Toute action réelle est neutralisée : lancements, taskkill, ADB, Deezer, réseau, IA,
écritures de mémoire / listes / alarmes, boîtes de dialogue. Pour chaque phrase, on
enregistre le resolver qui répond, le début de sa réponse et les effets qu'il aurait eus.
Usage : python banc_chaine.py sortie.json
"""
import asyncio
import builtins
import json
import os
import subprocess
import sys
import tempfile
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import racine_isolee
SORTIE = os.path.abspath(sys.argv[1])   # avant le chdir vers la copie
RACINE = racine_isolee.creer()   # copie jetable : le banc n'écrit jamais dans le vrai data/ ni la vraie config
sys.path.insert(0, os.path.join(RACINE, "backend"))
sys.path.insert(0, os.path.join(RACINE, "tools"))
os.chdir(RACINE)
# Données de la copie jetable que certaines phrases de la palette supposent (jamais celles de l'utilisateur : ni mémoire, ni mails)
import shutil
os.makedirs(os.path.join(RACINE, "data"), exist_ok=True)
json.dump({"macros": [{"nom": "mode cinéma", "etapes": ["baisse la lumière du salon", "lance netflix sur la télé"]}]},
          open(os.path.join(RACINE, "data", "macros.json"), "w", encoding="utf-8"), ensure_ascii=False)
if os.path.isdir(os.path.join(racine_isolee.VRAIE, "data", "skills")):
    shutil.copytree(os.path.join(racine_isolee.VRAIE, "data", "skills"), os.path.join(RACINE, "data", "skills"))

LLM = bool(os.environ.get("BANC_LLM"))   # vrai Gemini (seul hôte réseau ouvert) ; les actions qu'il choisit sont notées, jamais exécutées
EFFETS = []
ACTIONS_IA = []


def note(*x):
    EFFETS.append(" ".join(str(v)[:60] for v in x))


# ── Effets système neutralisés (avant tout import) ──
subprocess.Popen = lambda *a, **k: note("popen", a[0] if a else "")
subprocess.run = lambda *a, **k: note("run", a[0] if a else "") or subprocess.CompletedProcess(a, 0, b"", b"")
subprocess.call = lambda *a, **k: note("call", a[0] if a else "") or 0
os.startfile = lambda *a, **k: note("startfile", a)
os.system = lambda *a, **k: note("system", a) or 0
webbrowser.open = lambda *a, **k: note("web", a[0] if a else "")
import pyautogui
for _n in ("press", "hotkey", "click", "doubleClick", "moveTo", "typewrite", "write", "keyDown", "keyUp", "scroll"):
    setattr(pyautogui, _n, (lambda n: lambda *a, **k: note("pyautogui." + n, a))(_n))
pyautogui.screenshot = lambda *a, **k: note("screenshot", a)

import core.shared as shared
builtins.CONNECTED_CLIENTS = shared.CONNECTED_CLIENTS
import core.parole as _parole
_parole.parler = lambda *a, **k: note("parler", a[0] if a else "")   # plus de builtins.parler : les plugins appellent core.parole.parler
import core.web_bridge  # noqa: F401  (builtins send_web_*)
import gardes
gardes.installer(note, RACINE, hotes_ok=["generativelanguage.googleapis.com"] if LLM else [])   # réseau, processus, clavier, suppressions, confirmations, agents : tout est bloqué et noté « GARDE: » (avant le chargement des plugins)
import module.alarm_manager as am
am.ALARM_FILE = os.path.join(tempfile.mkdtemp(), "alarmes.json")

from core.chargement_plugins import _charger_plugins
_charger_plugins()
import module.globe_local  # noqa: F401
from pycaw.pycaw import AudioUtilities as _au   # le volume du PC ne doit ni bouger ni décider du résultat
_volume = type("V", (), {"GetMasterVolumeLevelScalar": lambda s: 0.37, "SetMasterVolumeLevelScalar": lambda s, v, c: note("volume_pc", round(v, 2))})()
_au.GetSpeakers = staticmethod(lambda: type("S", (), {"EndpointVolume": _volume})())
import module.notifications_windows as _notifs   # jamais les vraies notifications ni les vrais dossiers dans une sortie de banc
_notifs.lire = lambda: []
import module.quotidien as _quotidien
_quotidien.phrase_disque = lambda racine: note("disque") or "DISQUE"
import core.traitement as tr

# ── Effets des plugins neutralisés ──
import plugins.tv_resolver as tv
async def _adb(c): note("adb", c); return True
tv.adb_command = _adb
tv.send_magic_packet = lambda *a, **k: note("wol")
async def _tvvol(d, s=5): note("tv_volume", d, s); return "TV_VOLUME"
tv.tv_volume = _tvvol
tv.rechercher_sur_youtube = lambda r: None
async def _nos(*a, **k): pass


class _AsyncioSans:
    """asyncio du module visé seulement (modifier asyncio lui-même changeait toute la chaîne : plus de create_task pour les agents)."""
    def __init__(self, **remplacements):
        self.__dict__.update(remplacements)

    def __getattr__(self, nom):
        return getattr(asyncio, nom)


tv.asyncio = _AsyncioSans(sleep=_nos)

import module.commandes_locales_sections as cls
import module.commandes_locales as cl
for _n in ["deezer_piste_suivante", "deezer_piste_precedente", "deezer_arreter", "deezer_basculer_lecture", "deezer_regler_volume",
           "deezer_chercher", "deezer_demarrer", "deezer_lancer_playlist", "deezer_flow", "deezer_reprendre", "deezer_fermer"]:
    async def _f(*a, _n=_n, **k):
        note(_n, *a); return _n.upper()
    setattr(cls, _n, _f)
cls.afficher_dossier = lambda c: note("afficher_dossier", c) or (True, "")
cls._demarrer_appli_travail = lambda *a, **k: note("lance_app", a[0]) or True
cls._arreter_appli = lambda *a, **k: note("ferme_app", a[0]) or True
cls.disposer_fenetres_dossiers = lambda: note("mosaique") or "MOSAIQUE"
async def _mode(*a, **k): note("mode"); return "MODE"
cls.mode_travail = cls.mode_gaming = cls.mode_rocket_league = _mode
cl.generer_image_ia = lambda *a, **k: note("image_ia", a) or None
cl.generer_affiche_ia = lambda *a, **k: note("affiche_ia", a) or None
cl.lancer_competence_vocale = lambda *a, **k: note("competence", a) or "COMPETENCE"
cl.fabriquer_competence = lambda *a, **k: note("creer_competence", a) or "CREE"
cl.retirer_competence = lambda *a, **k: note("suppr_competence", a) or "SUPPR"
async def _rien(*a, **k): note("hud", a[0] if a else "")
cl.envoyer_carte_contextuelle = _rien

import plugins.app_launcher_resolver as alr
alr._demarrer_appli_travail = lambda *a, **k: note("lance_app", a[0]) or True
alr.mode_travail = alr.mode_gaming = alr.mode_rocket_league = _mode

import plugins.memory_resolver as mr
mr.noter_en_memoire = lambda *a, **k: note("memoire+", a)
mr.oublier_memoire = lambda *a, **k: note("memoire-", a) or True
mr.supprimer_souvenir_semantique = lambda *a, **k: note("souvenir-", a) or False
import module.memory_manager as mm
async def _conso(): note("consolidation"); return True
mm.consolider_memoire_ia = _conso

import plugins.list_manager as lm
_listes_tmp = os.path.join(tempfile.mkdtemp(), "listes.json")
json.dump({"courses": ["Lait", "Pain"], "notes": [], "todo": []}, open(_listes_tmp, "w"))
lm._LISTES_PATH = _listes_tmp
lm._ecrire_listes = lambda d: note("listes_sauvees", d.get("courses"))
async def _notif(): pass
lm._notifier_web = _notif

import plugins.os_autopilot_resolver as oar
async def _auto(c): note("AUTOPILOTE", c); return "AUTOPILOTE"
oar.lancer_autopilote = _auto

import plugins.dev_swarm_resolver as dsr
async def _swarm(*a, **k): note("ESSAIM", a[0] if a else "")
dsr.run_dev_swarm_process = _swarm

import plugins.image_search_resolver as isr
isr.images_par_moteur = lambda *a, **k: note("images_web", a[0]) or []
import plugins.image_edit_resolver as ier
ier._choisir_fichier_image_dialog = lambda: note("dialogue_image") or None

import module.network_radar as nr
nr.get_radar_data = lambda: note("radar") or []
nr.get_radar_summary = lambda d: "RADAR"

import module.echecs_local as el
async def _diff(d): note("echecs", d.get("action"))
el.diffuser_echecs = _diff
el.asyncio = _AsyncioSans(create_task=lambda c: c.close())

import plugins.document_generator_resolver as dgr
for _n in dir(dgr):
    if _n.startswith(("_generer", "generer", "_fusionner", "_appel")) and callable(getattr(dgr, _n)):
        if asyncio.iscoroutinefunction(getattr(dgr, _n)):
            async def _g(*a, _n=_n, **k): note("document", _n); return None
        else:
            _g = (lambda _n: lambda *a, **k: note("document", _n) or (None, 0))(_n)
        setattr(dgr, _n, _g)

import module.globe_local as gl
for _n in dir(gl):
    if _n.startswith(("_position", "geocode", "nom_lieu")) and callable(getattr(gl, _n)):
        async def _geo(*a, _n=_n, **k): note("globe", _n); return None
        setattr(gl, _n, _geo)
import unicodedata
_VILLES = {"tokyo": (35.68, 139.69), "paris": (48.85, 2.35), "lyon": (45.76, 4.84), "nantes": (47.22, -1.55), "saint-etienne": (45.43, 4.39), "annecy": (45.9, 6.13)}


async def _geocode_banc(nom, *a, **k):
    """Géocodage sans réseau : quelques villes connues, le reste est introuvable."""
    cle = "".join(c for c in unicodedata.normalize("NFD", str(nom).lower()) if unicodedata.category(c) != "Mn").strip()
    if cle in _VILLES:
        return {"nom": str(nom), "lat": _VILLES[cle][0], "lon": _VILLES[cle][1], "importance": 0.9, "rang": 16}
    return None
gl.geocode_lieu_detaille = builtins.geocode_lieu_detaille = core.web_bridge.geocode_lieu_detaille = _geocode_banc

import plugins.recipe_resolver as rr  # noqa: F401

import core.module_catalogue as mc
ANNONCES = []
mc._safe_ws_send = lambda m: ANNONCES.append(json.loads(m))   # annonces module_trouve au HUD, captées au lieu d'être envoyées
builtins.client = None  # aucun appel Gemini
import core.speech as _speech_mod
_parler_banc = lambda texte="", *a, **k: EFFETS.append("parler " + str(texte)[:220])

if LLM:
    from dotenv import dotenv_values
    from google import genai
    _cle = dotenv_values(os.path.join(racine_isolee.VRAIE, ".env")).get("GEMINI_API_KEY", "")   # seule clé lue : ni Groq, ni Claude, ni les autres
    assert _cle, "GEMINI_API_KEY absente du .env"
    shared.GEMINI_API_KEY, shared.gemini_actif = _cle, True
    shared.client = builtins.client = genai.Client(api_key=_cle)
    import core.llm_chat as _lc
    _lc.est_connecte_internet = lambda: True
    import core.mesure_gemini as _mg
    _mg.installer()
    async def _noter_action(action, data, block, texte, reponse_propre):
        ACTIONS_IA.append(block[:200])
    tr.executer_action = _noter_action


def reinitialiser():
    shared.ACTIVE_SPEAKER = builtins.ACTIVE_SPEAKER = os.environ.get("BANC_LOCUTEUR", "neyor")
    shared.attente_nom_dossier = False
    shared.attente_nom_app = False
    shared.CHESS_GAME = None
    shared.CHESS_GAME_ACTIVE = False
    builtins.recipe_context = None
    builtins.FORCE_LOCAL_MODE = False
    ier._attente_modif_image["actif"] = False


async def passer(phrase):
    EFFETS.clear()
    ANNONCES.clear()
    reinitialiser()
    try:
        if LLM:
            ACTIONS_IA.clear()
            shared.historique.clear()
            await tr._traiter_reponse_ia_impl(phrase)
            return {"parole": [e[7:] for e in EFFETS if e.startswith("parler")][:4], "actions": list(ACTIONS_IA), "gardes": [e for e in EFFETS if e.startswith("GARDE:")]}
        rep = await tr._resoudre_localement(phrase)
    except Exception as e:
        rep = f"EXCEPTION {type(e).__name__}: {e}"
    effets = [e for e in EFFETS if not e.startswith("parler")]
    return {"resolveur": tr.dernier_resolveur if rep else None,
            "reponse": (str(rep)[:70] if rep else None), "effets": effets[:4], "gardes": [e for e in effets if e.startswith("GARDE:")],
            "module": ([ANNONCES[-1]["categorie"], ANNONCES[-1]["sous"]] if ANNONCES else None)}


# Toute la parole est captée, quel que soit le module qui l'a importée (« from core.speech import parler » fige la fonction d'origine)
_vraie_parler = _speech_mod.parler
_speech_mod.parler = _parler_banc
_parole.parler = _parler_banc
for _m in list(sys.modules.values()):
    if getattr(_m, "parler", None) is _vraie_parler or getattr(_m, "parler", None) is _parole.parler:
        _m.parler = _parler_banc

PHRASES = [l.strip() for l in open(os.environ.get("BANC_PHRASES") or os.path.join(os.path.dirname(__file__), "phrases_banc.txt"), encoding="utf-8")
           if l.strip() and not l.startswith("#")]

resultats = {}
for p in PHRASES:
    resultats[p] = asyncio.run(passer(p))
json.dump(resultats, open(SORTIE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(resultats), "phrases")
