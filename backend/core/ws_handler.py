"""Serveur WebSocket : contrôle d'origine et aiguillage des messages du frontend."""

import asyncio
import json
import re
import unicodedata

import chess

import core.shared as shared
import core.speech as speech
from core import appareils
from controller.actions_pc import recenser_applications
from core.confirmation import resoudre_confirmation
from core.etat_parole import get_is_speaking, set_stop_parler
from core.speech import parler
from core.traitement import gerer_reponse_ia
from core.web_bridge import diffuser_echecs, demarrer_tache_fond, envoyer_etat_hud
from core.extension_bridge import deconnecter as ext_deconnecter, jeton as ext_jeton, traiter_message_extension
from core.mises_a_jour import ws_check_update, ws_open_release
from core.mise_a_jour_auto import ws_install_update
from core.ws_assistant import ws_get_setup_state, ws_setup_check_local, ws_setup_test_key
from core.ws_etat_systeme import ws_get_system_status, ws_system_test
from core.ws_reglages import ws_get_settings, ws_traduire, ws_update_settings
from core.ws_securite import (
    ws_av_threat_action, ws_block_ip, ws_clear_cache, ws_get_blocked_ips, ws_unblock_ip,
)
from core.ws_systeme import (
    ws_clean_leftovers, ws_fichier, ws_get_winget_upgrades, ws_run_winget_upgrade,
    ws_select_folder, ws_set_location, ws_uninstall_program, ws_update_shopping_list, ws_vault,
)
from module.chess_manager import ChessGame
from module.cortex_service import handle_cortex_ws
from module.domotique_sim import handle_domotic_sim_ws
from module.meteo_domotique import traiter_message_ws_ha
from module.weather_music_service import broadcast_weather_stats_once
from plugins.list_manager import _relire_listes


# ── SÉCURITÉ WEBSOCKET ────────────────────────────────────────────────────────
# Les WebSockets ne sont PAS soumis à la politique CORS : n'importe quel site web
# visité dans un navigateur peut ouvrir ws://localhost:8765 et piloter JARVIS.
# On filtre donc l'en-tête Origin : les clients légitimes sont soit natifs
# (pywebview : pas d'Origin), soit servis en local (Vite).
# Tout le reste — c'est-à-dire un vrai site distant — est refusé.
def _classer(websocket) -> str:
    """« local » (HUD du PC), « distant » (appareil appairé : jeton exigé) ou « refuse » : voir core/appareils.classer_connexion."""
    if getattr(websocket, "canal", "") == "relais":   # navigateur du Remote Control (core/remote_control.py) : déjà chiffré de bout en bout, mais jeton exigé comme pour le wifi
        return "distant"
    try:
        # websockets >= 12 expose request.headers ; les versions antérieures request_headers
        entetes = getattr(getattr(websocket, "request", None), "headers", None)
        if entetes is None:
            entetes = getattr(websocket, "request_headers", None)
        origine = entetes.get("Origin") if entetes else None
        ip = (getattr(websocket, "remote_address", None) or ("",))[0]
        return appareils.classer_connexion(origine, ip, entetes)
    except Exception:
        return "refuse"


async def _authentifier_distant(websocket):
    """Premier message d'un appareil distant : {"type": "auth", "jeton"} ou {"type": "appairer", "code", "nom"}. Renvoie l'appareil, ou None (connexion fermée)."""
    from core.audit_log import consigner
    appareil = None
    try:
        brut = await asyncio.wait_for(websocket.recv(), 10)
        d = json.loads(brut)
        if d.get("type") == "auth":
            appareil = appareils.verifier_jeton(d.get("jeton"))
        elif d.get("type") == "appairer":
            res = appareils.echanger_code(str(d.get("code", "")), str(d.get("nom", "")))
            if res:
                appareil, jeton = res
                await websocket.send(json.dumps({"action": "appairage_ok", "jeton": jeton, "nom": appareil["nom"]}))
                consigner("appareil_appaire", nom=appareil["nom"])
    except Exception:
        appareil = None
    if appareil is None:
        consigner("appareil_refuse")
        print("[WEB] ⛔ Appareil distant refusé (jeton ou code invalide).")
        try:
            await websocket.send(json.dumps({"action": "auth_refuse"}))
            await websocket.close(code=1008, reason="Authentification refusee")
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("core/ws_handler.py:85", _exc_silencieuse)
        return None
    await websocket.send(json.dumps({"action": "auth_ok", "nom": appareil["nom"], "complet": bool(appareil.get("complet"))}))
    return appareil


