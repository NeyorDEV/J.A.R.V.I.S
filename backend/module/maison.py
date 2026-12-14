"""Maison 3D de l'utilisateur : data/maison.json (local, jamais versionné), créée et corrigée en la décrivant (Gemini).

Sans fichier il n'y a aucune maison : rien n'est fourni d'avance. Le HUD reçoit le plan par le message « maison_plan ».
"""

import asyncio
import json
import os
import re
import shutil
import unicodedata

import core.shared as shared
from module import meteo_domotique

FICHIER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "maison.json")
TYPES = ("light", "plug", "sensor", "speaker")

CONSIGNE = """Tu dessines le plan d'une maison vue de dessus, à partir de ce qu'en dit la personne.
Réponds uniquement en JSON : {"pieces": [{"nom": "Salon", "niveau": 0, "x": 0, "z": 0, "largeur": 4, "profondeur": 3}],
"appareils": [{"nom": "Lampe du salon", "type": "light", "piece": "Salon"}]}
niveau : 0 = rez-de-chaussée, 1 = premier étage, -1 = sous-sol. x (vers la droite) et z (vers l'avant) : centre de la pièce,
largeur et profondeur entre 1 et 8. La maison est centrée sur 0, 0. Au même niveau, les pièces se touchent sans se chevaucher.
type : light, plug, sensor ou speaker. N'ajoute que les pièces et les appareils dits ; une lumière par pièce si rien n'est précisé.
S'il y a une liste « Lampes et prises Home Assistant », donne à chaque appareil qui y correspond (nom et pièce) le champ "ha" avec son
identifiant exact, et ajoute les lampes de la liste dont le nom désigne clairement une pièce du plan. Sans correspondance sûre, pas de "ha".
S'il y a un plan actuel, applique seulement la correction demandée et recopie tout le reste sans le changer."""


