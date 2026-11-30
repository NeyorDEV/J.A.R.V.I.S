"""Remote Control (core/remote_crypto.py, core/remote_control.py) : chiffrement de bout en bout, protocole de l'hôte vers le relais, réglages. Faux relais, aucun réseau."""
import asyncio
import json

import pytest

pytest.importorskip("cryptography")   # absent de l'environnement minimal de la CI
from cryptography.exceptions import InvalidTag  # noqa: E402
from cryptography.hazmat.primitives import hashes  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from cryptography.hazmat.primitives.kdf.hkdf import HKDF  # noqa: E402

from core import remote_control as RC  # noqa: E402
from core import remote_crypto as C  # noqa: E402


class Navigateur:
    """Le côté navigateur (relais.ts), refait ici avec la même construction pour vérifier l'interopérabilité des deux côtés."""

    def __init__(self, cle_hote_pub: bytes):
        self.cle = C.nouvelle_cle()
        self.pk = C.cle_publique(self.cle)
        self.nc = bytes(range(16))
        self.hote_pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), cle_hote_pub)

    def deriver(self, nh: bytes):
        secret = self.cle.exchange(ec.ECDH(), self.hote_pub)
        okm = HKDF(algorithm=hashes.SHA256(), length=64, salt=self.nc + nh, info=b"jarvis-rc-v1").derive(secret)
        self.k_envoi, self.k_recoit = AESGCM(okm[:32]), AESGCM(okm[32:])
        self.n = 0

    def chiffrer(self, texte: str):
        n = self.n
        self.n += 1
        return n, self.k_envoi.encrypt(b"\0\0\0\0" + n.to_bytes(8, "big"), texte.encode(), None)

    def dechiffrer(self, n: int, ct: bytes) -> str:
        return self.k_recoit.decrypt(b"\0\0\0\0" + n.to_bytes(8, "big"), ct, None).decode()


def test_chiffrement_dans_les_deux_sens_et_anti_rejeu():
    hote = C.nouvelle_cle()
    nav = Navigateur(C.cle_publique(hote))
    nh = bytes(range(100, 116))
    s = C.Session(hote, nav.pk, nav.nc, nh)
    nav.deriver(nh)
    n, ct = nav.chiffrer("bonjour")
    assert s.dechiffrer(n, ct) == b"bonjour"
    n2, ct2 = s.chiffrer("réponse".encode())
    assert nav.dechiffrer(n2, ct2) == "réponse"
    with pytest.raises(ValueError):
        s.dechiffrer(n, ct)   # rejeu du même message
    n3, ct3 = nav.chiffrer("suite")
    with pytest.raises(InvalidTag):
        s.dechiffrer(n3, ct3[:-1] + bytes([ct3[-1] ^ 1]))   # message altéré
    assert s.dechiffrer(n3, ct3) == b"suite"                 # l'altération n'a pas consommé le compteur
    for mauvais in (-1, 2 ** 53, True, "3", None):
        with pytest.raises(ValueError):
            s.dechiffrer(mauvais, ct3)


def test_deux_connexions_ont_des_cles_differentes_et_un_nonce_change_tout():
    hote = C.nouvelle_cle()
    nav = Navigateur(C.cle_publique(hote))
    s1 = C.Session(hote, nav.pk, nav.nc, bytes(16))
    s2 = C.Session(hote, nav.pk, nav.nc, bytes([1]) * 16)
    assert s1.chiffrer(b"x")[1] != s2.chiffrer(b"x")[1]
    for pk, nc, nh in ((b"\x04" * 10, nav.nc, bytes(16)), (nav.pk, b"court", bytes(16)), (nav.pk, nav.nc, b"")):
        with pytest.raises(ValueError):
            C.Session(hote, pk, nc, nh)


def test_cle_et_base64():
    cle = C.nouvelle_cle()
    assert C.cle_publique(C.pem_vers_cle(C.cle_vers_pem(cle))) == C.cle_publique(cle)
    assert len(C.cle_publique(cle)) == 65 and C.deb64(C.b64(b"\x00\xff" * 33)) == b"\x00\xff" * 33 and "=" not in C.b64(b"ab")


@pytest.fixture
def banc(monkeypatch, tmp_path):
    monkeypatch.setattr(RC, "FICHIER", str(tmp_path / "remote.json"))
    RC.ETAT.update(connecte=False, navigateurs=0, erreur="")
    RC.definir_relais("https://relais.example.workers.dev")
    envoyees, vues = [], []

    class FauxRelais:
        async def send(self, trame):
            envoyees.append(json.loads(trame))

    async def gerer(canal):
        vues.append(canal)
        async for m in canal:
            vues.append(m)

    hote = RC.HoteRelais(RC.relais(), gerer)
    hote._ws = FauxRelais()
    return hote, envoyees, vues


def run(coro):
    return asyncio.run(coro)


