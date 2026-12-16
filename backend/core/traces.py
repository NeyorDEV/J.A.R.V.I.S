"""Traces des réponses : qui a répondu, en combien de temps, avec succès ou non. data/traces.jsonl (ni texte ni contenu)."""
import json
import os
import time

from core.trace_erreurs import noter

FICHIER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "traces.jsonl")
TAILLE_MAX = 2_000_000


def tracer(outil: str, duree_s: float, ok: bool = True) -> None:
    try:
        os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
        if os.path.exists(FICHIER) and os.path.getsize(FICHIER) > TAILLE_MAX:
            os.replace(FICHIER, FICHIER + ".1")
        with open(FICHIER, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": round(time.time()), "outil": outil, "s": round(duree_s, 3), "ok": ok}) + "\n")
    except OSError as e:
        noter("core/traces.py:tracer", e)


def bilan(depuis_s: float = 7 * 86400) -> dict:
    """{outil: (appels, durée moyenne, échecs)} sur la période."""
    seuil, total = time.time() - depuis_s, {}
    try:
        with open(FICHIER, encoding="utf-8") as f:
            for ligne in f:
                try:
                    e = json.loads(ligne)
                except ValueError:
                    continue
                if e["ts"] >= seuil:
                    n, s, k = total.get(e["outil"], (0, 0.0, 0))
                    total[e["outil"]] = (n + 1, s + e["s"], k + (not e["ok"]))
    except OSError:
        return {}
    return {o: (n, s / n, k) for o, (n, s, k) in total.items()}


def resume_parle() -> str:
    b = bilan()
    if not b:
        return "Aucune mesure pour l'instant."
    lents = sorted(b.items(), key=lambda kv: -kv[1][1])[:3]
    echecs = sum(k for _, _, k in b.values())
    return (f"Sur sept jours : {sum(n for n, _, _ in b.values())} réponses, {echecs} en erreur. Les plus lentes : "
            + ", ".join(f"{o.replace('resoudre_', '')} {d:.1f} seconde{'s' if d >= 2 else ''}" for o, (_, d, _) in lents) + ".")
