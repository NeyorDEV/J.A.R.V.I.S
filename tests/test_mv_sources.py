"""Mémoire vivante, lot 2 : sources qui alimentent la file (interrupteur par source, filtre des mails, textes de journal / agenda / réunion)."""
import json
from datetime import datetime

import pytest

from module import mv_extraction, mv_sources
from module.mv_base import Base


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    chemin = tmp_path / "jarvis_config.json"
    monkeypatch.setattr(mv_sources, "_config_path", lambda: str(chemin))
    mv_sources._cache.clear()
    return chemin


@pytest.fixture
def travailleur(tmp_path, monkeypatch):
    t = mv_extraction.Travailleur(Base(str(tmp_path / "mv.db")), appeler=None, etat_cout=lambda: {"jour_eur": 0, "plafond_eur": 5})
    monkeypatch.setattr(mv_extraction, "travailleur", t)
    return t


def test_tout_actif_par_defaut(cfg):
    assert all(mv_sources.actives().values()) and set(mv_sources.actives()) == set(mv_sources.SOURCES)


def test_regler_une_source_la_coupe_et_persiste(cfg):
    mv_sources.regler("mails", False)
    assert mv_sources.active("mails") is False and mv_sources.active("agenda") is True
    assert json.loads(cfg.read_text(encoding="utf-8"))["memoire_sources"]["mails"] is False


def test_source_inconnue_refusee(cfg):
    with pytest.raises(ValueError):
        mv_sources.regler("nimporte", True)


def test_alimenter_met_en_file_avec_la_source(cfg, travailleur):
    assert mv_sources.alimenter("reunion", "Résumé : on garde Lyon") is True
    assert travailleur.base.prochains(5)[0]["source"] == "reunion"


def test_alimenter_source_coupee_ne_met_rien(cfg, travailleur):
    mv_sources.regler("reunion", False)
    assert mv_sources.alimenter("reunion", "Résumé : x") is False
    assert travailleur.base.prochains(5) == []


def test_alimenter_sans_travailleur_ne_leve_pas(cfg, monkeypatch):
    monkeypatch.setattr(mv_extraction, "travailleur", None)
    assert mv_sources.alimenter("reunion", "x") is False


def test_alimenter_texte_vide_ou_trop_long(cfg, travailleur):
    assert mv_sources.alimenter("reunion", "   ") is False
    mv_sources.alimenter("reunion", "a" * 9000)
    assert len(travailleur.base.prochains(1)[0]["texte"]) <= mv_sources.MAX_CARACTERES


def test_conversation_coupee_coupe_aussi_les_faits_dits(cfg, travailleur):
    mv_sources.regler("conversation", False)
    travailleur.enfiler_echange("salut", "bonjour")
    travailleur.enfiler_fait("couleur", "bleu")
    assert travailleur.base.prochains(5) == []


def test_reprise_n_est_pas_une_source_coupable(cfg, travailleur):
    travailleur.enfiler("un vieux souvenir", "reprise")
    assert len(travailleur.base.prochains(5)) == 1


@pytest.mark.parametrize("de,sujet,extrait", [
    ("Boutique <noreply@boutique.fr>", "Nos offres", "-20 %"),
    ("Le Journal <newsletter@journal.fr>", "Édition du soir", "..."),
    ("Banque <info@banque.fr>", "Votre code de vérification", "Votre code est 482913"),
    ("Service <aide@service.fr>", "Connexion", "Code de sécurité : 4829"),
])
def test_mails_ignores(de, sujet, extrait):
    assert mv_sources.mail_utile(de, sujet, extrait) is None


def test_mail_avec_desabonnement_ignore():
    assert mv_sources.mail_utile("Anne <anne@x.fr>", "Salut", "coucou", {"list-unsubscribe": "<mailto:x>"}) is None


def test_mail_utile_garde_l_essentiel_sans_le_corps():
    t = mv_sources.mail_utile("Clara Martin <clara@x.fr>", "Cortex jeudi", "On se voit jeudi pour le cortex. " + "bla " * 200, recu=datetime(2026, 12, 1, 9, 30))
    assert "Clara Martin" in t and "Cortex jeudi" in t and "01/12/2026" in t and len(t) < 400


def test_texte_agenda():
    t = mv_sources.texte_agenda("Dentiste", datetime(2026, 12, 3, 14, 30), "Lyon")
    assert "Dentiste" in t and "03/12/2026" in t and "14 h 30" in t and "Lyon" in t


def test_texte_reunion():
    cr = {"resume": "On garde Lyon.", "decisions": ["Choisir Lyon"], "actions": [{"qui": "Clara", "quoi": "réserver", "echeance": "vendredi"}]}
    t = mv_sources.texte_reunion("Point cortex", cr)
    assert "Point cortex" in t and "Choisir Lyon" in t and "Clara : réserver (vendredi)" in t


def test_texte_journal_resume_les_commandes():
    ev = [{"ts": "2026-11-30 09:00:00", "event": "commande", "texte": "ouvre spotify", "resolveur": "x"},
          {"ts": "2026-11-30 09:05:00", "event": "appareil_refuse"}]
    t = mv_sources.texte_journal(ev, "30/11/2026")
    assert "30/11/2026" in t and "ouvre spotify" in t and "appareil_refuse" not in t
    assert mv_sources.texte_journal([], "30/11/2026") == ""


def test_texte_habitudes():
    t = mv_sources.texte_habitudes([{"commande": "mets de la musique", "heure": "08:00", "vus": 5, "total": 7}])
    assert "mets de la musique" in t and "8 h" in t
    assert mv_sources.texte_habitudes([]) == ""