def _slug(texte: str) -> str:
    brut = "".join(c for c in unicodedata.normalize("NFD", str(texte).lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", brut).strip("_")


def charger() -> dict:
    try:
        with open(FICHIER, encoding="utf-8") as f:
            plan = json.load(f)
        if plan.get("pieces"):
            return plan
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError) as e:
        print(f"[MAISON] data/maison.json illisible : {e}")
    return {"pieces": [], "appareils": []}


def enregistrer(plan: dict) -> None:
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    if os.path.exists(FICHIER):
        shutil.copyfile(FICHIER, FICHIER + ".bak")   # une correction ratée ne doit pas perdre la maison
    with open(FICHIER + ".tmp", "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    os.replace(FICHIER + ".tmp", FICHIER)


def _nombre(v, bas: float, haut: float, defaut: float) -> float:
    try:
        return round(max(bas, min(haut, float(v))), 2)
    except (TypeError, ValueError):
        return defaut


def valider(brut, ancien: dict | None = None, connues: dict | None = None) -> dict:
    """Plan propre à partir de la réponse du modèle. ValueError s'il n'y a aucune pièce exploitable.

    `connues` : lampes et prises Home Assistant ; un appareil relié à l'une d'elles prend son identifiant.

    Ce que le modèle ne connaît pas (identifiant, mots clés, HomePod, position d'un appareil) est repris de l'ancien plan.
    """
    ancien = ancien or {"pieces": [], "appareils": []}
    vieilles = {_slug(p["nom"]): p for p in ancien["pieces"]}
    vieux = {(a["piece"], _slug(a["nom"])): a for a in ancien["appareils"]}
    pieces, ids = [], {}
    for p in (brut.get("pieces") or [])[:40] if isinstance(brut, dict) else []:
        nom = str(p.get("nom") or "").strip()[:30] if isinstance(p, dict) else ""
        cle = _slug(nom)
        if not cle or cle in ids:
            continue
        v = vieilles.get(cle, {})
        ids[cle] = v.get("id") or cle
        pieces.append({**{k: v[k] for k in ("mots", "sans_sol") if k in v}, "id": ids[cle], "nom": nom.upper(),
                       "niveau": int(_nombre(p.get("niveau"), -2, 4, 0)),
                       "x": _nombre(p.get("x"), -20, 20, 0.0), "z": _nombre(p.get("z"), -20, 20, 0.0),
                       "largeur": _nombre(p.get("largeur"), 1, 8, 3.0), "profondeur": _nombre(p.get("profondeur"), 1, 8, 3.0)})
    if not pieces:
        raise ValueError("aucune pièce comprise")
    appareils, pris = [], set()
    for a in (brut.get("appareils") or [])[:200]:
        if not isinstance(a, dict):
            continue
        nom, piece = str(a.get("nom") or "").strip()[:40], ids.get(_slug(a.get("piece") or ""))
        if not nom or not piece:
            continue
        type_ = a.get("type") if a.get("type") in TYPES else "light"
        v = vieux.get((piece, _slug(nom)), {})
        ha = a.get("ha") if a.get("ha") in (connues or {}) and a.get("ha") not in pris else None
        if ha:
            type_ = "plug" if ha.startswith("switch.") else "light"
        prefixe = {"light": "light", "plug": "switch", "sensor": "temp", "speaker": "media_player"}[type_]
        ident = ha or v.get("id") or f"{prefixe}.{piece if type_ == 'sensor' else _slug(nom)}"
        if ident in pris:
            continue
        pris.add(ident)
        appareils.append({**{k: v[k] for k in ("rel", "homepod") if k in v}, "id": ident, "nom": nom, "type": type_, "piece": piece})
    for p in pieces:   # capteur de température par pièce : c'est lui qui colore le sol
        if f"temp.{p['id']}" not in pris:
            appareils.append({"id": f"temp.{p['id']}", "nom": f"Temp {p['nom'].title()}", "type": "sensor", "piece": p["id"]})
    plan = {"pieces": pieces, "appareils": appareils}
    niveaux = {p["niveau"] for p in pieces}
    if ancien.get("niveaux"):
        plan["niveaux"] = ancien["niveaux"]
    if ancien.get("escaliers") and niveaux == {p["niveau"] for p in ancien["pieces"]}:
        plan["escaliers"] = ancien["escaliers"]
    return plan


async def _gemini(invite: str) -> str:
    from google.genai import types
    reponse = await shared.client.aio.models.generate_content(
        model=shared.MODELS_LIST[0], contents=[invite],
        config=types.GenerateContentConfig(system_instruction=CONSIGNE, response_mime_type="application/json", temperature=0.2))
    return reponse.text


async def _lampes_ha() -> dict:
    """Lampes et prises de Home Assistant {identifiant: nom} ; vide s'il est absent ou éteint."""
    etats = await asyncio.to_thread(meteo_domotique.ha_tous_les_etats)
    return {x["entity_id"]: x.get("attributes", {}).get("friendly_name") or x["entity_id"]
            for x in etats if x["entity_id"].startswith(("light.", "switch."))}


async def construire(description: str, plan: dict | None = None, modele=None) -> dict:
    """Nouveau plan (plan=None) ou plan corrigé. Enregistré seulement s'il est exploitable."""
    invite, connues = description, await _lampes_ha()
    if plan:
        noms = {p["id"]: p["nom"] for p in plan["pieces"]}
        actuel = {"pieces": [{k: p[k] for k in ("nom", "niveau", "x", "z", "largeur", "profondeur")} for p in plan["pieces"]],
                  "appareils": [{"nom": a["nom"], "type": a["type"], "piece": noms.get(a["piece"], a["piece"]), **({"ha": a["id"]} if a["id"] in connues else {})}
                                for a in plan["appareils"]]}
        invite = f"Plan actuel : {json.dumps(actuel, ensure_ascii=False)}\nCorrection demandée : {description}"
    if connues:
        invite += "\nLampes et prises Home Assistant : " + ", ".join(f"{k} ({v})" for k, v in list(connues.items())[:150])
    nouveau = valider(json.loads(await (modele or _gemini)(invite)), plan, connues)
    enregistrer(nouveau)
    initialiser_etats(nouveau)
    return nouveau


def initialiser_etats(plan: dict | None = None) -> None:
    """États simulés (éteint, 20 °C, en pause) pour les appareils du plan ; les états déjà connus sont gardés."""
    plan = plan or charger()
    defauts = {"sensor": 20.0, "speaker": "paused"}
    etats = {a["id"]: shared.SIMULATED_DOMOTIC_STATES.get(a["id"], defauts.get(a["type"], "off")) for a in plan["appareils"]}
    shared.SIMULATED_DOMOTIC_STATES.clear()
    shared.SIMULATED_DOMOTIC_STATES.update(etats)


def message_hud() -> str:
    return json.dumps({"action": "maison_plan", **charger()}, ensure_ascii=False)


def enceintes() -> list[dict]:
    """HomePods du plan : appareils « speaker » qui nomment leur HomePod (champ « homepod »)."""
    return [a for a in charger()["appareils"] if a["type"] == "speaker" and a.get("homepod")]


def enceinte(nom: str) -> dict | None:
    """L'enceinte d'une pièce dite à la voix (nom de pièce, mot clé ou nom du HomePod)."""
    cle, plan = _slug(nom), charger()
    for a in enceintes():
        p = next((p for p in plan["pieces"] if p["id"] == a["piece"]), {})
        if cle in {_slug(x) for x in (a["homepod"], a["piece"], p.get("nom", ""), *p.get("mots", []))}:
            return a
    return None
