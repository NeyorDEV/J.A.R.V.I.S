"""Resolver local du globe 3D : navigation, itinéraires, position et zoom (sans IA).

Seul resolver du globe : l'ancien plugins/globe_resolver.py s'enregistrait sous le même
nom (builtins.traiter_globe_local) et l'emportait ou non selon l'ordre de
chargement au démarrage ; il a été supprimé.
"""

import asyncio
import builtins
import json
import os
import re
import subprocess
import time

import core.shared as shared
from core.interlocuteur import nom_virgule
from core.web_bridge import geocode_lieu_detaille, nom_lieu_inverse, envoyer_commande_globe

# Un lieu n'est retenu que si Nominatim le juge assez important : les faux positifs
# (« La Terre », lieu-dit près de La Rochelle ; « Ma position », un centre au Bénin ;
# une rue, un restaurant...) sont sous 0,2, les vrais lieux au-dessus de 0,5, même les
# petits villages (Retournac : 0,52).
IMPORTANCE_MIN = 0.3

# « Montre-moi la Terre » doit afficher le globe, pas chercher un lieu nommé « Terre »
_LA_TERRE = {"terre", "la terre", "planete", "planète", "la planete", "la planète", "planete terre",
             "planète terre", "le globe", "globe", "monde", "le monde", "globe terrestre"}

# Les déclencheurs sont des expressions régulières comparées en mots entiers (« situe » ne doit pas
# être trouvé dans « situation »). Dans chaque liste, la forme la plus longue d'abord.
_FERMER = [r"(?:ferme|cache|quitte|masque|enl[eè]ve|retire|ferme[rz]|quitter) (?:le |la )?(?:globe(?: terrestre)?|carte(?: du monde)?|navigation|terre|plan[eè]te|vue spatiale|vue de la terre|vue de l'espace)",
           r"sor(?:s|tir) du globe", r"retour [àa] jarvis"]

_GLOBE = [r"(?:affiche|montre(?:[- ]moi)?|ouvre|lance|active) (?:le globe|la terre|la plan[eè]te|la carte du monde|la mappemonde|le planisph[eè]re)",
          r"globe terrestre", r"vue de la terre", r"zoom sur la terre", r"vue spatiale", r"vue depuis l'espace", r"vue de l'espace",
          r"carte du monde", r"mappemonde", r"(?:zoom arri[eè]re|d[eé]zoom) total"]

# Déclencheurs explicitement géographiques : si le lieu est introuvable, on le dit.
_LIEU_EXPLICITES = [r"survole", r"navigue vers", r"va vers", r"vol vers", r"vole vers", r"zoome sur", r"zoom sur",
                    r"fais un survol de", r"localise", r"situe sur la carte"]
# Déclencheurs génériques (« trouve », « où est »...) : servent aussi hors géographie ;
# sans vrai lieu, on laisse la phrase aux autres resolvers / à l'IA.
_LIEU_GENERIQUES = [r"(?:emm[eè]ne|am[eè]ne|transporte)[- ]moi (?:à|au|aux|en)", r"(?:va|voyage|allons) (?:à|au|aux|en)",
                    r"affiche[- ]moi", r"affiche", r"montre[- ]moi", r"montre", r"trouve",
                    r"o[uù] est situ[eé]e?", r"o[uù] se trouve", r"o[uù] se situe", r"o[uù] est", r"situe", r"direction"]

# Ce que ces mots désignent dans JARVIS n'est jamais un lieu, même si une ville porte ce nom
# (« Ça » -> la Californie, « Menu » -> Francfort, « Droite » -> la gare de Rouen Rive-Droite).
_PAS_UN_LIEU = {"ça", "ca", "cela", "ceci", "menu", "droite", "gauche", "haut", "bas", "suivant", "précédent", "statistiques",
                "stats", "musique", "radar", "météo", "meteo", "agenda", "calendrier", "console", "notes", "mails", "caméras",
                "cameras", "paramètres", "parametres", "réglages", "aide", "veille", "ligne", "suite", "fond", "travail"}
_DETERMINANTS_PERSONNELS = re.compile(r"^(?:mon|ma|mes|ton|ta|tes|son|sa|ses|notre|nos|votre|vos|ce|cet|cette|ces|un|une|des)\b")
# Un commerce, une école, une gare ou une administration n'est pas un lieu à survoler sur un globe
_CATEGORIES_ECARTEES = {"amenity", "shop", "office", "railway", "craft", "leisure"}

