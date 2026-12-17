import builtins
import re
import os
from core.interlocuteur import nom_virgule

def _mots(t, mots):
    """Un des mots / expressions, en MOTS ENTIERS (« echec » dans « un echec de sauvegarde » reste vrai, mais « ar » dans « arrosage » non)."""
    return any(re.search(r"(?<!\w)" + re.escape(m) + r"(?!\w)", t) for m in mots)


# Module du cylindre correspondant à chaque élément du HUD que ce resolver pilote : la roue de recherche s'arrête dessus
# (sans cette annonce, elle devine d'après la phrase). Préfixes de sélecteurs.
_SELECTEUR_VERS_MODULE = {
    "#settings-": ("JARVIS", "Paramètres"), "#subtitle-toggle": ("JARVIS", "Sous-titres"), "#keyboard-toggle": ("JARVIS", None),
    "#close-recipe": ("CUISINE", "Recettes"), "#tp-close-btn": ("MAISON", "Capteurs"), "#wp-close-btn": ("MÉTÉO", None),
    "#calendar-hud": ("AGENDA", "Calendrier"), "#weather-hud": ("MÉTÉO", None), "#music-hud": ("MUSIQUE", None),
    "#gestures-": ("JEUX ET 3D", "Gestes"),
}


async def _action(action, selector=None, **kw):
    """send_web_action précédé de l'annonce du module concerné (sauf si le code a déjà annoncé plus précis)."""
    from core import module_catalogue
    if selector and not module_catalogue.deja_annonce():
        for prefixe, (cat, sous) in _SELECTEUR_VERS_MODULE.items():
            if selector.startswith(prefixe):
                module_catalogue.annoncer(cat, sous)
                break
    return await builtins.send_web_action(action, selector=selector, **kw)

async def _menu_roue(ouvert):
    """Dit au HUD d'ouvrir (ou fermer) le cylindre à catégories ; il attend que le cylindre soit au repos."""
    import json, asyncio
    if getattr(builtins, "CONNECTED_CLIENTS", None):
        msg = json.dumps({"action": "menu_roue", "ouvert": bool(ouvert)})
        await asyncio.gather(*[ws.send(msg) for ws in builtins.CONNECTED_CLIENTS], return_exceptions=True)

def nettoyer_accent(texte):
    import unicodedata
    return "".join(c for c in unicodedata.normalize('NFD', texte) if unicodedata.category(c) != 'Mn')

def _set_homepod_audio(actif: bool):
    """Bascule la sortie audio HomePod à chaud sans redémarrer."""
    import core.speech as speech_module
    try:
        if actif:
            from module.homepod_audio import jouer_sur_homepod
            speech_module._USE_HOMEPOD = True
            speech_module.jouer_sur_homepod = jouer_sur_homepod
        else:
            speech_module._USE_HOMEPOD = False
    except Exception as e:
        print(f"[HOMEPOD] Erreur bascule audio : {e}")
        return False
    os.environ["USE_HOMEPOD_AUDIO"] = "true" if actif else "false"
    return True

def _vue_meteo(t):
    """Vue du widget météo demandée par la phrase (texte sans accent) : aujourdhui, demain, semaine, pluie, temperature ; None
    si la phrase ne parle pas de météo. « temps » seul n'est pas retenu (« combien de temps »), ni le passé (« faisait », « hier »),
    ni la maison (thermostat, chauffage, pièces : c'est Home Assistant), ni « il fait froid » sans « dehors »."""
    if re.search(r"\b(faisait|hier|precedent|precedente|regle|regler|thermostat|chauffage|clim|climatisation|radiateur|salon|chambre|cuisine|bureau|piece|maison)\b", t):
        return None
    contexte = re.search(r"\b(meteo|quel temps|temps fait|temps va|temps demain|pleuvoir|parapluie)\b", t) or (
        re.search(r"\b(temperature|degres|chaud|froid)\b", t) and re.search(r"\b(dehors|exterieur|fait il)\b", t))
    pluie = re.search(r"\b(pleuvoir|parapluie|averse|il pleut)\b", t) or (re.search(r"\bpluie\b", t) and re.search(r"\b(va|prevu|prevue|demain|aujourd hui|ce soir|meteo)\b", t))
    if not (contexte or pluie):
        return None
    if re.search(r"\bdemain\b", t):
        return "demain"
    if re.search(r"\b(semaine|prochains jours|jours a venir|week end)\b", t):
        return "semaine"
    if pluie:
        return "pluie"
    if re.search(r"\b(temperature|degres|chaud|froid)\b", t):
        return "temperature"
    return "aujourdhui"