def test_poignee_de_main_puis_messages_dans_les_deux_sens(banc):
    hote, envoyees, vues = banc
    nav = Navigateur(C.cle_publique(hote.ident["cle"]))

    async def scenario():
        await hote._trame(json.dumps({"t": "ouvert", "c": "abc"}))
        await hote._trame(json.dumps({"t": "hello", "c": "abc", "pk": C.b64(nav.pk), "nc": C.b64(nav.nc)}))
        srv = envoyees[-1]
        assert srv["t"] == "srv" and srv["c"] == "abc"
        nav.deriver(C.deb64(srv["nh"]))
        n, ct = nav.chiffrer('{"type": "auth", "jeton": "x"}')
        await hote._trame(json.dumps({"t": "m", "c": "abc", "n": n, "d": C.b64(ct)}))
        await asyncio.sleep(0.05)
        assert vues[1] == '{"type": "auth", "jeton": "x"}'            # le gestionnaire reçoit le texte en clair
        await vues[0].send('{"action": "auth_ok"}')                      # et répond par le même canal, chiffré
        rep = envoyees[-1]
        assert rep["t"] == "m" and rep["c"] == "abc" and "auth_ok" not in json.dumps(rep)
        assert nav.dechiffrer(rep["n"], C.deb64(rep["d"])) == '{"action": "auth_ok"}'
        assert RC.ETAT["navigateurs"] == 1
        await hote._trame(json.dumps({"t": "ferme", "c": "abc"}))
        await asyncio.sleep(0.05)
        assert RC.ETAT["navigateurs"] == 0 and vues[0].ferme
    run(scenario())


def test_message_rejoue_ou_corrompu_coupe_le_navigateur(banc):
    hote, envoyees, vues = banc
    nav = Navigateur(C.cle_publique(hote.ident["cle"]))

    async def scenario():
        await hote._trame(json.dumps({"t": "hello", "c": "abc", "pk": C.b64(nav.pk), "nc": C.b64(nav.nc)}))
        nav.deriver(C.deb64(envoyees[-1]["nh"]))
        n, ct = nav.chiffrer("un")
        trame = json.dumps({"t": "m", "c": "abc", "n": n, "d": C.b64(ct)})
        await hote._trame(trame)
        await hote._trame(trame)   # rejeu
        await asyncio.sleep(0.05)
        assert envoyees[-1] == {"c": "abc", "t": "fermer"} and "abc" not in hote._canaux
    run(scenario())


def test_hello_invalide_ignore_et_limite_de_debit(banc):
    hote, envoyees, _ = banc

    async def scenario():
        await hote._trame(json.dumps({"t": "hello", "c": "x1", "pk": "AAAA", "nc": "AAAA"}))
        assert envoyees[-1] == {"c": "x1", "t": "fermer"} and not hote._canaux
        envoyees.clear()
        nav = Navigateur(C.cle_publique(hote.ident["cle"]))
        for i in range(RC.MAX_HELLO_PAR_MINUTE + 5):
            await hote._trame(json.dumps({"t": "hello", "c": f"c{i}", "pk": C.b64(nav.pk), "nc": C.b64(nav.nc)}))
        assert len([e for e in envoyees if e["t"] == "srv"]) <= RC.MAX_HELLO_PAR_MINUTE - 1   # le 1er essai invalide a aussi compté
        for bruit in ("pong", "pas du json", "[1, 2]", json.dumps({"t": "m", "c": "inconnu", "n": 0, "d": "AA"}), 12):
            await hote._trame(bruit)   # aucune exception
    run(scenario())


def test_trame_trop_grosse_pour_le_relais_non_envoyee(banc):
    hote, envoyees, _ = banc
    nav = Navigateur(C.cle_publique(hote.ident["cle"]))

    async def scenario():
        await hote._trame(json.dumps({"t": "hello", "c": "abc", "pk": C.b64(nav.pk), "nc": C.b64(nav.nc)}))
        avant = len(envoyees)
        canal = hote._canaux["abc"]
        await canal.send("x" * 100_000)
        assert len(envoyees) == avant   # ignorée : le relais couperait la connexion de l'hôte
        await canal.send("petit")
        assert len(envoyees) == avant + 1
    run(scenario())


def test_reglages_et_identite(banc, tmp_path, monkeypatch):
    assert RC.definir_relais("https://x.workers.dev/") and RC.relais() == "https://x.workers.dev"
    assert RC.definir_relais("http://localhost:8787") and RC.relais() == "http://localhost:8787"
    for mauvais in ("http://exemple.com", "ftp://x", "https://a b", "", "https://" + "a" * 250):
        assert not RC.definir_relais(mauvais)
    assert RC.relais() == "http://localhost:8787"
    assert RC.actif() is False
    RC.definir_actif(True)
    assert RC.actif() is True
    a, b = RC.identite(), RC.identite()
    assert a["salle"] == b["salle"] and len(a["salle"]) == 32 and C.cle_publique(a["cle"]) == C.cle_publique(b["cle"])
    url = RC.url_appairage("12345678")
    assert url.startswith("http://localhost:8787/telephone.html#r=" + a["salle"] + "&k=") and url.endswith("&c=12345678")
    assert "jeton" not in open(RC.FICHIER, encoding="utf-8").read()   # rien d'autre que salle, secret d'hôte et clé


def test_un_canal_ferme_se_comporte_comme_un_websocket_ferme(banc):
    hote, _, _ = banc
    canal = RC.CanalRelais(hote, "abc", None)

    async def scenario():
        canal.recevoir("a")
        assert await canal.recv() == "a"
        canal.fin()
        with pytest.raises(ConnectionError):
            await canal.send("x")
        with pytest.raises(ConnectionError):
            await canal.recv()
        assert [m async for m in canal] == []
    run(scenario())
