"""Voix locale Piper entre edge-tts et la voix Windows. Active si `piper` de jarvis_config.json donne un exe et un modèle présents :
{"piper": {"exe": "C:/…/piper.exe", "modele": "C:/…/fr_FR-….onnx"}} (à télécharger par l'utilisateur)."""
import asyncio
import os
import subprocess

from core import reglages, voix_registre


def _config() -> dict:
    c = reglages.lire().get("piper")
    return c if isinstance(c, dict) else {}


def disponible() -> bool:
    c = _config()
    return os.path.isfile(str(c.get("exe", ""))) and os.path.isfile(str(c.get("modele", "")))


async def synthetiser(texte: str, base: str) -> str:
    c, chemin = _config(), base + ".wav"
    await asyncio.to_thread(subprocess.run, [c["exe"], "--model", c["modele"], "--output_file", chemin],
                            input=texte.encode("utf-8"), check=True, capture_output=True, timeout=30,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return chemin


voix_registre.enregistrer("piper", 80, disponible, synthetiser)
