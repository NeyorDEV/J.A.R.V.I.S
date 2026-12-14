"""Remote Control : piloter JARVIS depuis n'importe quel navigateur, partout, sans VPN ni port ouvert.
Le PC se connecte lui-même (connexion sortante, WSS) à un relais Cloudflare (tools/relais_cloudflare) ; le navigateur ouvre la page servie par ce relais.
Les messages sont chiffrés de bout en bout (core/remote_crypto.py) : le relais ne voit rien. Un navigateur s'appaire comme un téléphone du réseau local
(code à 8 chiffres, jeton, droits : core/appareils.py) ; chaque navigateur apparaît à core/ws_handler.py comme un WebSocket (`CanalRelais`).
Réglages (jarvis_config.json) : `remote_control` (bool), `remote_relais` (adresse https du relais). Secrets : data/remote.json (non versionné)."""
import asyncio
import json
import os
import secrets
import time
from collections import deque
from types import SimpleNamespace

from core import remote_crypto as C

_RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FICHIER = os.path.join(_RACINE, "data", "remote.json")
MAX_HELLO_PAR_MINUTE = 20     # poignées de main acceptées : chacune coûte un ECDH
TAILLE_MAX_TRAME = 60000     # le relais refuse les trames de plus de 64 000 caractères
DELAI_HELLO_S = 30            # un navigateur qui n'ouvre pas la poignée de main dans ce délai est coupé
ETAT = {"connecte": False, "navigateurs": 0, "erreur": ""}
_hote = None


