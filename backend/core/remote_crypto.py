"""Chiffrement de bout en bout du Remote Control (le relais ne voit que du chiffré) : ECDH P-256 entre la clé fixe du PC et une clé éphémère du navigateur,
HKDF-SHA256 (sel = nonces des deux côtés) pour deux clés AES-256-GCM (une par sens), nonce AES = compteur strictement croissant (anti-rejeu).
Même construction côté navigateur : interfaces/frontend/src/distant/relais.ts (WebCrypto)."""
import base64

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

INFO = b"jarvis-rc-v1"
TAILLE_CLE_PUBLIQUE = 65   # point non compressé P-256
TAILLE_NONCE = 16
_MAX_COMPTEUR = 2 ** 53    # limite des entiers exacts en JavaScript


def b64(donnees: bytes) -> str:
    return base64.urlsafe_b64encode(donnees).rstrip(b"=").decode("ascii")


def deb64(texte: str) -> bytes:
    return base64.urlsafe_b64decode(texte + "=" * (-len(texte) % 4))


def nouvelle_cle() -> ec.EllipticCurvePrivateKey:
    return ec.generate_private_key(ec.SECP256R1())


def cle_vers_pem(cle) -> str:
    return cle.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode("ascii")


def pem_vers_cle(pem: str):
    return serialization.load_pem_private_key(pem.encode("ascii"), password=None)


def cle_publique(cle) -> bytes:
    return cle.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def _nonce(n: int) -> bytes:
    return b"\0\0\0\0" + n.to_bytes(8, "big")


class Session:
    """Clés d'une connexion (côté PC). `chiffrer` / `dechiffrer` : le compteur reçu doit croître, un message rejoué ou altéré lève ValueError / InvalidTag."""

    def __init__(self, cle_hote, pk_client: bytes, nc: bytes, nh: bytes):
        if len(pk_client) != TAILLE_CLE_PUBLIQUE or len(nc) != TAILLE_NONCE or len(nh) != TAILLE_NONCE:
            raise ValueError("tailles invalides")
        pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), pk_client)
        secret = cle_hote.exchange(ec.ECDH(), pub)
        okm = HKDF(algorithm=hashes.SHA256(), length=64, salt=nc + nh, info=INFO).derive(secret)
        self._recoit = AESGCM(okm[:32])    # navigateur -> PC
        self._envoie = AESGCM(okm[32:])    # PC -> navigateur
        self._n_envoi = 0
        self._dernier = -1

    def chiffrer(self, clair: bytes):
        n = self._n_envoi
        self._n_envoi += 1
        return n, self._envoie.encrypt(_nonce(n), clair, None)

    def dechiffrer(self, n, chiffre: bytes) -> bytes:
        if not isinstance(n, int) or isinstance(n, bool) or not self._dernier < n < _MAX_COMPTEUR:
            raise ValueError("compteur rejoué ou invalide")
        clair = self._recoit.decrypt(_nonce(n), chiffre, None)
        self._dernier = n
        return clair