def _origine_extension(websocket) -> bool:
    try:
        entetes = getattr(getattr(websocket, "request", None), "headers", None) or getattr(websocket, "request_headers", None)
        return bool(entetes) and (entetes.get("Origin") or "").lower().startswith("chrome-extension://")
    except Exception:
        return False


async def ws_music_control(act, valeur=None):
    """Boutons du widget musique : ils pilotent Deezer (page pilotée, sans focus), pas les touches médias du système.
    Deezer est lancé discrètement s'il est fermé."""
    import controller.deezer_cdp as cdp
    import controller.deezer_controller as dz
    try:
        if act == "toggle":
            await dz.deezer_basculer_lecture()
        elif act == "next":
            await dz.deezer_piste_suivante()
        elif act == "prev":
            await dz.deezer_piste_precedente()
        elif act == "volume" and valeur is not None:
            if await cdp.pret(1):
                await cdp.regler_volume(float(valeur) / 100)
        elif act == "seek" and valeur is not None:
            if await cdp.pret(1):
                await cdp.chercher_dans_le_morceau(float(valeur))
    except Exception as e:
        print(f"[MUSIC] Commande « {act} » en échec : {e}")


def _en_tache_de_fond(coro):
    """Lance un handler sans bloquer la lecture des messages suivants de la connexion.

    Indispensable pour les actions qui attendent une confirmation (core/confirmation.py) :
    attendues en ligne, elles bloquaient la boucle `async for` — le message
    « confirm_response » envoyé par le clic HUD sur cette même connexion n'était lu
    qu'après le délai d'expiration, et l'action était donc toujours annulée.
    """
    async def _executer():
        try:
            await coro
        except Exception as e:
            print(f"[WEB] Message mal traité : {e}")
    return demarrer_tache_fond(_executer())


