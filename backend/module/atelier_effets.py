"""atelier_effets.py — les vrais effets de l'atelier 3D (modèle Gemini, exécution isolée, parole, HUD, questions).
Les tests n'y touchent pas : ils passent tests/atelier_faux.FauxEffets."""
import asyncio
import os
from pathlib import Path

from module import atelier_script as sc


def racine() -> Path:
    import core.shared as shared
    return Path(shared.RACINE_PROJET) / "data" / "atelier"


class EffetsReels:
    def __init__(self, python: str):
        self.python = str(python)

    def modele(self, consigne: str, demande: str, images=None) -> str:
        """Gemini d'abord ; en panne, secours Groq pour le texte seul (Groq ne voit pas les photos du scan)."""
        import core.shared as shared
        contenu: list = [f"{consigne}\n\n{demande}"]
        if images:
            from google.genai import types
            contenu += [types.Part.from_bytes(data=i, mime_type="image/jpeg") for i in images]
        cause = "Gemini n'est pas actif"
        for m in [m for m in shared.MODELS_LIST[:3] if m] if shared.client else []:   # failover entre modèles, comme le reste de JARVIS
            try:
                return shared.client.models.generate_content(model=m, contents=contenu).text or ""
            except Exception as e:  # noqa: BLE001
                cause = f"Gemini indisponible ({type(e).__name__})"
        if not images and shared.groq_client:
            try:
                r = shared.groq_client.chat.completions.create(model="openai/gpt-oss-120b", messages=[{"role": "user", "content": contenu[0]}])
                return r.choices[0].message.content or ""
            except Exception as e:  # noqa: BLE001
                cause += f", Groq aussi ({type(e).__name__})"
        raise RuntimeError(cause)

    def executer(self, code: str, dossier: Path) -> sc.Resultat:
        return sc.executer_script(code, dossier, self.python)

    def rendre(self, stl: Path, n: int = 3) -> list[bytes]:
        """Rendus PNG de la pièce (dessus, face, côté) par un script du venv isolé ; lève si le rendu est impossible."""
        import json
        import shutil
        import subprocess
        import tempfile
        rendu = Path(__file__).with_name("atelier_rendu.py")
        with tempfile.TemporaryDirectory(prefix="atelier_rendu_") as tmp:
            script = Path(tmp) / "atelier_rendu.py"
            shutil.copyfile(rendu, script)
            env = {k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
            p = subprocess.run([self.python, "-I", str(script), str(stl), tmp, str(n)], capture_output=True, text=True, timeout=60, cwd=tmp, env=env)
            if p.returncode != 0:
                raise RuntimeError(p.stderr.strip().splitlines()[-1][:200] if p.stderr.strip() else "rendu impossible")
            return [Path(f).read_bytes() for f in json.loads(p.stdout.strip().splitlines()[-1])]

    def image_vers_stl(self, photo: bytes) -> Path:
        """Photo -> service externe (GLB) -> STL simplifié par le venv isolé. Rend le chemin d'un STL temporaire ; lève Image3DImpossible."""
        import shutil
        import subprocess
        import tempfile
        from module import atelier_image3d as i3d
        glb = i3d.generer(photo)
        tmp = Path(tempfile.mkdtemp(prefix="atelier_img3d_"))
        try:
            (tmp / "modele.glb").write_bytes(glb)
            script = tmp / "atelier_convert.py"
            shutil.copyfile(Path(__file__).with_name("atelier_convert.py"), script)
            env = {k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
            from module.atelier import MAX_TRIANGLES_ORGANIQUE
            p = subprocess.run([self.python, "-I", str(script), str(tmp / "modele.glb"), str(tmp / "sortie.stl"), str(MAX_TRIANGLES_ORGANIQUE)],
                               capture_output=True, text=True, timeout=120, cwd=str(tmp), env=env)
            if p.returncode != 0:
                raise i3d.Image3DImpossible("Je n'ai pas pu convertir le modèle reçu.")
            final = Path(tempfile.mkstemp(prefix="atelier_img3d_", suffix=".stl")[1])
            shutil.copyfile(tmp / "sortie.stl", final)
            return final
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def parler(self, texte: str) -> None:
        from core import parole
        parole.parler(texte)

    def diffuser(self, etat: dict) -> None:
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync({"action": "atelier_etat", **etat})

    async def demander(self, question: str) -> str:
        from core.confirmation import demander_reponse
        return (await demander_reponse(question, timeout=90.0)) or ""


async def oui_non(question: str) -> bool:
    from core.confirmation import demander_confirmation
    return await demander_confirmation(None, question, timeout=60.0, question=True)


async def preparer_env() -> "Path | None":
    """Python du venv de l'atelier ; propose de le créer s'il manque. None si refusé ou échec."""
    from module import atelier_env
    if (py := await asyncio.to_thread(atelier_env.python_atelier, racine())) is not None:
        return py
    from core import parole
    from core.web_bridge import diffuser_web_sync
    etapes: list = []

    def diffuser(phase: str, actif: bool, **plus) -> None:
        diffuser_web_sync({"action": "atelier_etat", "actif": actif, "phase": phase, "projet": "", "etapes": etapes, **plus})

    def suivi(texte: str, pct: int, detail: str = "") -> None:
        if not etapes:
            parole.parler("J'installe l'environnement, comptez une à deux minutes. Vous pouvez suivre à l'écran.")
        if not etapes or etapes[-1]["texte"] != texte:
            if etapes:
                etapes[-1]["etat"] = "fait"
            etapes.append({"texte": texte, "etat": "cours"})
        diffuser("installation", True, progres=pct, detail=detail)

    ok = await atelier_env.preparer(racine(), oui_non, suivi=suivi)
    py = await asyncio.to_thread(atelier_env.python_atelier, racine()) if ok else None
    if py is None and etapes:   # échec en route (un refus, lui, n'affiche rien)
        etapes[-1]["etat"] = "attente"
        diffuser("echec", False)
    return py
