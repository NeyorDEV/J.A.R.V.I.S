"""Carte domotique 3D : simulation des états, métadonnées HomePod, routage audio."""

import asyncio
from core import annulation
import json

import controller.homepod_controller as homepod_controller
import core.shared as shared
from core.speech import parler
from module import maison, meteo_domotique


async def update_homepods_metadata_loop():
    """Boucle d'arrière-plan pour rafraîchir les métadonnées de musique des HomePods."""
    while True:
        try:
            for enceinte in maison.enceintes():
                if shared.SIMULATED_DOMOTIC_STATES.get(enceinte["id"]) != "paused":
                    morceau = await homepod_controller.get_playing_metadata(enceinte["homepod"])
                    shared.SIMULATED_DOMOTIC_STATES[enceinte["id"]] = morceau or f"Musique en cours ({enceinte['homepod']})"
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("module/domotique_sim.py:26", _exc_silencieuse)
        await asyncio.sleep(8)


async def broadcast_ha_stats():
    """Diffuse périodiquement les états domotiques de simulation."""
    import random
    while True:
        try:
            if shared.CONNECTED_CLIENTS:
                # Simuler de légères variations de température (+- 0.05°C)
                for key in [k for k in shared.SIMULATED_DOMOTIC_STATES if k.startswith("temp.")]:
                    valeur = shared.SIMULATED_DOMOTIC_STATES[key] + random.choice([-0.05, 0.0, 0.05])
                    shared.SIMULATED_DOMOTIC_STATES[key] = round(max(10.0, min(30.0, valeur)), 2)

                msg = json.dumps({
                    "action": "domotic_map_update",
                    "states": {k: {"state": v} for k, v in shared.SIMULATED_DOMOTIC_STATES.items()}
                })
                # Broadcast
                await asyncio.gather(*[ws.send(msg) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)
        except Exception as e:
            print(f"[DOMOTIC SIM] Erreur broadcast: {e}")
        await asyncio.sleep(6)


async def _diffuser_etats():
    msg = json.dumps({"action": "domotic_map_update",
                      "states": {k: {"state": v} for k, v in shared.SIMULATED_DOMOTIC_STATES.items()}})
    await asyncio.gather(*[ws.send(msg) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)


# shortcut: les vrais états ne sont relus qu'à l'ouverture de la carte et au clic ; à suivre en continu si on pilote souvent ailleurs
async def rafraichir_etats_ha():
    """Les lampes et prises du plan qui existent dans Home Assistant montrent leur vrai état."""
    for x in await asyncio.to_thread(meteo_domotique.ha_tous_les_etats):
        if x["entity_id"] in shared.SIMULATED_DOMOTIC_STATES and x["entity_id"].startswith(("light.", "switch.")):
            shared.SIMULATED_DOMOTIC_STATES[x["entity_id"]] = x["state"]
    await _diffuser_etats()


async def handle_domotic_sim_ws(data, websocket):
    """Gère les messages WebSocket spatial_action domotique."""
    action = data.get("action")
    if action == "domotic_list":
        # Le plan d'abord, puis l'état complet actuel
        await websocket.send(maison.message_hud())
        msg = json.dumps({
            "action": "domotic_map_update",
            "states": {k: {"state": v} for k, v in shared.SIMULATED_DOMOTIC_STATES.items()}
        })
        await websocket.send(msg)
        asyncio.create_task(rafraichir_etats_ha())
    elif action == "domotic_toggle":
        await basculer(data.get("entity_id"))


async def basculer(entity_id: str, retenir: bool = True) -> None:
    """Allume ou éteint une lampe / prise du plan (réelle si Home Assistant la connaît) ; « annule » la remet."""
    if entity_id not in shared.SIMULATED_DOMOTIC_STATES:
        return
    domaine = entity_id.split(".")[0]
    reel = await asyncio.to_thread(meteo_domotique.ha_etat_detaille, entity_id) if domaine in ("light", "switch") else None
    curr = reel["state"] if reel else shared.SIMULATED_DOMOTIC_STATES[entity_id]
    new_val = "off" if curr == "on" else "on"
    if reel and not await asyncio.to_thread(meteo_domotique.ha_invoquer_service, domaine, f"turn_{new_val}", entity_id):
        return   # Home Assistant a refusé : l'affichage ne change pas
    shared.SIMULATED_DOMOTIC_STATES[entity_id] = new_val
    print(f"[DOMOTIC] {entity_id} -> {new_val}{'' if reel else ' (simulation)'}")
    if retenir:
        boucle = asyncio.get_running_loop()   # « annule » s'exécute dans un autre fil
        annulation.noter(f"l'état de {entity_id.split('.')[-1].replace('_', ' ')}", lambda: asyncio.run_coroutine_threadsafe(basculer(entity_id, retenir=False), boucle).result(15))
    await _diffuser_etats()


async def domotic_route_audio(source: str, destination: str):
    """
    Déplace la musique d'une pièce à une autre.
    """
    print(f"[DOMOTIC AUDIO] Routage de '{source}' vers '{destination}'")
    
    src, dest = maison.enceinte(source), maison.enceinte(destination)
    if not src or not dest:
        parler("Je ne trouve pas d'enceinte pour ces deux pièces dans votre maison.")
        return
    src_info = {"id": src["id"], "name": src["homepod"]}
    dest_info = {"id": dest["id"], "name": dest["homepod"]}

    async def run_pyatv_actions():
        try:
            await homepod_controller.send_command("pause", identifier=src_info["name"])
            await asyncio.sleep(0.5)
            await homepod_controller.send_command("play", identifier=dest_info["name"])
        except Exception as e:
            print(f"[DOMOTIC AUDIO] Erreur pyatv : {e}")

    asyncio.create_task(run_pyatv_actions())
    
    src_entity = src_info["id"]
    dest_entity = dest_info["id"]
    if src_entity in shared.SIMULATED_DOMOTIC_STATES:
        shared.SIMULATED_DOMOTIC_STATES[src_entity] = "paused"
    if dest_entity in shared.SIMULATED_DOMOTIC_STATES:
        shared.SIMULATED_DOMOTIC_STATES[dest_entity] = "playing"
        
    msg_states = json.dumps({
        "action": "domotic_map_update",
        "states": {k: {"state": v} for k, v in shared.SIMULATED_DOMOTIC_STATES.items()}
    })
    await asyncio.gather(*[ws.send(msg_states) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)
    
    msg_anim = json.dumps({
        "action": "domotic_audio_route_animation",
        "source": source,
        "destination": destination
    })
    await asyncio.gather(*[ws.send(msg_anim) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)
    
    parler(f"C'est fait, je déplace la musique du {source} vers {destination}.")