_POSITION = [r"ma position", r"o[uù] suis[- ]je", r"localise[- ]moi", r"o[uù] je suis", r"o[uù] est[- ]ce que je suis",
             r"o[uù] je me trouve"]

_DEZOOM = [r"d[eé]zoom(?:e|er)?", r"zoom arri[eè]re", r"[eé]loigne(?:[- ]toi)?", r"prends de la hauteur", r"plus loin", r"recule(?:r|z)?"]
_ZOOM = [r"zoom(?:e|er)?", r"zoom avant", r"rapproche(?:[- ]toi)?", r"plus pr[eè]s"]


def _trouve(motifs, t):
    """Premier motif présent en mots entiers dans t (re.Match), ou None."""
    for m in motifs:
        trouve = re.search(rf"(?<![\w-])(?:{m})(?!\w)", t)
        if trouve:
            return trouve
    return None


# Après le déclencheur : les mots à retirer devant le nom du lieu
_ARTICLES = ["sur la carte ", "sur le globe ", "la ville de ", "la ville ", "le pays ", "le ", "la ", "l'",
             "les ", "ma ville ", "mon pays "]


def _distance_vol(rang):
    """Distance de la caméra au centre de la Terre (rayon 100) selon le type de lieu :
    plus loin pour un continent ou un pays, plus près pour une ville. Reste au-dessus du
    seuil de 175 où le globe bascule sur la carte 2D détaillée."""
    if rang <= 4:
        return 380
    if rang <= 12:
        return 300
    return 230


def _position_configuree():
    """(lat, lon, ville) enregistrés dans jarvis_config.json, ou None."""
    try:
        with open(os.path.join(shared.RACINE_PROJET, "jarvis_config.json"), "r", encoding="utf-8") as f:
            cfg = json.load(f)
        lat, lon = cfg.get("latitude"), cfg.get("longitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            return float(lat), float(lon), cfg.get("city") or ""
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("module/globe_local.py:85", _exc_silencieuse)
    return None


# Position actuelle donnée par le service de localisation de Windows (Wi-Fi / réseau,
# précision de l'ordre de la ville). La fenêtre JARVIS n'a pas accès à la géolocalisation
# du navigateur, et la ville de la configuration est le domicile, pas la position du moment.
_PS_POSITION = r"""
Add-Type -AssemblyName System.Device
$w = New-Object System.Device.Location.GeoCoordinateWatcher([System.Device.Location.GeoPositionAccuracy]::High)
if ($w.Permission -eq 'Denied') { exit 4 }
if (-not $w.TryStart($false, [TimeSpan]::FromSeconds(10))) { exit 2 }
$fin = (Get-Date).AddSeconds(8)
while ($w.Position.Location.IsUnknown -and (Get-Date) -lt $fin) { Start-Sleep -Milliseconds 200 }
$c = $w.Position.Location
$w.Stop()
if ($c.IsUnknown) { exit 3 }
[string]::Format([Globalization.CultureInfo]::InvariantCulture, '{0};{1};{2}', $c.Latitude, $c.Longitude, $c.HorizontalAccuracy)
"""
_cache_position = {"t": 0.0, "pos": None}


def _position_windows_sync():
    """(lat, lon, précision en mètres) via la localisation de Windows, ou None."""
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_POSITION],
            capture_output=True, text=True, timeout=25,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if res.returncode != 0:
            print(f"[GLOBE] Localisation Windows indisponible (code {res.returncode} : "
                  f"{ {2: 'service non démarré', 3: 'position inconnue', 4: 'accès refusé'}.get(res.returncode, '?') })")
            return None
        lat, lon, precision = (float(x) for x in res.stdout.strip().split(";"))
        return lat, lon, precision
    except Exception as e:
        print(f"[GLOBE] Erreur localisation Windows : {e}")
        return None


async def _position_actuelle():
    """Position actuelle (mise en cache 5 minutes : la mesure prend quelques secondes)."""
    if _cache_position["pos"] and time.time() - _cache_position["t"] < 300:
        return _cache_position["pos"]
    pos = await asyncio.to_thread(_position_windows_sync)
    if pos:
        _cache_position.update(t=time.time(), pos=pos)
    return pos


