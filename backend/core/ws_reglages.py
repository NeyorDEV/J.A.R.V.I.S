"""Messages WebSocket de la page Paramètres (lecture/écriture de la configuration)."""

import json
import os

import core.shared as shared
from core.ai_clients import CLES_ENV_AUTORISEES, cle_utilisable, relire_clients_ia, _ecrire_env


# Sentinelle renvoyée à la place des vraies clés API : l'interface affiche que la
# clé existe sans jamais recevoir sa valeur. Si elle nous la renvoie telle quelle
# lors d'une sauvegarde, cela signifie « inchangée » et on conserve l'existante.
_MASQUE_CLE = "••••••••••••"


def _masquer_cle(valeur: str) -> str:
    if not valeur:
        return ""
    return _MASQUE_CLE + (valeur[-4:] if len(valeur) > 8 else "")


async def ws_traduire(websocket, data):
    """Message WS « traduire » : le HUD (en anglais) demande la traduction de textes dynamiques venus du serveur (cartes, confirmations, écrans de module). Réponse « traduction »."""
    import asyncio
    from core import i18n
    textes = [str(t) for t in (data.get("textes") or [])][:40]
    traduits = await asyncio.gather(*(i18n.traduire(t) for t in textes))
    await websocket.send(json.dumps({"type": "traduction", "id": data.get("id"), "textes": list(traduits)}, ensure_ascii=False))


async def ws_get_settings(websocket, data):
    """Message WS « get_settings » : envoie la config (clés API masquées) et la liste des micros."""
    import json as _j
    try:
        _p = os.path.join(shared.RACINE_PROJET, "jarvis_config.json")
        with open(_p, "r", encoding="utf-8") as _f:
            config_data = _j.load(_f)
    except Exception:
        config_data = {}

    # Clés API : on n'envoie JAMAIS leur valeur réelle sur le
    # WebSocket, seulement un masque indiquant qu'elles existent.
    # (Auparavant un simple message suffisait à toutes les voler.)
    config_data["api_keys"] = {
        nom: _masquer_cle(os.getenv(nom, ""))
        for nom in CLES_ENV_AUTORISEES
    }
    config_data["maj_auto"] = config_data.get("maj_auto", True)  # vérification des mises à jour au lancement
    # Discord : les adresses de webhook sont des secrets, jamais renvoyées en clair
    from module import discord_service
    config_data["discord_salons"] = discord_service.masquer_salons(discord_service.salons())
    config_data["discord_envoi_ui"] = discord_service.envoi_fenetre_autorise()
    # État d'activation des API
    config_data["api_gemini_enabled"] = config_data.get("api_gemini_enabled", cle_utilisable(os.getenv("GEMINI_API_KEY")))
    config_data["api_groq_enabled"] = config_data.get("api_groq_enabled", cle_utilisable(os.getenv("GROQ_API_KEY")))
    config_data["api_youtube_enabled"] = config_data.get("api_youtube_enabled", cle_utilisable(os.getenv("YOUTUBE_API_KEY")))
    config_data["api_grok_enabled"] = config_data.get("api_grok_enabled", cle_utilisable(os.getenv("XAI_API_KEY")))
    config_data["api_serpapi_enabled"] = config_data.get("api_serpapi_enabled", cle_utilisable(os.getenv("SERPAPI_API_KEY")))
    config_data["api_anthropic_enabled"] = config_data.get("api_anthropic_enabled", cle_utilisable(os.getenv("ANTHROPIC_API_KEY")))
    config_data["api_mistral_enabled"] = config_data.get("api_mistral_enabled", cle_utilisable(os.getenv("MISTRAL_API_KEY")))

    # Charger la liste des micros réels via pyaudio — même logique que choisir_microphone()
    mic_list = []
    try:
        import pyaudio as _py, re as _re
        _pya = _py.PyAudio()
        _raw = []
        for _i in range(_pya.get_device_count()):
            try:
                _info = _pya.get_device_info_by_index(_i)
                if _info.get("maxInputChannels", 0) > 0:
                    _nom = _info.get("name", f"Micro {_i}")
                    _nom_low = _nom.lower().strip()
                    _exclus = ["mappeur de sons", "capture audio principal", "mixage", "stereo mix", "ivcam", "entrée ligne", "line input", "realtek hd audio mic input"]
                    if any(x in _nom_low for x in _exclus):
                        continue
                    _propre = _re.sub(r'\d+-\s*', '', _nom)
                    _propre = _re.sub(r'sur casque', '', _propre, flags=_re.IGNORECASE)
                    _propre = _propre.replace("Headset Microphone", "Microphone")
                    _propre = _re.sub(r'\(\s*\)', '', _propre)
                    _propre = _re.sub(r'\s+', ' ', _propre).strip()
                    if _propre.lower() in ["microphone", ""]:
                        continue
                    _raw.append({"index": _i, "clean_name": _propre})
            except BaseException as _exc_silencieuse:
                from core.trace_erreurs import noter
                noter("core/ws_reglages.py:85", _exc_silencieuse)
        _pya.terminate()
        # Déduplication par longueur décroissante
        _raw.sort(key=lambda d: len(d["clean_name"]), reverse=True)
        _seen = set()
        _filtered = []
        for _dev in _raw:
            _nl = _dev["clean_name"].lower()
            if not any(_nl in _s or _s.startswith(_nl) for _s in _seen):
                _seen.add(_nl)
                _filtered.append(_dev)
        _filtered.sort(key=lambda d: d["index"])
        mic_list = [{"index": d["index"], "name": d["clean_name"]} for d in _filtered]
    except BaseException as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/ws_reglages.py:98", _exc_silencieuse)
    config_data["mic_list"] = mic_list

    # Infos en lecture seule pour les pièces éclatées des réglages (voix, mot d'éveil, profils vocaux)
    try:
        import core.config as _cfg
        config_data["voix_actuelle"] = getattr(_cfg, "VOIX_ACTUELLE", "")
    except Exception:
        config_data["voix_actuelle"] = ""
    config_data["mot_eveil"] = getattr(shared, "WAKE_WORD", "jarvis")
    profils = []
    try:
        _rep = os.path.join(shared.RACINE_PROJET, "backend", "core", "voiceprints")
        for _nom in sorted(os.listdir(_rep)):
            _dossier = os.path.join(_rep, _nom)
            if os.path.isdir(_dossier):
                profils.append({"nom": _nom, "echantillons": len([f for f in os.listdir(_dossier) if f.startswith("sample_") and f.endswith(".npy") and ".court_" not in f])})
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/ws_reglages.py:115", _exc_silencieuse)
    config_data["profils_vocaux"] = profils

    await websocket.send(json.dumps({"type": "settings_data", "data": config_data}))


