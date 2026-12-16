"""Notifications Windows, guets, import d'historique, citations vérifiées."""
import json
import zipfile

from core import citations
from module import import_historique, notifications_windows as nw
from module.proactif import Moteur

N = [{"id": 1, "appli": "Discord", "titre": "Paul", "texte": "tu viens ?"}, {"id": 2, "appli": "Courrier", "titre": "EDF", "texte": "facture"}]


def test_resume():
    assert "Paul" in nw.resumer(N, "discord") and "EDF" not in nw.resumer(N, "discord")
    assert nw.resumer([], "") == "Aucune notification." and "Zoé" in nw.resumer(N, "Zoé")


def test_lecture_reelle():
    assert isinstance(nw.lire(), list)


def test_guet_annonce_une_fois(tmp_path):
    vues = []
    m = Moteur(lambda c, r: vues.append(c), str(tmp_path / "p.json"), heures_calmes=(0, 0))
    m.guetter("paul", [])
    m.verifier_guets(N)
    m.verifier_guets(N)
    assert len(vues) == 1 and "tu viens" in vues[0]["texte"] and not m.donnees["guets"]


def test_import_des_deux_formats(tmp_path):
    donnees = [{"title": "a", "mapping": {"1": {"message": {"author": {"role": "user"}, "content": {"parts": ["j'aime le thé"]}}},
                                          "2": {"message": {"author": {"role": "assistant"}, "content": {"parts": ["non"]}}}, "0": {"message": None}}},
               {"name": "b", "chat_messages": [{"sender": "human", "text": "je code"}, {"sender": "assistant", "text": "ok"}]}]
    (tmp_path / "x").mkdir()
    with zipfile.ZipFile(tmp_path / "export.zip", "w") as z:
        z.writestr("conversations.json", json.dumps(donnees))
    chemin = import_historique.trouver(str(tmp_path))
    assert import_historique.phrases(chemin) == ["a : j'aime le thé", "b : je code"]


def test_citation_inventee_retiree():
    pages = ["La fusée a décollé  mardi à 9 h depuis Kourou.", "Rien."]
    texte = "Elle est partie mardi « a décollé mardi à 9 h » [1]. Elle a coûté 3 milliards « un coût de 3 milliards » [2]. Fin [1]."
    propre, bonnes, total = citations.verifier(texte, pages)
    assert (bonnes, total) == (1, 2) and "milliards" not in propre and "Fin [1]." in propre
    assert citations.pour_la_voix(propre) == "Elle est partie mardi. Fin."


def test_whatsapp_prepare_sans_envoyer(monkeypatch):
    import asyncio
    import os

    from plugins import sources_resolver
    ouverts = []
    monkeypatch.setattr(os, "startfile", ouverts.append, raising=False)
    reponse = asyncio.run(sources_resolver.resoudre_sources("réponds à Paul sur WhatsApp : j'arrive & toi ?"))
    assert "Paul" in reponse and ouverts == ["whatsapp://send?text=j%27arrive%20%26%20toi%20%3F"]


def test_enchainements():
    from module import habitudes
    ev = [{"event": "commande", "ts": f"2026-12-{j:02d} 09:00:{s:02d}", "texte": x, "resolveur": "r"} for j in (1, 2, 3) for s, x in ((0, "montre la météo"), (30, "montre le calendrier"))]
    assert habitudes.enchainements(ev) == [("montre la meteo", "montre le calendrier", 3)]


def test_piper(tmp_path, monkeypatch):
    import asyncio
    import subprocess
    import sys

    from core import reglages, voix_piper
    monkeypatch.setattr(reglages, "FICHIER", str(tmp_path / "c.json"))
    assert not voix_piper.disponible()
    (tmp_path / "m.onnx").write_text("m")
    (tmp_path / "c.json").write_text(json.dumps({"piper": {"exe": sys.executable, "modele": str(tmp_path / "m.onnx")}}))
    assert voix_piper.disponible()
    appels = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: appels.append((cmd, kw["input"])))
    assert asyncio.run(voix_piper.synthetiser("bonjour", str(tmp_path / "v"))).endswith(".wav") and appels[0][1] == b"bonjour"
