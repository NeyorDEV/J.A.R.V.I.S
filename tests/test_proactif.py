"""Cartes proactives, veille, présence, notification : effets faux, aucun réseau."""
import json
from datetime import datetime

import pytest

from core import notifier, presence
from module.proactif import Moteur


class Faux:
    def __init__(self, tmp_path, heure=10):
        self.vues, self.absent, self.t = [], 0.0, datetime(2026, 12, 16, heure)
        self.m = Moteur(lambda c, r: self.vues.append(c), str(tmp_path / "p.json"), lambda: self.absent, horloge=lambda: self.t)


def test_une_seule_fois(tmp_path):
    f = Faux(tmp_path)
    assert f.m.proposer("colis", "a", "Colis", "arrivé", "mes colis")
    assert not f.m.proposer("colis", "a", "Colis", "arrivé")
    assert len(f.vues) == 1 and f.m.repondre(None, True) == "mes colis" and not f.m.en_attente()


def test_refus_repetes_font_taire_le_genre_et_reactivation(tmp_path):
    f = Faux(tmp_path)
    for i in range(3):
        assert f.m.proposer("veille", str(i), "t", "x", "a")
        f.m.repondre(None, False)
    assert not f.m.proposer("veille", "9", "t", "x")
    assert f.m.proposer("colis", "c", "t", "x")
    f.m.reactiver()
    assert f.m.proposer("veille", "10", "t", "x")


def test_retenue_si_absent_puis_montree(tmp_path):
    f = Faux(tmp_path)
    f.absent = 3600
    f.m.proposer("colis", "a", "t", "x")
    assert not f.vues
    f.absent = 1
    f.m.distribuer()
    assert len(f.vues) == 1


@pytest.mark.parametrize("heure", [23, 3])
def test_heures_calmes(tmp_path, heure):
    f = Faux(tmp_path, heure)
    f.m.proposer("colis", "a", "t", "x")
    assert not f.vues


def test_plafond_par_heure(tmp_path):
    f = Faux(tmp_path)
    for i in range(6):
        f.m.proposer("colis", str(i), "t", "x")
    assert len(f.vues) == 4


def test_veille_annonce_seulement_le_nouveau(tmp_path):
    f = Faux(tmp_path)
    f.m.surveiller("fusée")
    f.m.verifier_sujets(lambda s: ["ancien"])
    assert not f.vues
    f.t = datetime(2026, 12, 17, 10)
    f.m.verifier_sujets(lambda s: ["neuf", "ancien"])
    assert [c["texte"] for c in f.vues] == ["neuf"]
    assert json.loads((tmp_path / "p.json").read_text(encoding="utf-8"))["sujets"]["fusée"]["titres"] == ["neuf", "ancien"]
    assert f.m.oublier_sujet("fus") == "fusée"


def test_presence_reelle():
    assert presence.inactif_depuis() >= 0


def test_notification(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    assert notifier.pousser("x") is False
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    vues = []

    class R:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    assert notifier.pousser("code 482913", lambda req, timeout: vues.append(req) or R())
    assert b"482913" not in vues[0].data