# ── réglages et identité ─────────────────────────────────────────────────────────────────────────────────────────────
def _cfg(cle: str, valeur=None):
    from core import i18n
    try:
        try:
            with open(i18n._CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        if valeur is None:
            return cfg.get(cle)
        cfg[cle] = valeur
        with open(i18n._CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return None


def actif() -> bool:
    return bool(_cfg("remote_control"))


def definir_actif(oui: bool) -> None:
    _cfg("remote_control", bool(oui))


def relais() -> str:
    return str(_cfg("remote_relais") or "").rstrip("/")


def adresse_valide(url: str) -> bool:
    """https obligatoire (les messages sont chiffrés, mais la page, elle, doit arriver intacte) ; http seulement pour un essai sur cette machine."""
    return url.startswith("https://") or url.startswith("http://localhost") or url.startswith("http://127.0.0.1")


def definir_relais(url: str) -> bool:
    url = url.strip().rstrip("/")
    if not adresse_valide(url) or len(url) > 200 or " " in url:
        return False
    _cfg("remote_relais", url)
    return True


def identite() -> dict:
    """Salle (identifiant de 128 bits), secret d'hôte et clé fixe du PC : créés au premier usage dans data/remote.json."""
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("salle") and d.get("secret") and d.get("cle"):
            return {"salle": d["salle"], "secret": d["secret"], "cle": C.pem_vers_cle(d["cle"])}
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/remote_control.py:76", _exc_silencieuse)
    d = {"salle": secrets.token_hex(16), "secret": secrets.token_hex(32), "cle": C.cle_vers_pem(C.nouvelle_cle())}
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    tmp = FICHIER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    os.replace(tmp, FICHIER)
    return {"salle": d["salle"], "secret": d["secret"], "cle": C.pem_vers_cle(d["cle"])}


def url_appairage(code: str) -> str:
    """Lien à ouvrir (ou QR code) : salle et clé publique du PC dans le fragment (jamais envoyé au serveur), plus le code à usage unique."""
    ident = identite()
    return f"{relais()}/telephone.html#r={ident['salle']}&k={C.b64(C.cle_publique(ident['cle']))}&c={code}"


# ── le faux WebSocket d'un navigateur ──────────────────────────────────────────────────────────────────────────────────
class CanalRelais:
    """Ce que voit core/ws_handler.py d'un navigateur arrivé par le relais : send / recv / close / itération, comme un vrai WebSocket."""
    canal = "relais"
    remote_address = ("relais", 0)
    request = SimpleNamespace(headers={})

    def __init__(self, hote, cid: str, session):
        self._hote, self.cid, self._session = hote, cid, session
        self._file: asyncio.Queue = asyncio.Queue()
        self.ferme = False

    def recevoir(self, texte: str) -> None:
        self._file.put_nowait(texte)

    def fin(self) -> None:
        if not self.ferme:
            self.ferme = True
            self._file.put_nowait(None)

    async def send(self, texte: str) -> None:
        if self.ferme:
            raise ConnectionError("canal fermé")
        await self._hote.envoyer(self.cid, self._session, texte)

    async def recv(self) -> str:
        t = await self._file.get()
        if t is None:
            self._file.put_nowait(None)
            raise ConnectionError("canal fermé")
        return t

    async def close(self, code: int = 1000, reason: str = "") -> None:
        await self._hote.couper(self.cid)
        self.fin()

    def __aiter__(self):
        return self

    async def __anext__(self) -> str:
        t = await self._file.get()
        if t is None:
            self._file.put_nowait(None)
            raise StopAsyncIteration
        return t


# ── connexion au relais ─────────────────────────────────────────────────────────────────────────────────────────────────
class HoteRelais:
    def __init__(self, url_relais: str, gerer_connexion):
        self.url = url_relais.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        self.ident = identite()
        self._gerer = gerer_connexion
        self._ws = None
        self._canaux: dict = {}
        self._attente: dict = {}
        self._hellos: deque = deque()
        self._taches: set = set()

    async def run(self) -> None:
        import websockets
        delai = 2
        while True:
            try:
                async with websockets.connect(f"{self.url}/h/{self.ident['salle']}", additional_headers={"x-hote-secret": self.ident["secret"]},
                                              ping_interval=None, max_size=2 ** 17, open_timeout=15) as ws:
                    self._ws = ws
                    ETAT.update(connecte=True, erreur="")
                    delai = 2
                    print("[REMOTE] Connecté au relais.")
                    veille = asyncio.ensure_future(self._veille(ws))
                    try:
                        async for brut in ws:
                            await self._trame(brut)
                    finally:
                        veille.cancel()
                        self._ws = None
                        self._fermer_canaux()   # tout de suite : la fermeture du WebSocket peut durer, et la diffusion attendrait sur des navigateurs déjà perdus
            except asyncio.CancelledError:
                raise
            except Exception as e:
                ETAT["erreur"] = f"{type(e).__name__}: {str(e)[:120]}"
                print(f"[REMOTE] Relais injoignable ({ETAT['erreur']}), nouvel essai dans {delai} s.")
            finally:
                self._ws = None
                self._fermer_canaux()
            await asyncio.sleep(delai)
            delai = min(delai * 2, 60)

    def _fermer_canaux(self) -> None:
        ETAT.update(connecte=False, navigateurs=0)
        for canal in list(self._canaux.values()):
            canal.fin()
        self._canaux.clear()
        self._attente.clear()

    async def _veille(self, ws) -> None:
        """« ping » toutes les 25 s (le relais répond « pong » sans se réveiller) et coupure des navigateurs qui n'ouvrent pas de session."""
        while True:
            await asyncio.sleep(25)
            await ws.send("ping")
            limite = time.monotonic() - DELAI_HELLO_S
            for cid in [c for c, t in self._attente.items() if t < limite]:
                self._attente.pop(cid, None)
                await self.couper(cid)

    def _lancer(self, coro) -> None:
        t = asyncio.ensure_future(coro)
        self._taches.add(t)
        t.add_done_callback(self._taches.discard)

    async def _trame(self, brut) -> None:
        if not isinstance(brut, str) or brut == "pong":
            return
        try:
            m = json.loads(brut)
        except ValueError:
            return
        if not isinstance(m, dict):
            return
        t, cid = m.get("t"), m.get("c")
        if t == "ouvert" and isinstance(cid, str):
            self._attente[cid] = time.monotonic()
        elif t == "ferme" and isinstance(cid, str):
            self._attente.pop(cid, None)
            canal = self._canaux.pop(cid, None)
            if canal:
                canal.fin()
                ETAT["navigateurs"] = len(self._canaux)
        elif t == "hello" and isinstance(cid, str):
            await self._hello(cid, m)
        elif t == "m" and isinstance(cid, str):
            canal = self._canaux.get(cid)
            if canal is None:
                return
            try:
                canal.recevoir(canal._session.dechiffrer(m.get("n"), C.deb64(str(m.get("d", "")))).decode("utf-8"))
            except Exception:
                print("[REMOTE] Message invalide ou rejoué : navigateur coupé.")
                await canal.close()
                self._canaux.pop(cid, None)
                ETAT["navigateurs"] = len(self._canaux)

    async def _hello(self, cid: str, m: dict) -> None:
        maintenant = time.monotonic()
        while self._hellos and maintenant - self._hellos[0] > 60:
            self._hellos.popleft()
        if cid in self._canaux or len(self._hellos) >= MAX_HELLO_PAR_MINUTE:
            return
        self._hellos.append(maintenant)
        try:
            nh = secrets.token_bytes(C.TAILLE_NONCE)
            session = C.Session(self.ident["cle"], C.deb64(str(m.get("pk", ""))), C.deb64(str(m.get("nc", ""))), nh)
        except Exception:
            await self.couper(cid)
            return
        self._attente.pop(cid, None)
        canal = CanalRelais(self, cid, session)
        self._canaux[cid] = canal
        ETAT["navigateurs"] = len(self._canaux)
        await self._ws.send(json.dumps({"c": cid, "t": "srv", "nh": C.b64(nh)}))

        async def _vivre():
            try:
                await self._gerer(canal)
            finally:
                canal.fin()
                self._canaux.pop(cid, None)
                ETAT["navigateurs"] = len(self._canaux)
        self._lancer(_vivre())

    async def envoyer(self, cid: str, session, texte: str) -> None:
        if self._ws is None:
            raise ConnectionError("relais déconnecté")
        n, chiffre = session.chiffrer(texte.encode("utf-8"))
        trame = json.dumps({"c": cid, "t": "m", "n": n, "d": C.b64(chiffre)})
        if len(trame) > TAILLE_MAX_TRAME:
            print(f"[REMOTE] Message trop gros pour le relais ({len(trame)} octets) : non envoyé.")   # shortcut : pas de découpage, les images lourdes n'arrivent pas au navigateur distant
            return
        await asyncio.wait_for(self._ws.send(trame), 10)

    async def couper(self, cid: str) -> None:
        if self._ws is not None:
            try:
                await self._ws.send(json.dumps({"c": cid, "t": "fermer"}))
            except Exception as _exc_silencieuse:
                from core.trace_erreurs import noter
                noter("core/remote_control.py:278", _exc_silencieuse)


# ── démarrage et arrêt (appelés depuis la boucle du serveur WebSocket) ────────────────────────────────────────────────────
def lancer() -> bool:
    """Démarre la connexion au relais si le Remote Control est activé et configuré. Doit être appelée depuis la boucle du serveur WebSocket."""
    global _hote
    if _hote is not None and not _hote.done():
        return True
    if not actif() or not relais():
        return False
    from core.ws_handler import gerer_connexion_ws
    hote = HoteRelais(relais(), gerer_connexion_ws)
    _hote = asyncio.ensure_future(hote.run())
    return True


def arreter() -> None:
    global _hote
    if _hote is not None:
        _hote.cancel()
        _hote = None
    ETAT.update(connecte=False, navigateurs=0)
