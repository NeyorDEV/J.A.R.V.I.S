"""atelier_script.py — scripts 3D écrits par le modèle : contrôle (AST), constantes réglables, exécution isolée.

Le script ne tourne jamais dans JARVIS : sous-processus `python -I` (venv de l'atelier), dossier de travail
isolé, environnement vide, délai. Pas un bac à sable absolu : le contrôle AST + l'isolation du processus."""
import ast
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

IMPORTS_PERMIS = {"trimesh", "numpy", "math", "shapely", "assemblage"}   # assemblage : module/assemblage.py, copié à côté du script
NOMS_REFUSES = {"open", "exec", "eval", "compile", "input", "__import__", "globals", "locals", "vars",
                "getattr", "setattr", "delattr", "breakpoint", "memoryview"}
# Le script est écrit par un modèle : les chemins qui lisent, écrivent ou lancent quelque chose sont refusés par leur nom
# (np.savetxt, trimesh.load, trimesh.util.os, mesh.export / show…). Filet, pas un bac à sable.
ACCES_REFUSES = {"os", "sys", "subprocess", "importlib", "builtins", "ctypes", "ctypeslib", "shutil", "pathlib", "socket", "lib", "f2py", "testing",
                 "load", "loads", "loadtxt", "genfromtxt", "fromfile", "fromregex", "tofile", "save", "savez", "savez_compressed", "savetxt", "memmap", "open_memmap",
                 "DataSource", "load_mesh", "load_path", "load_scene", "load_remote", "export", "show", "dump_to_file", "resources", "remote", "interfaces",
                 "system", "popen", "open"}
COTE_MAX = 500.0  # mm : au-delà (ou <= 0), la cote est refusée avant toute exécution
_RUNNER = Path(__file__).with_name("atelier_runner.py")
_ASSEMBLAGE = Path(__file__).with_name("assemblage.py")


@dataclass
class Resultat:
    ok: bool
    stl: Path | None = None
    stats: dict = field(default_factory=dict)
    erreur: str = ""


def verifier_code(code: str) -> list[str]:
    """Liste des refus ; vide = code accepté (rien n'est exécuté ici)."""
    try:
        arbre = ast.parse(code)
    except SyntaxError as e:
        return [f"syntaxe : {e.msg} (ligne {e.lineno})"]
    refus = []
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            refus += [f"import refusé : {a.name}" for a in n.names
                      if a.name.split(".")[0] not in IMPORTS_PERMIS or ACCES_REFUSES & set(a.name.split("."))]
        elif isinstance(n, ast.ImportFrom):
            morceaux = (n.module or "").split(".")
            if n.level or morceaux[0] not in IMPORTS_PERMIS or ACCES_REFUSES & {*morceaux, *(a.name for a in n.names)}:
                refus.append(f"import refusé : {n.module or '.'}")
        elif isinstance(n, ast.Name) and (n.id in NOMS_REFUSES or (n.id.startswith("__") and n.id.endswith("__"))):
            refus.append(f"nom refusé : {n.id}")
        elif isinstance(n, ast.Attribute) and (n.attr in ACCES_REFUSES or (n.attr.startswith("__") and n.attr.endswith("__"))):
            refus.append(f"attribut refusé : {n.attr}")
    if not any(isinstance(n, ast.FunctionDef) and n.name == "build" and not n.args.args for n in arbre.body):
        refus.append("fonction build() sans argument absente")
    return refus


def _constantes(code: str) -> dict[str, ast.Assign]:
    """Constantes MAJUSCULES numériques au niveau du module : nom -> nœud."""
    trouvees = {}
    for n in ast.parse(code).body:
        if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id.isupper() and isinstance(n.value, ast.Constant)
                and isinstance(n.value.value, (int, float)) and not isinstance(n.value.value, bool)):
            trouvees[n.targets[0].id] = n
    return trouvees


_PLAGE = re.compile(r"^([A-Z][A-Z0-9_]*)\s*=\s*[-+0-9.eE]+\s*#\s*plage\s+([0-9]+(?:[.,][0-9]+)?)\s*(?:-|a|à)\s*([0-9]+(?:[.,][0-9]+)?)\s*$", re.M)


