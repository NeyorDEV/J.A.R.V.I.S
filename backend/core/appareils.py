"""Appareils appairés (téléphone, tablette) : accès réseau désactivé par défaut, code d'appairage à usage unique, jeton révocable.
Le serveur WebSocket (core/ws_handler.py) classe chaque connexion avec `classer_connexion` : « local » (HUD du PC), « distant » (jeton exigé) ou « refuse »."""
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import threading
import time
from urllib.parse import urlsplit

_RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FICHIER = os.path.join(_RACINE, "data", "appareils.json")
VALIDITE_CODE_S = 120
MAX_ECHECS = 5        # essais de code ratés tolérés...
PAUSE_ECHECS_S = 300  # ...pendant cette durée, tous appareils confondus : au-delà, plus aucun appairage
_VERROU = threading.RLock()
_codes: dict = {}     # code -> expiration (monotonic)
_echecs: list = []    # horodatages (monotonic) des essais ratés

# Messages qu'un appareil distant a le droit d'envoyer ; tout le reste (fichiers, réglages, désinstallation, coffre, domotique…) reste réservé au HUD du PC.
TYPES_DISTANTS = frozenset({"user_input", "stop_audio", "confirm_response", "music_control", "get_alarmes"})
_ENTETES_PROXY = ("x-forwarded-for", "x-forwarded-host", "x-real-ip", "forwarded", "tailscale-user-login")
_CGNAT = ipaddress.ip_network("100.64.0.0/10")   # adresses Tailscale


# ── réglage « accès téléphone » ─────────────────────────────────────────────────────────────────────────────────────
def _config(valeur=None):
    """Lit (valeur None) ou écrit le réglage `acces_telephone` de jarvis_config.json (chemin de core/i18n)."""
    from core import i18n
    try:
        try:
            with open(i18n._CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        if valeur is None:
            return bool(cfg.get("acces_telephone"))
        cfg["acces_telephone"] = bool(valeur)
        with open(i18n._CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def acces_actif() -> bool:
    return _config()


def definir_acces(actif: bool) -> bool:
    return _config(actif)


# ── stockage ────────────────────────────────────────────────────────────────────────────────────────────────────────
def charger() -> list:
    with _VERROU:
        try:
            with open(FICHIER, encoding="utf-8") as f:
                liste = json.load(f).get("appareils", [])
            return [a for a in liste if isinstance(a, dict) and a.get("id") and a.get("jeton_hash")]
        except Exception:
            return []


def _sauver(liste: list) -> None:
    with _VERROU:
        os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
        tmp = FICHIER + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"appareils": liste}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, FICHIER)


def _public(a: dict) -> dict:
    return {k: a.get(k) for k in ("id", "nom", "cree", "vu", "complet")}


def lister() -> list:
    return [_public(a) for a in charger()]


# ── appairage ───────────────────────────────────────────────────────────────────────────────────────────────────────
def nouveau_code() -> str:
    """Code à 8 chiffres, valable 2 minutes, utilisable une seule fois."""
    with _VERROU:
        maintenant = time.monotonic()
        for c in [c for c, fin in _codes.items() if fin < maintenant]:
            del _codes[c]
        code = f"{secrets.randbelow(10 ** 8):08d}"
        _codes[code] = maintenant + VALIDITE_CODE_S
        return code


def echanger_code(code: str, nom: str):
    """(appareil, jeton) si le code est valide, sinon None. Le jeton n'est rendu qu'ici : seul son empreinte est gardée."""
    with _VERROU:
        maintenant = time.monotonic()
        _echecs[:] = [t for t in _echecs if maintenant - t < PAUSE_ECHECS_S]
        if len(_echecs) >= MAX_ECHECS:
            return None
        trouve = None
        for c, fin in list(_codes.items()):
            if fin >= maintenant and hmac.compare_digest(c.encode(), str(code).strip().encode()):
                trouve = c
        if trouve is None:
            _echecs.append(maintenant)
            return None
        del _codes[trouve]
        jeton = secrets.token_urlsafe(32)
        nom = " ".join(str(nom or "").split())[:40] or "Téléphone"
        appareil = {"id": secrets.token_hex(4), "nom": nom, "cree": time.strftime("%Y-%m-%dT%H:%M:%S"), "vu": "", "complet": False,
                    "jeton_hash": hashlib.sha256(jeton.encode()).hexdigest()}
        liste = charger()
        liste.append(appareil)
        _sauver(liste)
        return _public(appareil), jeton


