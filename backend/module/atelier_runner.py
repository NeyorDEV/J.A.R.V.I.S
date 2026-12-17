"""atelier_runner.py — lancé DANS le sous-processus isolé (python -I) par atelier_script.executer_script.
N'importe rien de JARVIS : seulement la bibliothèque standard, puis le script du modèle.
Usage : python -I atelier_runner.py script.py sortie.stl  ->  dernière ligne de stdout = JSON des mesures."""
import importlib.util
import json
import os
import sys

MAX_FACES = 2_000_000


MEMOIRE_MAX = 2 * 1024 ** 3   # octets : au-delà, le script reçoit MemoryError au lieu de geler le PC


def plafonner_memoire() -> None:
    """Windows : le processus se place dans un « job » à mémoire plafonnée (la bibliothèque standard suffit)."""
    if os.name != "nt":
        return   # shortcut: pas de plafond hors Windows, JARVIS n'y tourne pas
    import ctypes
    from ctypes import wintypes as w

    class Base(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t),
                    ("e", w.DWORD), ("f", ctypes.c_size_t), ("g", w.DWORD), ("h", w.DWORD)]

    class Etendue(ctypes.Structure):
        _fields_ = [("base", Base), ("io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t), ("i", ctypes.c_size_t),
                    ("j", ctypes.c_size_t), ("k", ctypes.c_size_t)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = w.HANDLE
    k32.GetCurrentProcess.restype = w.HANDLE
    k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    info = Etendue()
    info.base.LimitFlags = 0x100   # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    info.ProcessMemoryLimit = MEMOIRE_MAX
    job = k32.CreateJobObjectW(None, None)
    if not (job and k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            and k32.AssignProcessToJobObject(job, k32.GetCurrentProcess())):
        raise OSError(f"plafond mémoire impossible ({ctypes.get_last_error()})")


SURPLOMB = 0.7071   # cos 45° : au-delà, l'impression FDM a besoin de supports
# direction « vers le haut » essayée -> façon de poser la pièce
ORIENTATIONS = [((0, 0, 1), "telle quelle"), ((0, 0, -1), "retournée tête en bas"), ((1, 0, 0), "couchée sur le côté (axe X en haut)"),
                ((-1, 0, 0), "couchée sur le côté (axe X en bas)"), ((0, 1, 0), "couchée sur le côté (axe Y en haut)"), ((0, -1, 0), "couchée sur le côté (axe Y en bas)")]


def surplombs(maillage) -> dict:
    """Part de la surface qui surplombe (> 45°) selon l'orientation ; la face posée sur le plateau n'en est pas un."""
    import numpy as np
    n, aire, centres = maillage.face_normals, maillage.area_faces, maillage.triangles_center
    total = float(aire.sum()) or 1.0
    resultats = []
    for haut, nom in ORIENTATIONS:
        h = np.array(haut, dtype=float)
        hauteur = centres @ h
        pose = hauteur < hauteur.min() + 0.05
        pct = float(aire[(n @ h < -SURPLOMB) & ~pose].sum()) / total * 100
        resultats.append((round(pct, 1), nom))
    return {"surplomb_pct": resultats[0][0], "meilleure_pct": min(resultats)[0], "meilleure": min(resultats)[1]}


def main(script: str, sortie: str) -> None:
    plafonner_memoire()
    sys.path.insert(0, os.path.dirname(os.path.abspath(script)))   # -I retire le dossier du script : assemblage.py y est copié
    spec = importlib.util.spec_from_file_location("script_atelier", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    maillage = mod.build()
    if hasattr(maillage, "dump"):  # trimesh.Scene : on fusionne en un seul maillage
        maillage = maillage.dump(concatenate=True)
    if len(maillage.faces) > MAX_FACES:
        raise RuntimeError(f"trop de faces ({len(maillage.faces)})")
    maillage.export(sortie)
    bornes = maillage.bounds
    print(json.dumps({
        "ferme": bool(maillage.is_watertight),
        "volume": round(float(maillage.volume), 3),
        "dims": [round(float(x), 3) for x in (bornes[1] - bornes[0])],
        "pieces": int(len(maillage.split(only_watertight=False))),
        "impression": surplombs(maillage),
    }))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