async def resoudre_dom_hud(cmd):
    """Gère le contrôle de l'interface graphique (DOM) du HUD via WebSocket."""
    t = nettoyer_accent(cmd.lower().replace("-", " ").strip())

    # S'il s'agit d'une commande complexe, composée ou contenant des formulaires,
    # on renvoie None pour laisser le "cerveau" IA (LLM) s'en occuper de façon autonome.
    exclusion_patterns = [
        r"\bet\b", r"\bpuis\b", r"\bprenom\b", r"\bnom\b", r"\bage\b", 
        r"\bsaisis\b", r"\btape\b", r"\becris\b", r"\bremplace\b", r"\blien\b"
    ]
    if any(re.search(pattern, t) for pattern in exclusion_patterns):
        return None

    # --- 1. PARAMÈTRES / CONFIGURATION (Commandes Simples et Instantanées) ---
    if any(k in t for k in ["ouvre les parametres", "affiche les parametres", "ouvre la config", "affiche la config", "ouvre les reglages"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#settings-button")
            return f"J'ouvre les paramètres de votre HUD{nom_virgule()}."
            
    if any(k in t for k in ["ferme les parametres", "masque les parametres", "ferme la config", "masque la config", "ferme les reglages"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#settings-close-btn")
            return f"Je ferme les paramètres{nom_virgule()}."

    # --- 3. TEXTE / SOUS-TITRES (HUD TEXT) ---
    # Le texte a ses tirets remplacés par des espaces (« sous titres ») : les mots-clés
    # écrits « sous-titres » ne correspondaient jamais. « desactive » est testé avant
    # « active », qu'il contient.
    if any(k in t for k in ["desactive les sous titres", "desactive le texte", "masque les sous titres", "masque le texte", "coupe le texte", "coupe les sous titres"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#subtitle-toggle")
            return f"Affichage des sous-titres désactivé{nom_virgule()}."

    if any(k in t for k in ["active les sous titres", "active le texte", "affiche les sous titres", "affiche le texte"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#subtitle-toggle")
            return f"Affichage des sous-titres activé{nom_virgule()}."

    # --- 4. MODE CLAVIER ---
    if any(k in t for k in ["active le clavier", "ouvre le clavier", "affiche le clavier"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#keyboard-toggle")
            return f"Clavier de commande activé{nom_virgule()}."
            
    if any(k in t for k in ["desactive le clavier", "ferme le clavier", "masque le clavier", "coupe le clavier"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#keyboard-toggle")
            return f"Clavier désactivé{nom_virgule()}."

    # --- 5. DÉTAILS DE RECETTE (RECIPE MODAL) ---
    if any(k in t for k in ["ferme la recette", "masque la recette"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#close-recipe")
            return f"Je ferme la fiche recette{nom_virgule()}."

    # --- 6. CAPTEURS INTÉRIEURS (TEMP PANEL) ---
    if any(k in t for k in ["ferme le panneau temperature", "ferme la temperature", "masque la temperature"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#tp-close-btn")
            return f"Je masque les capteurs intérieurs{nom_virgule()}."

    # --- 7. METEO PANEL (panneau Iron Man latéral) ---
    if any(k in t for k in ["ferme la meteo", "masque la meteo", "ferme le panneau meteo"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#wp-close-btn")
            return f"Je masque la météo{nom_virgule()}."

    # --- 8. SORTIE AUDIO HOMEPOD ---
    if any(k in t for k in ["passe ta voix sur le homepod", "mets ta voix sur le homepod",
                              "utilise le homepod", "active le homepod", "parle sur le homepod",
                              "voix sur le homepod", "bascule sur le homepod"]):
        ok = _set_homepod_audio(True)
        return f"Basculement sur le HomePod effectué{nom_virgule()}." if ok else f"Impossible de basculer sur le HomePod{nom_virgule()}."

    if any(k in t for k in ["repasse sur le casque", "reviens sur le casque", "desactive le homepod",
                              "coupe le homepod", "voix sur le casque", "bascule sur le casque"]):
        _set_homepod_audio(False)
        return f"Je repasse sur le casque{nom_virgule()}."

    # --- 9. WIDGET CALENDRIER ---
    if any(k in t for k in ["montre le calendrier", "montre moi le calendrier", "affiche le calendrier",
                              "ouvre le calendrier", "widget calendrier", "montre le widget calendrier"]):
        if hasattr(builtins, "send_web_action"):
            from core import module_catalogue
            module_catalogue.annoncer("AGENDA", "Calendrier")
            await _action("add_class", selector="#calendar-hud", class_name="hud-revealed")
            return f"Calendrier affiché{nom_virgule()}."

    if any(k in t for k in ["cache le calendrier", "masque le calendrier", "ferme le calendrier",
                              "retire le calendrier", "cache le widget calendrier"]):
        if hasattr(builtins, "send_web_action"):
            await _action("remove_class", selector="#calendar-hud", class_name="hud-revealed")
            return f"Calendrier masqué{nom_virgule()}."

    # --- 9. WIDGET MÉTÉO : questions (« la météo de demain », « va-t-il pleuvoir ») avec la vue correspondante ---
    vue = _vue_meteo(t)
    if vue and hasattr(builtins, "send_web_action") and not re.search(r"\b(cache|masque|ferme|retire)\b", t):
        from core import module_catalogue
        from module.weather_music_service import diffuser_prevision, resume_meteo
        # « météo à Lyon » : la ville demandée, pas celle du domicile (le widget, lui, reste local : on ne l'ouvre pas)
        if ailleurs := re.search(r"\b(?:meteo|temps|pleuvoir|pleut|pluie|fait il|temperature)\b.*?\b(?:a|au|en|sur|pour) (?!(?:la |le |l )?(?:demain|ce |cette |midi|minuit|l |dehors|exterieur|apres|semaine|week|jour|soir|matin|fin |debut|la nuit|\d))(.+)$", t):
            from module.globe_local import _lieu_fiable
            from module.weather_music_service import get_forecast
            ville = re.sub(r"\s+(?:demain|aujourd hui|ce soir|ce matin|cette semaine|ce week end)$", "", ailleurs.group(1)).strip(" ?.!").title()
            if lieu := await _lieu_fiable(ville):
                module_catalogue.annoncer("MÉTÉO", "Aujourd'hui")
                if prev := await get_forecast(lieu["lat"], lieu["lon"], ville):
                    return resume_meteo(prev, vue)
                return f"Je n'ai pas pu obtenir la météo de {ville}{nom_virgule()}."
        module_catalogue.annoncer("MÉTÉO", {"aujourdhui": "Aujourd'hui", "demain": "Demain", "semaine": "Semaine", "pluie": "Pluie", "temperature": "Température"}[vue])
        prev = await diffuser_prevision(vue)
        await _action("add_class", selector="#weather-hud", class_name="hud-revealed")
        return resume_meteo(prev, vue) if prev else f"Widget météo affiché{nom_virgule()}."

    # --- 9. WIDGET MÉTÉO (panneau bottom-right) ---
    if any(k in t for k in ["montre moi la meteo", "montre la meteo", "affiche la meteo", "affiche moi la meteo",
                              "widget meteo", "montre le widget meteo", "affiche le widget meteo",
                              "montre moi le widget meteo"]):
        if hasattr(builtins, "send_web_action"):
            await _action("add_class", selector="#weather-hud", class_name="hud-revealed")
            return f"Widget météo affiché{nom_virgule()}."

    if any(k in t for k in ["cache le widget meteo", "masque le widget meteo", "ferme le widget meteo",
                              "retire le widget meteo"]):
        if hasattr(builtins, "send_web_action"):
            await _action("remove_class", selector="#weather-hud", class_name="hud-revealed")
            return f"Widget météo masqué{nom_virgule()}."

    # --- 9b. CYLINDRE À CATÉGORIES (menu en roue) ---
    if _mots(t, ["ouvre le cylindre", "affiche le cylindre", "montre le cylindre", "ouvre moi le cylindre", "affiche moi le cylindre",
                 "montre moi le cylindre", "ouvre le menu", "affiche le menu", "montre le menu", "ouvre les categories", "affiche les categories"]):
        if hasattr(builtins, "send_web_action"):
            await _menu_roue(True)
            return f"J'ouvre le cylindre{nom_virgule()}."
    if _mots(t, ["ferme le cylindre", "cache le cylindre", "masque le cylindre", "ferme le menu", "cache le menu", "ferme les categories"]):
        if hasattr(builtins, "send_web_action"):
            await _menu_roue(False)
            return f"Je ferme le cylindre{nom_virgule()}."

    # --- 10. WIDGET MUSIQUE ---
    if any(k in t for k in ["montre la musique", "montre moi la musique", "montre-moi la musique",
                              "affiche la musique", "affiche moi la musique", "affiche-moi la musique",
                              "widget musique", "montre le widget musique", "affiche le widget musique",
                              "montre le lecteur", "affiche le lecteur"]):
        if hasattr(builtins, "send_web_action"):
            await _action("add_class", selector="#music-hud", class_name="hud-revealed")
            return f"Widget musique affiché{nom_virgule()}."

    if any(k in t for k in ["cache la musique", "masque la musique", "ferme la musique",
                              "cache le widget musique", "masque le widget musique",
                              "cache le lecteur", "masque le lecteur"]):
        if hasattr(builtins, "send_web_action"):
            await _action("remove_class", selector="#music-hud", class_name="hud-revealed")
            return f"Widget musique masqué{nom_virgule()}."



    # --- 11b. MODE ÉCHECS ---
    # (« quitte / ferme / arrête les échecs » est laissé à module/echecs_local.py)
    if _mots(t, ["mode echecs", "joue aux echecs", "on joue aux echecs", "on joue une partie d echecs", "partie d echecs", "jeu d echecs", "lance les echecs", "ouvre les echecs"])             and not _mots(t, ["quitte", "ferme", "arrete", "stop"]):
        if hasattr(builtins, "CONNECTED_CLIENTS") and builtins.CONNECTED_CLIENTS:
            import json, asyncio
            msg = json.dumps({"action": "chess_start"})
            await asyncio.gather(*[ws.send(msg) for ws in builtins.CONNECTED_CLIENTS], return_exceptions=True)
            return f"Déploiement du plateau d'échecs 3D{nom_virgule()}."

    # --- 12. MODE AR (HAND TRACKING) ---
    if _mots(t, ["active le mode ar", "active l'ar", "lance le mode ar", "active le tracking", "active les gestes", "lance l'ar", "ouvre l'ar"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#gestures-toggle:not(.active)")
            return f"J'active le mode de détection AR{nom_virgule()}."

    if _mots(t, ["desactive le mode ar", "desactive l'ar", "coupe le mode ar", "coupe l'ar", "ferme l'ar", "desactive le tracking", "desactive les gestes"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#gestures-toggle.active")
            return f"Je désactive le mode de détection AR{nom_virgule()}."

    # --- 13. MODE AR MIROIR ---
    if _mots(t, ["active le miroir ar", "active l'ar miroir", "bascule en ar miroir", "ar miroir"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#gestures-mirror:not(.active)")
            return f"Mode miroir AR activé{nom_virgule()}."

    if _mots(t, ["desactive le miroir ar", "desactive l'ar miroir", "reviens en ar direct", "ar direct"]):
        if hasattr(builtins, "send_web_action"):
            await _action("click", selector="#gestures-mirror.active")
            return f"Mode miroir AR désactivé. Retour au flux direct{nom_virgule()}."

    return None

# Injection builtins pour la résolution locale globale
builtins.resoudre_dom_hud = resoudre_dom_hud