async def _lieu_fiable(nom, strict=False):
    """Résultat de géocodage si le lieu est assez important pour être un vrai lieu, sinon None.
    strict : phrase ambiguë (« montre X ») : écarte aussi les commerces, gares, écoles..."""
    bas = nom.lower()
    if bas in _PAS_UN_LIEU or _DETERMINANTS_PERSONNELS.match(bas):
        return None
    lieu = await geocode_lieu_detaille(nom)
    if lieu and lieu["importance"] >= IMPORTANCE_MIN and not (strict and lieu.get("categorie") in _CATEGORIES_ECARTEES):
        return lieu
    if lieu:
        print(f"[GLOBE] « {nom} » écarté : {lieu['nom'][:60]} (importance {lieu['importance']:.2f})")
    return None


def _nettoyer_lieu(reste):
    """Retire les articles, la ponctuation et « sur la carte » autour d'un nom de lieu."""
    reste = reste.strip().lstrip("-").strip().rstrip(".,?!; ").strip()
    if reste.startswith("moi "):
        reste = reste[4:].strip()
    for art in _ARTICLES:
        if reste.startswith(art):
            reste = reste[len(art):]
    for fin in (" sur la carte", " sur le globe", " s'il te plaît", " s'il te plait", " stp"):
        if reste.endswith(fin):
            reste = reste[: -len(fin)]
    return reste.rstrip(".,?!; ").strip()


_JUSQUE = r"(?:jusqu['’ ]?(?:à|a|au)|à|au|a|vers|pour)"


def _etapes(t):
    """(départ ou None, arrivée) d'une demande d'itinéraire, ou None. Départ None = là où l'on est."""
    if not re.search(r"\b(?:itin[ée]raire|trajet)\b|\bcomment (?:aller|me rendre)\b|\b(?:route|chemin) (?:de|depuis|entre|vers|jusqu)", t):
        return None
    for motif, ordre in ((rf"\b(?:de|depuis)\s+(.+?)\s+(?:à|a|au|vers|jusqu['’ ]?(?:à|a|au)|et)\s+(.+)", (1, 2)),
                         (r"\bentre\s+(.+?)\s+et\s+(.+)", (1, 2)),
                         (rf"\b(?:aller|rendre|itin[ée]raire|trajet|route|chemin)\s+{_JUSQUE}\s+(.+?)\s+(?:depuis|de|en partant de)\s+(.+)", (2, 1))):
        m = re.search(motif, t)
        if m:
            return _nettoyer_lieu(m.group(ordre[0])), _nettoyer_lieu(m.group(ordre[1]))
    m = re.search(rf"\b(?:aller|rendre|itin[ée]raire|trajet|route|chemin)\s+(?:pour aller\s+)?{_JUSQUE}\s+(?!aller\b)(.+)", t)
    return (None, _nettoyer_lieu(m.group(1))) if m else None


