"""Banc de routage : ~150 phrases passées dans la vraie chaîne de resolvers (effets neutralisés, copie jetable du backend), comparées à
tools/banc_routage/reference.json : quel resolver répond, quel module du cylindre est annoncé.
Lent (2 minutes) et demande les dépendances de l'appli : lancé seulement avec JARVIS_BANC=1.
Changement voulu (nouveau resolver, phrase ajoutée) : relancer le banc à la main puis remplacer reference.json par sa sortie."""
import json
import os
import subprocess
import sys

import pytest

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOSSIER = os.path.join(RACINE, "tools", "banc_routage")

pytestmark = pytest.mark.skipif(not os.environ.get("JARVIS_BANC"), reason="banc de routage : JARVIS_BANC=1 pour le lancer (2 min)")


def test_le_routage_des_phrases_n_a_pas_change(tmp_path):
    sortie = tmp_path / "sortie.json"
    env = dict(os.environ, BANC_LOCUTEUR="neyor", PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, os.path.join(DOSSIER, "banc_chaine.py"), str(sortie)], env=env, capture_output=True, text=True, timeout=400)
    assert p.returncode == 0, (p.stderr or p.stdout)[-800:]
    obtenu = json.loads(sortie.read_text(encoding="utf-8"))
    with open(os.path.join(DOSSIER, "reference.json"), encoding="utf-8") as f:
        attendu = json.load(f)
    ecarts = [f"{phrase!r} : {attendu[phrase]['resolveur']}/{attendu[phrase]['module']} -> {obtenu.get(phrase, {}).get('resolveur')}/{obtenu.get(phrase, {}).get('module')}"
              for phrase in attendu
              if (obtenu.get(phrase, {}).get("resolveur"), obtenu.get(phrase, {}).get("module")) != (attendu[phrase]["resolveur"], attendu[phrase]["module"])]
    assert not ecarts, "\n".join(ecarts[:15])
    assert set(obtenu) == set(attendu), sorted(set(obtenu) ^ set(attendu))[:10]


def test_les_phrases_de_la_palette_sont_comprises(tmp_path):
    """Chaque phrase d'exemple de la palette de commandes (aide_commandes.ts) passe par la chaîne locale, avec toutes les actions bloquées
    (réseau, processus, clavier, suppressions : voir gardes.py). Le resolver doit être celui de reference_palette.json."""
    sys.path.insert(0, DOSSIER)
    import phrases_palette as pp
    obtenu = pp.passer_le_banc(pp.extraire())
    with open(pp.REFERENCE, encoding="utf-8") as f:
        attendu = json.load(f)
    plantees = [p for p, r in obtenu.items() if (r.get("reponse") or "").startswith("EXCEPTION")]
    assert not plantees, plantees[:10]
    ecarts = [f"{p!r} : {attendu.get(p, 'ABSENTE')} -> {r['resolveur']}" for p, r in obtenu.items() if attendu.get(p, "ABSENTE") != r["resolveur"]]
    assert not ecarts, "\n".join(ecarts[:15]) + "\n(changement voulu : python tools/banc_routage/phrases_palette.py)"
