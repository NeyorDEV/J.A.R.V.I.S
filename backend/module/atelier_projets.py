"""atelier_projets.py — projets de l'atelier 3D : data/atelier/<projet>/vNN.py + vNN.stl + vNN.json.
Jamais d'effacement : revenir à une version en crée une nouvelle."""
import json
import re
import shutil
import time
import unicodedata
from pathlib import Path

_NOM = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


_RESERVES = re.compile(r"con|prn|aux|nul|com\d|lpt\d|venv")   # noms interdits par Windows, et le venv de l'atelier


def nettoyer_nom(nom: str) -> str:
    """« Pièce à l'étage » -> piece-a-l-etage ; toujours un nom de dossier valide."""
    sans = unicodedata.normalize("NFD", nom.lower()).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", sans).strip("-")[:50].strip("-") or "piece"
    return f"{base}-piece" if _RESERVES.fullmatch(base) else base


class Projets:
    def __init__(self, racine: Path):
        self.racine = Path(racine)

    def _dossier(self, projet: str) -> Path:
        if not _NOM.fullmatch(projet or ""):
            raise ValueError(f"nom de projet invalide : {projet!r}")
        return self.racine / projet

    def creer(self, nom: str) -> str:
        """Nom nettoyé et unique (« Torx T7 » -> torx-t7, puis torx-t7-2) ; le dossier est créé."""
        if ".." in nom or "/" in nom or "\\" in nom:
            raise ValueError(f"nom de projet invalide : {nom!r}")
        base = nettoyer_nom(nom)
        choisi, i = base, 2
        while (self.racine / choisi).exists():
            choisi, i = f"{base}-{i}", i + 1
        (self.racine / choisi).mkdir(parents=True)
        return choisi

    def chercher(self, mots: str) -> str | None:
        """Projet dont le nom contient tous les mots dits (« boîtier » -> boitier-2) ; le plus récent s'il y en a plusieurs ; None sinon."""
        voulus = set(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFD", mots.lower()).encode("ascii", "ignore").decode())) - {"de", "du", "des", "la", "le", "les", "l", "d"}
        if not voulus:
            return None
        faits = [(f.stat().st_mtime, f.parent.name) for f in self.racine.glob("*/v*.json") if voulus <= set(f.parent.name.split("-"))]
        return max(faits)[1] if faits else None

    def dupliquer(self, source: str, nom: str) -> str:
        """Nouveau projet dont la version 1 est la dernière version de `source` (la source n'est pas touchée)."""
        code, stl = self.lire(source)
        stats = self.versions(source)[-1]["stats"]
        projet = self.creer(nom)
        self.enregistrer(projet, code, stl, stats)
        return projet

    def dernier(self) -> str | None:
        """La pièce modifiée le plus récemment (pour « ouvre l'atelier » après un redémarrage)."""
        faits = [(f.stat().st_mtime, f.parent.name) for f in self.racine.glob("*/v*.json")]
        return max(faits)[1] if faits else None

    def _numeros(self, projet: str) -> list[int]:
        d = self._dossier(projet)
        return sorted(int(f.stem[1:]) for f in d.glob("v*.json")) if d.exists() else []

    def enregistrer(self, projet: str, code: str, stl: Path, stats: dict) -> int:
        d = self._dossier(projet)
        d.mkdir(parents=True, exist_ok=True)
        n = (self._numeros(projet) or [0])[-1] + 1
        (d / f"v{n:02d}.py").write_text(code, encoding="utf-8")
        shutil.copyfile(stl, d / f"v{n:02d}.stl")
        (d / f"v{n:02d}.json").write_text(json.dumps({"stats": stats, "date": time.strftime("%Y-%m-%d %H:%M:%S")}), encoding="utf-8")
        return n

    def versions(self, projet: str) -> list[dict]:
        d = self._dossier(projet)
        return [{"n": n, **json.loads((d / f"v{n:02d}.json").read_text(encoding="utf-8"))} for n in self._numeros(projet)]

    def lire(self, projet: str, n: int | None = None) -> tuple[str, Path]:
        numeros = self._numeros(projet)
        if not numeros or (n is not None and n not in numeros):
            raise ValueError(f"version introuvable : {projet} v{n}")
        n = numeros[-1] if n is None else n
        d = self._dossier(projet)
        return (d / f"v{n:02d}.py").read_text(encoding="utf-8"), d / f"v{n:02d}.stl"

    def revenir(self, projet: str, n: int) -> int:
        code, stl = self.lire(projet, n)
        stats = json.loads((self._dossier(projet) / f"v{n:02d}.json").read_text(encoding="utf-8"))["stats"]
        return self.enregistrer(projet, code, stl, stats)

    def exporter(self, projet: str, n: int, dossier: Path, format: str = "stl") -> Path:
        """Copie le STL (ou le convertit en 3MF) ; ne remplace jamais un fichier existant (suffixe -2, -3…)."""
        _, stl = self.lire(projet, n)
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        ext = "3mf" if format == "3mf" else "stl"
        dest, i = dossier / f"{projet}-v{n}.{ext}", 2
        while dest.exists():
            dest, i = dossier / f"{projet}-v{n}-{i}.{ext}", i + 1
        if ext == "3mf":
            from module.atelier_3mf import ecrire_3mf
            ecrire_3mf(stl, dest)
        else:
            shutil.copyfile(stl, dest)
        return dest