async def ws_update_settings(websocket, data):
    """Message WS « update_settings » : sauvegarde les réglages et recharge ce qui en dépend."""
    settings = data.get("settings", {})
    import json as _j
    _p = os.path.join(shared.RACINE_PROJET, "jarvis_config.json")
    try:
        with open(_p, "r", encoding="utf-8") as _f:
            config_data = _j.load(_f)
    except Exception:
        config_data = {}
    old_mic_index = config_data.get("mic_device_index")

    # Séparer les clés d'API pour les enregistrer dans le fichier .env
    if "api_keys" in settings:
        api_keys = settings.pop("api_keys")
        # On ignore les clés renvoyées masquées : elles signifient
        # « inchangée ». Sans ce filtre, ouvrir puis sauvegarder les
        # réglages écrasait les vraies clés par la chaîne de masque.
        api_keys = {
            k: v for k, v in (api_keys or {}).items()
            if isinstance(v, str) and _MASQUE_CLE not in v
        }
        if api_keys:
            # Mettre à jour le fichier .env
            _ecrire_env(api_keys)
            # Recharger les variables et réinitialiser les clients d'IA à chaud
            relire_clients_ia()

    if "discord_salons" in settings:  # valeur masquée = adresse inchangée
        from module import discord_service
        settings["discord_salons"] = discord_service.fusionner_salons(
            discord_service.salons(), settings["discord_salons"] if isinstance(settings["discord_salons"], dict) else {})

    interrupteurs_changes = any(
        k.startswith("api_") and k.endswith("_enabled") and config_data.get(k, True) != v
        for k, v in settings.items()
    )
    config_data.update(settings)
    with open(_p, "w", encoding="utf-8") as _f:
        _j.dump(config_data, _f, ensure_ascii=False, indent=4)
    if interrupteurs_changes:
        relire_clients_ia()   # appliquer l'activation / la désactivation des API
    if "mic_device_index" in settings and settings["mic_device_index"] != old_mic_index:
        shared.MIC_NEED_RELOAD = True
    if settings.get("voix_jarvis") in ("homme", "femme"):
        from core import config as _config
        _config.VOIX_ACTUELLE = shared.VOIX_ACTUELLE = settings["voix_jarvis"]
    if settings.get("langue") in ("fr", "en"):
        from core import i18n
        if settings["langue"] != i18n.langue():
            i18n.definir(settings["langue"])   # reconnaissance, voix, prompt et traduction suivent sans redémarrage
            titre, avis = i18n.avis_redemarrage()   # la console et le reste ne suivent qu'au redémarrage : on le dit
            from core.web_bridge import envoyer_carte_contextuelle
            await envoyer_carte_contextuelle(titre, avis, "info", "◈", 30000, {"libelle": i18n.libelle_redemarrer(), "type": "restart"})
    if "av_live_protection" in settings:
        shared.AV_LIVE_PROTECTION_ENABLED = settings["av_live_protection"]
    # Recharger l'identité globalement
    import builtins
    builtins.USER_NAME = config_data.get("user_name", "neyor")
    builtins.USER_AGE = config_data.get("user_age", "37")

    # Recharger les apps personnalisées
    try:
        from controller.app_launcher import _charger_custom_apps
        _charger_custom_apps()
    except BaseException as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/ws_reglages.py:187", _exc_silencieuse)
    print("[WEB] Paramètres enregistrés.")