def lire_plages(code: str) -> dict[str, tuple[float, float]]:
    """Bornes écrites par le modèle en commentaire (`# plage 20-80`) : nom -> (min, max) en mm."""
    return {m[1]: (float(m[2].replace(",", ".")), float(m[3].replace(",", "."))) for m in _PLAGE.finditer(code)
            if float(m[2].replace(",", ".")) < float(m[3].replace(",", "."))}


def lire_constantes(code: str) -> dict[str, float]:
    return {nom: float(n.value.value) for nom, n in _constantes(code).items()}


def constantes_lues(code: str) -> set[str]:
    """Noms que le script relit : une constante jamais lue n'aurait aucun effet, donc pas de curseur."""
    return {n.id for n in ast.walk(ast.parse(code)) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def constantes_entieres(code: str) -> set[str]:
    return {nom for nom, n in _constantes(code).items() if isinstance(n.value.value, int)}


def remplacer_constantes(code: str, valeurs: dict[str, float]) -> str:
    """Nouveau code avec les constantes changées ; ValueError si inconnue ou hors de ]0 ; 500] mm.
    Une constante entière (nombre de dents) le reste, une décimale aussi."""
    connues = _constantes(code)
    plages = lire_plages(code)
    lignes = [ligne.encode("utf-8") for ligne in code.split("\n")]   # les colonnes de l'AST sont en octets
    changes = []
    for nom, v in valeurs.items():
        if nom not in connues:
            raise ValueError(f"constante inconnue : {nom}")
        if not 0 < float(v) <= COTE_MAX:
            raise ValueError(f"cote refusée : {nom} = {v} (de 0 exclu à {COTE_MAX:g} mm)")
        if nom in plages and not plages[nom][0] <= float(v) <= plages[nom][1]:
            raise ValueError(f"cote refusée : {nom} = {v} (cette pièce accepte de {plages[nom][0]:g} à {plages[nom][1]:g} mm)")
        noeud = connues[nom].value
        texte = str(max(1, round(float(v)))) if isinstance(noeud.value, int) else repr(round(float(v), 4))
        changes.append((noeud.lineno - 1, noeud.col_offset, noeud.end_col_offset, texte.encode()))
    for i, debut, fin, texte in sorted(changes, reverse=True):   # de droite à gauche : les colonnes restent justes
        lignes[i] = lignes[i][:debut] + texte + lignes[i][fin:]
    return "\n".join(ligne.decode("utf-8") for ligne in lignes)


def executer_script(code: str, dossier: Path, python: str, delai_s: int = 60) -> Resultat:
    """Contrôle puis exécute dans un sous-processus isolé. Ne lève jamais : l'échec est dans Resultat."""
    refus = verifier_code(code)
    if refus:
        return Resultat(False, erreur="; ".join(refus[:3]))
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    script, runner, sortie = dossier / "script.py", dossier / "atelier_runner.py", dossier / "sortie.stl"
    script.write_text(code, encoding="utf-8")
    shutil.copyfile(_RUNNER, runner)
    shutil.copyfile(_ASSEMBLAGE, dossier / "assemblage.py")
    sortie.unlink(missing_ok=True)
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "TEMP", "TMP") if k in os.environ}  # rien de JARVIS (clés, .env)
    try:
        p = subprocess.run([python, "-I", str(runner), str(script), str(sortie)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=delai_s, cwd=str(dossier), env=env)
    except subprocess.TimeoutExpired:
        return Resultat(False, erreur=f"délai de {delai_s} s dépassé")
    except OSError as e:
        return Resultat(False, erreur=f"python introuvable : {e}")
    if p.returncode != 0:
        derniere = [ligne for ligne in p.stderr.strip().splitlines() if ligne.strip()][-1:] or ["erreur inconnue"]
        return Resultat(False, erreur=derniere[0][:300])
    try:
        stats = json.loads(p.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return Resultat(False, erreur="sortie illisible")
    if not stats.get("ferme") or stats.get("volume", 0) <= 0:
        return Resultat(False, stats=stats, erreur="maillage non fermé ou vide")
    return Resultat(True, sortie, stats)