def verifier_jeton(jeton):
    """L'appareil (dict public) qui porte ce jeton, ou None."""
    if not isinstance(jeton, str) or not 20 <= len(jeton) <= 200:
        return None
    h = hashlib.sha256(jeton.encode()).hexdigest()
    with _VERROU:
        liste = charger()
        for a in liste:
            if hmac.compare_digest(a["jeton_hash"], h):
                maintenant = time.strftime("%Y-%m-%dT%H:%M:%S")
                if a.get("vu", "")[:16] != maintenant[:16]:   # écriture au plus une fois par minute
                    a["vu"] = maintenant
                    _sauver(liste)
                return _public(a)
    return None


def _trouver(liste: list, ref: str):
    ref = " ".join(str(ref or "").lower().split())
    return next((a for a in liste if a["id"] == ref or a.get("nom", "").lower() == ref), None)


def revoquer(ref: str):
    """Nom de l'appareil révoqué (son jeton ne marche plus), ou None."""
    with _VERROU:
        liste = charger()
        a = _trouver(liste, ref)
        if not a:
            return None
        _sauver([x for x in liste if x["id"] != a["id"]])
        return a.get("nom")


def definir_complet(ref: str, complet: bool):
    """Donne (ou retire) à l'appareil les mêmes droits que le clavier du PC. Renvoie son nom, ou None."""
    with _VERROU:
        liste = charger()
        a = _trouver(liste, ref)
        if not a:
            return None
        a["complet"] = bool(complet)
        _sauver(liste)
        return a.get("nom")


# ── classement des connexions ───────────────────────────────────────────────────────────────────────────────────────
def _loopback(ip) -> bool:
    try:
        a = ipaddress.ip_address(str(ip).split("%")[0])
        return a.is_loopback or bool(getattr(a, "ipv4_mapped", None) and a.ipv4_mapped.is_loopback)
    except ValueError:
        return False


def _hote_autorise(hote: str) -> bool:
    """Réseau local, Tailscale (100.64.0.0/10 et *.ts.net) ou nom .local : jamais un site public."""
    if hote.endswith((".ts.net", ".local")):
        return True
    try:
        a = ipaddress.ip_address(hote)
    except ValueError:
        return False
    return a.is_private or (a.version == 4 and a in _CGNAT)


def classer_connexion(origine, ip_distante, entetes) -> str:
    """« local » : HUD du PC (WebView native ou page localhost:5173) arrivant par la boucle locale, sans relais.
    « distant » : appareil du réseau local ou de Tailscale, avec jeton, si l'accès téléphone est activé.
    « refuse » : tout le reste (site web quelconque, adresse publique, accès désactivé).
    Un relais local (tailscale serve) arrive de 127.0.0.1 mais avec une origine ou des en-têtes qui trahissent un appareil distant."""
    noms = {str(k).lower() for k in (entetes or {}).keys()}
    boucle = _loopback(ip_distante) and not (noms & set(_ENTETES_PROXY))
    if not origine:
        return "local" if boucle else ("distant" if acces_actif() else "refuse")
    o = urlsplit(str(origine).lower().strip())
    hote = o.hostname or ""
    if o.scheme == "chrome-extension":
        return "local" if boucle else "refuse"   # l'extension JARVIS n'a de sens que sur ce PC
    if o.scheme not in ("http", "https"):
        return "refuse"
    try:
        port = o.port
    except ValueError:
        return "refuse"
    if boucle and hote in ("localhost", "127.0.0.1", "::1") and port == 5173:
        return "local"
    if acces_actif() and _hote_autorise(hote) and port in (None, 5173):
        return "distant"
    return "refuse"
