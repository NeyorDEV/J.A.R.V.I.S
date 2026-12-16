"""Import d'un export ChatGPT ou Claude (conversations.json, seul ou dans son .zip) vers la mémoire vivante.

Seules les phrases de l'utilisateur partent, par la file d'extraction (filtre des données sensibles et plafond de dépense inclus).
"""
import glob
import json
import os
import zipfile

from module import mv_sources

MAX_CONVERSATIONS = 200


def trouver(dossier: str) -> str | None:
    """Le plus récent conversations.json ou export .zip qui en contient un."""
    candidats = glob.glob(os.path.join(dossier, "conversations.json")) + glob.glob(os.path.join(dossier, "*", "conversations.json"))
    for z in glob.glob(os.path.join(dossier, "*.zip")):
        try:
            with zipfile.ZipFile(z) as a:
                if "conversations.json" in a.namelist():
                    candidats.append(z)
        except (OSError, zipfile.BadZipFile):
            continue
    return max(candidats, key=os.path.getmtime, default=None)


def phrases(chemin: str) -> list:
    """Une chaîne par conversation (titre puis messages de l'utilisateur), les plus récentes en dernier."""
    if chemin.lower().endswith(".zip"):
        with zipfile.ZipFile(chemin) as a:
            donnees = json.loads(a.read("conversations.json").decode("utf-8"))
    else:
        with open(chemin, encoding="utf-8") as f:
            donnees = json.load(f)
    sortie = []
    for c in donnees[-MAX_CONVERSATIONS:]:
        if "chat_messages" in c:   # Claude
            dits = [m.get("text", "") for m in c["chat_messages"] if m.get("sender") == "human"]
        else:                      # ChatGPT
            messages = [n.get("message") for n in (c.get("mapping") or {}).values()]
            dits = [p for m in messages if m and (m.get("author") or {}).get("role") == "user"
                    for p in (m.get("content") or {}).get("parts", []) if isinstance(p, str)]
        if any(d.strip() for d in dits):
            sortie.append(f"{c.get('title') or c.get('name') or ''} : " + " | ".join(d.strip() for d in dits if d.strip()))
    return sortie


def importer(chemin: str) -> int:
    """Nombre de conversations mises en file."""
    return sum(mv_sources.alimenter("conversation", t) for t in phrases(chemin))
