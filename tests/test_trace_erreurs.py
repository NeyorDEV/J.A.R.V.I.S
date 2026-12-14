"""Plus d'erreur avalée sans trace : `except Exception: pass` est remplacé par core.trace_erreurs.noter (une ligne au premier échec, puis une sur 100)."""
import ast
import os

import pytest

from core import trace_erreurs

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
# écrivent la trace elle-même : les tracer ferait une boucle
EXCLUS = {"console_ui.py", "audit_log.py", "trace_erreurs.py"}


@pytest.fixture(autouse=True)
def _compteurs_vides():
    trace_erreurs._compteurs.clear()
    yield
    trace_erreurs._compteurs.clear()


def test_premiere_erreur_notee_puis_une_sur_cent(capsys):
    ecrites = [trace_erreurs.noter("module.py:12", ValueError("boom")) for _ in range(250)]
    assert [i for i, e in enumerate(ecrites, 1) if e] == [1, 100, 200]
    sortie = capsys.readouterr().out
    assert sortie.splitlines()[0] == "[IGNORÉ] module.py:12 : ValueError : boom"
    assert "(x100)" in sortie and "(x200)" in sortie


def test_chaque_endroit_a_son_compteur(capsys):
    assert trace_erreurs.noter("a.py:1", KeyError("x")) and trace_erreurs.noter("b.py:2", None)
    assert "erreur ignorée" in capsys.readouterr().out


def test_noter_ne_leve_jamais(monkeypatch):
    def casse(*a, **k):
        raise OSError("console fermée")
    monkeypatch.setattr("builtins.print", casse)
    assert trace_erreurs.noter("a.py:1", ValueError("x")) is False


def _handlers_muets():
    trouves = []
    for base, dossiers, noms in os.walk(RACINE):
        dossiers[:] = [d for d in dossiers if d not in {"sandbox", "__pycache__", "voiceprints"}]
        for f in noms:
            if not f.endswith(".py") or f in EXCLUS or f.startswith("competence_"):
                continue
            chemin = os.path.join(base, f)
            try:
                with open(chemin, encoding="utf-8") as fh:
                    arbre = ast.parse(fh.read())
            except (SyntaxError, UnicodeDecodeError):
                continue
            for h in ast.walk(arbre):
                if isinstance(h, ast.ExceptHandler) and len(h.body) == 1 and isinstance(h.body[0], ast.Pass):
                    t = h.type
                    noms_t = [t] if not isinstance(t, ast.Tuple) else list(t.elts)
                    if t is None or any(isinstance(n, ast.Name) and n.id in ("Exception", "BaseException") for n in noms_t):
                        trouves.append(f"{os.path.relpath(chemin, RACINE)}:{h.lineno}")
    return trouves


def test_aucun_nouvel_except_large_muet():
    """Un `except Exception: pass` neuf échoue ici : appeler core.trace_erreurs.noter(lieu, erreur), ou nommer l'exception attendue (OSError, ImportError…)."""
    assert _handlers_muets() == []