async def gerer_connexion_ws(websocket):
    mode = _classer(websocket)
    if mode == "refuse":
        print("[WEB] ⛔ Connexion refusée : origine ou adresse non autorisée (site web distant ?).")
        try:
            await websocket.close(code=1008, reason="Origine non autorisee")
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("core/ws_handler.py:144", _exc_silencieuse)
        return
    appareil = None
    if mode == "distant":
        appareil = await _authentifier_distant(websocket)
        if appareil is None:
            return
        shared.APPAREILS_WS[websocket] = appareil

    est_extension = _origine_extension(websocket)
    if est_extension:
        # L'extension n'est pas un HUD : elle ne reçoit pas les diffusions des HUD et ne doit pas
        # empêcher l'arrêt automatique quand l'interface est fermée (core/lancement._attendre_hud).
        # Elle doit s'authentifier par jeton (core/extension_bridge.py) avant toute chose.
        shared.CLIENTS_EXTENSION.add(websocket)
        print("[WEB] Extension navigateur connectée (authentification en attente).")
    else:
        shared.CONNECTED_CLIENTS.add(websocket)
        shared.interface_deja_connectee = True
        print(f"[WEB] {'Appareil « ' + appareil['nom'] + ' »' if appareil else 'HUD'} connecté (clients : {len(shared.CONNECTED_CLIENTS)})")

    if not est_extension:
        # Force le broadcast immédiat de tous les widgets
        asyncio.create_task(broadcast_weather_stats_once())

        from core import i18n   # langue du backend : le HUD s'y aligne dès la connexion (sinon il garde celle de son navigateur)
        asyncio.create_task(websocket.send(json.dumps({"action": "langue", "langue": i18n.langue()})))

        # Envoi d'un état initial pour la musique
        asyncio.create_task(websocket.send(json.dumps({
            "action": "music_update",
            "data": {"status": "Stopped", "title": "DEEZER_SYNC...", "artist": "INITIALISATION"}
        })))
    
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                if appareil is not None and data.get("type") not in appareils.TYPES_DISTANTS:
                    print(f"[WEB] Message « {data.get('type')} » refusé pour l'appareil « {appareil['nom']} ».")
                    continue
                if est_extension:
                    # Une extension n'a accès qu'à ses propres messages (authentification, réponses)
                    await traiter_message_extension(websocket, data)
                    continue
                if data.get("type") == "stop_audio":
                    shared.STOP_PARLER = True
                    set_stop_parler(True)
                    speech.vider_files()
                    try:
                        from module import agent_web
                        agent_web.arreter()   # le bouton Stop arrête aussi l'agent web en cours
                        from module import agent_pc
                        agent_pc.arreter()   # et l'agent PC
                        from module import studio
                        studio.arreter()   # et le studio de création
                        from module import atelier
                        atelier.arreter()   # et l'atelier 3D
                    except Exception as _exc_silencieuse:
                        from core.trace_erreurs import noter
                        noter("core/ws_handler.py:201", _exc_silencieuse)
                    print("[WEB] Signal STOP audio recu")
                elif data.get("type") == "agent_pc_stop":   # bouton ARRÊTER du panneau de l'agent PC
                    from module import agent_pc
                    agent_pc.arreter()
                elif data.get("type") == "studio_stop":   # bouton ARRÊTER du panneau du studio de création
                    from module import studio
                    studio.arreter()
                elif str(data.get("type", "")).startswith("atelier_"):   # panneau de l'atelier 3D : régler, version, export, arrêt
                    from module import atelier_ws
                    _en_tache_de_fond(atelier_ws.gerer(data))
                elif data.get("type") == "toggle_mic":
                    shared.MIC_MUTED = not shared.MIC_MUTED
                    await websocket.send(json.dumps({"type": "mic_state", "muted": shared.MIC_MUTED}))
                    if shared.MIC_MUTED:
                        await envoyer_etat_hud("idle")
                    print(f"[WEB] Micro {'COUPE' if shared.MIC_MUTED else 'REACTIF'}")
                elif data.get("type") == "globe_state":
                    shared.GLOBE_VISIBLE = bool(data.get("visible"))
                elif data.get("type") == "vue_de_dieu_state":
                    # La vue de Dieu (God's Eye View) est affichée ou fermée dans le HUD ; fermée, son serveur local s'arrête
                    from module import vue_de_dieu
                    await asyncio.to_thread(vue_de_dieu.signaler_hud, bool(data.get("ouverte")))
                elif data.get("type") == "vue_de_dieu_retour":
                    # Réponse de God's Eye View à un ordre vocal (couche, option, bouton)
                    from module import vue_de_dieu
                    f = vue_de_dieu.retours.pop(str(data.get("id", "")), None)
                    if f and not f.done():
                        f.set_result((bool(data.get("ok")), str(data.get("texte", ""))[:300]))
                elif data.get("type") == "vue_de_dieu_partager_cle":
                    # Bouton « utiliser la clé de JARVIS » dans les Paramètres de God's Eye View : copie la clé dans le .env de l'appli
                    from module import vue_de_dieu
                    fournisseur = str(data.get("fournisseur", ""))
                    ok, texte = await asyncio.to_thread(vue_de_dieu.partager_cle, fournisseur)
                    from core.audit_log import consigner
                    consigner("partage_cle_gev", fournisseur=fournisseur, ok=ok)   # jamais la clé elle-même
                    await websocket.send(json.dumps({"action": "vue_de_dieu_partage", "fournisseur": fournisseur, "ok": ok, "texte": texte}))
                elif data.get("type") == "open_url":   # lien du panneau de résultats de l'agent web (seules les adresses affichées sont ouvrables)
                    from module import agent_web
                    print(f"[WEB] open_url reçu : {str(data.get('url', ''))[:90]}")
                    await agent_web.ouvrir_lien(str(data.get("url", "")))
                elif data.get("type") == "toggle_fullscreen":
                    if hasattr(shared, "_WEBVIEW_WINDOW") and shared._WEBVIEW_WINDOW:
                        shared._WEBVIEW_WINDOW.toggle_fullscreen()
                        print("[WEB] Plein écran pywebview basculé")
                elif data.get("type") == "check_update":
                    _en_tache_de_fond(ws_check_update(websocket, data))  # requête réseau : sans bloquer la lecture
                elif data.get("type") == "open_release":
                    await ws_open_release(websocket, data)
                elif data.get("type") == "install_update":
                    _en_tache_de_fond(ws_install_update(websocket, data))  # téléchargement : sans bloquer la lecture
                elif data.get("type") == "get_extension_token":
                    await websocket.send(json.dumps({"type": "extension_token", "token": ext_jeton()}))
                elif data.get("type") == "get_setup_state":
                    await ws_get_setup_state(websocket, data)
                elif data.get("type") == "setup_check_local":
                    _en_tache_de_fond(ws_setup_check_local(websocket, data))  # nvidia-smi / Ollama : sans bloquer la lecture
                elif data.get("type") == "setup_test_key":
                    _en_tache_de_fond(ws_setup_test_key(websocket, data))  # requête réseau : sans bloquer la lecture
                elif data.get("type") == "get_system_status":
                    await ws_get_system_status(websocket, data)
                elif data.get("type") == "system_test":
                    _en_tache_de_fond(ws_system_test(websocket, data))  # requêtes réseau : sans bloquer la lecture
                elif data.get("type") == "get_alarmes":
                    from module.alarm_manager import alarmes_pour_hud
                    await websocket.send(json.dumps({"action": "alarmes_liste", "alarmes": alarmes_pour_hud()}))
                elif data.get("type") == "restart":   # bouton « redémarrer » de l'avis de changement de langue
                    from core import audit_log, lancement
                    audit_log.consigner("redemarrage", source="HUD")
                    await websocket.send(json.dumps({"action": "ctx_card", "title": "JARVIS", "text": "Redémarrage de JARVIS…", "type": "info", "icon": "◈", "duration": 8000}))
                    lancement.redemarrer()
                elif data.get("type") == "traduire":
                    await ws_traduire(websocket, data)
                elif data.get("type") == "get_settings":
                    await ws_get_settings(websocket, data)
                elif data.get("type") == "update_settings":
                    await ws_update_settings(websocket, data)
                # ── Voice Vault (coffre-fort chiffré) ────────────────────────
                # Le module backend/module/voice_vault.py existe déjà et gère le
                # chiffrement AES (Fernet + PBKDF2). Seule la commande vocale
                # ("coffre fort") était câblée ; les boutons du panneau HUD
                # (#vault-unlock-btn, #vault-lock-btn, #vault-add-btn, export,
                # suppression) envoyaient ces types de message sans qu'aucun
                elif data.get("type") == "confirm_response":
                    resoudre_confirmation(data.get("id", ""), bool(data.get("confirmed")))

                # handler n'existe ici : ils ne faisaient donc rien.
                elif data.get("type") == "vault_delete_file":
                    _en_tache_de_fond(ws_vault(websocket, data))  # attend une confirmation
                elif data.get("type") == "vault_add_file":
                    _en_tache_de_fond(ws_vault(websocket, data))  # propose ensuite de jeter l'original
                elif data.get("type") in ("vault_unlock", "vault_lock", "vault_export_file"):
                    await ws_vault(websocket, data)

                # ── Shopping List ──────────────────────────────────────────
                elif data.get("type") == "get_shopping_list":
                    listes = _relire_listes()
                    await websocket.send(json.dumps({"type": "shopping_list", "items": listes.get("courses", [])}))
                elif data.get("type") == "update_shopping_list":
                    await ws_update_shopping_list(websocket, data)
                elif data.get("type") == "get_installed_programs":
                    from module.uninstaller_helper import inventaire_logiciels
                    programs = inventaire_logiciels()
                    await websocket.send(json.dumps({"type": "installed_programs", "programs": programs}))
                elif data.get("type") == "uninstall_program":
                    _en_tache_de_fond(ws_uninstall_program(websocket, data))  # attend une confirmation
                elif data.get("type") == "clean_leftovers":
                    _en_tache_de_fond(ws_clean_leftovers(websocket, data))  # attend une confirmation
                elif data.get("type") in ["read_file", "write_file"] or data.get("action") in ["read_file", "write_file"]:
                    await ws_fichier(websocket, data)
                elif data.get("type") == "get_winget_upgrades":
                    await ws_get_winget_upgrades(websocket, data)
                elif data.get("type") == "run_winget_upgrade":
                    await ws_run_winget_upgrade(websocket, data)
                elif data.get("type") in ("ha_get_states", "ha_call_service"):
                    # ── Home Assistant Dashboard ──────────────────────────────
                    await traiter_message_ws_ha(data, websocket, shared.CONNECTED_CLIENTS)
                elif data.get("type") == "block_ip":
                    await ws_block_ip(websocket, data)
                elif data.get("type") == "get_blocked_ips":
                    await ws_get_blocked_ips(websocket, data)
                elif data.get("type") == "unblock_ip":
                    await ws_unblock_ip(websocket, data)
                elif data.get("type") == "user_input":
                    texte = data.get("text", "").strip()
                    if texte:
                        print(f"[HUD] Commande clavier : {texte}")
                        # (shared.is_speaking n'était jamais mis à jour : l'état réel est dans speech)
                        # Ordre d'arrêt court seulement : « arrête le minuteur » est une commande
                        if get_is_speaking() and len(texte.split()) <= 3 and any(word in texte.lower() for word in ["arrete", "arrête", "stop", "tais", "chut", "silence"]):
                            shared.STOP_PARLER = True
                            set_stop_parler(True)
                            speech.vider_files()
                        elif appareil is None and re.search(r"\b(re-?enregistre|enregistre|mets? a jour)\s+ma voix\b",
                                       unicodedata.normalize("NFD", texte.lower()).encode("ascii", "ignore").decode()):
                            # Enrôlement vocal du créateur lancé par la boucle d'écoute (core/ecoute.py)
                            shared.ENROLEMENT_CLAVIER = True
                        else:
                            if appareil is None:
                                # Clavier du HUD local (utilisateur physiquement présent) → de confiance
                                asyncio.ensure_future(gerer_reponse_ia(texte, de_confiance=True))
                            else:
                                # Téléphone : les droits du clavier du PC seulement si le créateur les a accordés (« donne l'accès complet au téléphone »), sinon régime invité
                                complet = bool(appareil.get("complet"))
                                asyncio.ensure_future(gerer_reponse_ia(texte, de_confiance=complet, profil=None if complet else "guest"))
                elif data.get("type") == "screen_frame":
                    req_id = data.get("id")
                    if req_id in shared.PENDING_SCREEN_CAPTURES:
                        fut = shared.PENDING_SCREEN_CAPTURES.pop(req_id)
                        if "error" in data:
                            fut.set_exception(Exception(data["error"]))
                        else:
                            fut.set_result(data["data"])
                    print(f"[VISION] Frame recue pour ID: {req_id}")
                elif data.get("type") == "select_folder":
                    _en_tache_de_fond(ws_select_folder(websocket, data))  # boîte de dialogue : ne bloque pas
                elif data.get("type") == "set_location":
                    _en_tache_de_fond(ws_set_location(websocket, data))  # localisation Windows : quelques secondes
                elif data.get("type") == "spatial_action":
                    action = data.get("action", "")
                    if action.startswith("domotic_"):
                        await handle_domotic_sim_ws(data, websocket)
                    elif action.startswith("cortex_"):
                        await handle_cortex_ws(data, websocket)
                    else:
                        from plugins.spatial_explorer import handle_spatial_ws
                        if action == "delete":
                            _en_tache_de_fond(handle_spatial_ws(data, websocket))  # attend une confirmation
                        else:
                            await handle_spatial_ws(data, websocket)
                elif data.get("type") == "chess_action":
                    action = data.get("action", "")
                    if action == "start":
                        difficulty = data.get("difficulty", "1000")
                        player_color_str = data.get("player_color", "white")
                        use_timer = data.get("use_timer", "no")
                        shared.CHESS_GAME = ChessGame()
                        shared.CHESS_GAME.difficulty = difficulty
                        shared.CHESS_GAME.player_color = chess.WHITE if player_color_str == "white" else chess.BLACK
                        shared.CHESS_GAME_ACTIVE = True
                        state = shared.CHESS_GAME.get_state()
                        await websocket.send(json.dumps({
                            "action": "chess_start",
                            "state": state,
                            "difficulty": difficulty,
                            "player_color": player_color_str,
                            "use_timer": use_timer
                        }))

                        # Si le joueur est Noir, JARVIS est Blanc et doit jouer le premier coup !
                        if shared.CHESS_GAME.player_color == chess.BLACK:
                            async def play_first_move_delayed():
                                await asyncio.sleep(1.2) # Laisser le temps au plateau de pivoter
                                if not shared.CHESS_GAME or not shared.CHESS_GAME_ACTIVE:
                                    return
                                await diffuser_echecs({
                                    "action": "chess_thinking",
                                    "thinking": True
                                })
                                thinking_time = shared.CHESS_GAME.calculate_thinking_time()
                                await asyncio.sleep(thinking_time)
                                if not shared.CHESS_GAME or not shared.CHESS_GAME_ACTIVE:
                                    return
                                j_move, remark, j_state = shared.CHESS_GAME.play_jarvis_move()
                                await diffuser_echecs({
                                    "action": "chess_game_state",
                                    "state": j_state,
                                    "last_move": {
                                        "from": chess.square_name(j_move.from_square),
                                        "to": chess.square_name(j_move.to_square),
                                        "color": "white"
                                    }
                                })
                                parler(remark)
                            demarrer_tache_fond(play_first_move_delayed())   # référence gardée : une tâche sans référence peut être supprimée avant la fin (JARVIS ne jouait jamais le premier coup)
                    elif action == "stop":
                        shared.CHESS_GAME = None
                        shared.CHESS_GAME_ACTIVE = False
                        await websocket.send(json.dumps({
                            "action": "chess_stop"
                        }))
                    elif action == "reset":
                        shared.CHESS_GAME = None
                        shared.CHESS_GAME_ACTIVE = False
                        # Le frontend a déjà réinitialisé son UI — ne pas renvoyer chess_reset (évite la boucle infinie)
                    elif action == "get_state":
                        if not shared.CHESS_GAME:
                            shared.CHESS_GAME = ChessGame()
                        state = shared.CHESS_GAME.get_state()
                        await websocket.send(json.dumps({
                            "action": "chess_game_state",
                            "state": state
                        }))
                elif data.get("type") == "music_control":

                    act = data.get("action")
                    print(f"[MUSIC] Commande recue : {act}")
                    _en_tache_de_fond(ws_music_control(act, data.get("value")))
                elif data.get("type") == "detect_apps":
                    apps = await asyncio.to_thread(recenser_applications)
                    await websocket.send(json.dumps({"type": "detected_apps", "apps": apps}))
                elif data.get("type") == "av_scan_start":
                    import antivirus_scanner
                    if antivirus_scanner.ACTIVE_SCAN_TASK is None or antivirus_scanner.ACTIVE_SCAN_TASK.done():
                        async def ws_diffuser(m):
                            if shared.CONNECTED_CLIENTS:
                                try:
                                    await asyncio.gather(*[ws.send(json.dumps(m)) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)
                                except Exception as _exc_silencieuse:
                                    from core.trace_erreurs import noter
                                    noter("core/ws_handler.py:447", _exc_silencieuse)
                        antivirus_scanner.ACTIVE_SCAN_TASK = asyncio.create_task(
                            antivirus_scanner.executer_scan_antivirus(ws_diffuser, parler)
                        )
                        print("[AV] Démarrage de l'analyse antivirus...")
                elif data.get("type") == "av_scan_cancel":
                    import antivirus_scanner
                    if antivirus_scanner.ACTIVE_SCAN_TASK and not antivirus_scanner.ACTIVE_SCAN_TASK.done():
                        antivirus_scanner.ACTIVE_SCAN_TASK.cancel()
                        print("[AV] Analyse antivirus annulée depuis le HUD.")
                elif data.get("type") == "clear_cache":
                    await ws_clear_cache(websocket, data)
                elif data.get("type") == "av_threat_action":
                    _en_tache_de_fond(ws_av_threat_action(websocket, data))  # attend une confirmation
                elif data.get("type") == "av_speak":
                    text = data.get("text")
                    if text:
                        parler(text)   # synchrone (create_task(None) levait une erreur)
            except Exception as e:
                print(f"[WEB] Message mal traité : {e}")
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/ws_handler.py:468", _exc_silencieuse)
    finally:
        shared.CONNECTED_CLIENTS.discard(websocket)
        shared.CLIENTS_EXTENSION.discard(websocket)
        shared.APPAREILS_WS.pop(websocket, None)
        ext_deconnecter(websocket)
        print(f"[WEB] {'Extension déconnectée' if est_extension else 'HUD déconnecté'} (clients : {len(shared.CONNECTED_CLIENTS)})")