async def traiter_globe_local(texte: str):
    """Détecte les commandes du globe 3D et les envoie au frontend (globe.ts)."""
    t = texte.lower().strip()

    # 1. Fermer (priorité absolue). Les vues 3D (« ferme la carte 3D / domotique ») ont
    #    leur propre commande de fermeture.
    if _trouve(_FERMER, t) and not any(k in t for k in ["3d", "domotique"]):
        await envoyer_commande_globe(globe_action="hide")
        return f"Navigation fermée. Je reviens à l'interface principale{nom_virgule()}."

    # Ne pas détourner une recherche de fichier, une demande d'image ou une info générale
    # (ni « une affiche » au sens d'un poster)
    if any(k in t for k in ["dossier", "fichier", "document", "archive", "programme", "histoire", "blague",
                            "raconte", "explique", "définition", "une affiche", "l'affiche",
                            "cette affiche", "image", "photo", "dessin"]):
        return None
    if _trouve(_GLOBE, t):
        await envoyer_commande_globe(globe_action="show_earth")
        return f"Vue depuis l'espace activée{nom_virgule()}."
    # « carte » (carte domotique, carte bancaire...) aussi, sauf « ... sur la carte »
    if "carte" in t and "sur la carte" not in t:
        return None
    # 2. Ma position : la position actuelle donnée par Windows ; à défaut le domicile
    #    réglé dans JARVIS (annoncé comme tel) ; à défaut la géolocalisation du navigateur.
    if _trouve(_POSITION, t):
        pos = await _position_actuelle()
        if pos:
            lat, lon, precision = pos
            ville = await nom_lieu_inverse(lat, lon) or ""
            await envoyer_commande_globe(globe_action="my_location", lat=lat, lon=lon, target=ville)
            if not ville:
                return f"Voici votre position actuelle{nom_virgule()}."
            if precision <= 2000:
                return f"Vous êtes actuellement à {ville}{nom_virgule()}."
            # Localisation par Wi-Fi / réseau : souvent à quelques kilomètres près
            pres = "près d'" if ville[:1].lower() in "aeiouyàâéèêîôûh" else "près de "
            km = max(1, round(precision / 1000))
            return f"Vous êtes actuellement {pres}{ville}{nom_virgule()}, à environ {km} km près."
        domicile = _position_configuree()
        if domicile:
            lat, lon, ville = domicile
            await envoyer_commande_globe(globe_action="my_location", lat=lat, lon=lon, target=ville)
            return (f"Je n'ai pas accès à votre position actuelle{nom_virgule()} : la localisation de "
                    f"Windows ne répond pas. J'affiche votre domicile" + (f", {ville}." if ville else "."))
        await envoyer_commande_globe(globe_action="my_location")
        return f"Je tente de vous localiser{nom_virgule()}."

    # 3. Itinéraire (« de X à Y », « entre X et Y », « à Y depuis X », « pour aller à Y »)
    etapes = _etapes(t)
    if etapes:
        nom_depart, nom_arrivee = etapes
        arrivee = await _lieu_fiable(nom_arrivee.title(), strict=not nom_depart)
        if not nom_depart:
            if not arrivee:
                return None
            pos = await _position_actuelle() or _position_configuree()
            if not pos:
                return f"Je ne sais pas d'où vous partez{nom_virgule()}. Dites « itinéraire de telle ville à {nom_arrivee.title()} »."
            depart, nom_depart = {"lat": pos[0], "lon": pos[1]}, "votre position"
        else:
            depart, nom_depart = await _lieu_fiable(nom_depart.title()), nom_depart.title()
        if depart and arrivee:
            await envoyer_commande_globe(
                globe_action="route",
                from_lat=depart["lat"], from_lon=depart["lon"], from_name=nom_depart,
                to_lat=arrivee["lat"], to_lon=arrivee["lon"], to_name=nom_arrivee.title(),
            )
            return f"Itinéraire tracé de {nom_depart} à {nom_arrivee.title()}{nom_virgule()}."
        return f"Je n'ai pas pu localiser les deux villes{nom_virgule()}. Vérifiez les noms et réessayez."

    # 4. Survol d'un lieu (avant le zoom : « zoome sur Paris » est un survol)
    for explicite, motifs in [(True, _LIEU_EXPLICITES), (False, _LIEU_GENERIQUES)]:
        mot = _trouve(motifs, t)
        if not mot:
            continue
        reste = _nettoyer_lieu(t[mot.end():])
        if reste in _LA_TERRE:
            await envoyer_commande_globe(globe_action="show_earth")
            return f"Vue depuis l'espace activée{nom_virgule()}."
        if len(reste) < 2:
            break
        nom_lieu = reste.title()
        lieu = await _lieu_fiable(nom_lieu, strict=not explicite)
        if lieu:
            await envoyer_commande_globe(globe_action="fly_to", lat=lieu["lat"], lon=lieu["lon"],
                                         target=nom_lieu, distance=_distance_vol(lieu["rang"]))
            return f"Survol de {nom_lieu} en cours{nom_virgule()}."
        if explicite:
            return f"Je n'ai pas réussi à localiser {nom_lieu}{nom_virgule()}. Essayez avec un nom plus précis."
        break

    # 5. Zoom avant / arrière, seulement quand le globe est affiché
    if shared.GLOBE_VISIBLE:
        if _trouve(_DEZOOM, t):
            await envoyer_commande_globe(globe_action="zoom_out")
            return f"Je prends de la hauteur{nom_virgule()}."
        if _trouve(_ZOOM, t):
            await envoyer_commande_globe(globe_action="zoom_in")
            return f"Je me rapproche{nom_virgule()}."
    elif re.match(r"^(?:jarvis[ ,]+)?(?:d[ée]zoom(?:e|er)?|zoom(?:e|er)?)(?: (?:avant|arri[èe]re))?[\s.!?]*$", t):
        # « zoome » seul finissait dans le lanceur d'applications (« je lance Zoom »)
        return f"Aucune carte n'est affichée{nom_virgule()}. Dites « affiche la Terre » pour en ouvrir une."

    return None


builtins.traiter_globe_local = traiter_globe_local
