"""Recherche dans les documents : dossiers temporaires, faux modèle, rien n'est ouvert sur le PC."""
import asyncio
import threading

import pytest

from module import recherche_documents as rd


@pytest.mark.parametrize("phrase,attendu", [
    ("retrouve la facture du lave-linge", ("retrouve", "la facture du lave-linge", None, None)),
    ("jarvis, cherche le devis toiture sur le disque d", ("retrouve", "le devis toiture", ("disque", "d"), None)),
    ("trouve photos de vacances dans mes documents", ("retrouve", "photos de vacances", None, None)),
    ("cherche la recette dans le dossier cuisine", ("retrouve", "la recette", ("dossier", "cuisine"), None)),
    ("que dit mon contrat sur le preavis ?", ("dit", "mon contrat", None, "le preavis")),
])
def test_phrases_reconnues(phrase, attendu):
    d = rd.analyser(phrase)
    assert (d.genre, d.quoi, d.lieu, d.sujet) == attendu


@pytest.mark.parametrize("phrase", ["cherche la meteo sur internet", "trouve-moi un parking a Lyon", "que dit la meteo sur demain", "retrouve mon telephone",
                                    "cherche un avis sur ce restaurant", "cherche le bulletin meteo", "cherche le fichier setup.exe"])
def test_autres_phrases_ignorees(phrase):
    assert rd.analyser(rd.norm(phrase)) is None


def creer(dossier, nom, texte):
    f = dossier / nom
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texte, encoding="utf-8")
    return f


def test_le_contenu_et_les_synonymes_trouvent_le_bon_document(tmp_path):
    bonne = creer(tmp_path, "scan001.txt", "FACTURE Darty : machine à laver Bosch, 429 euros")
    creer(tmp_path, "facture_edf.txt", "facture electricite")
    creer(tmp_path, "AppData/lave-linge.txt", "facture lave-linge")
    trouves = rd.chercher([str(tmp_path)], "la facture du lave-linge", ["machine à laver"], str(tmp_path / "cache.db"))
    assert [t.chemin for t in trouves] == [str(bonne)]


def test_secrets_jamais_lus_ni_mis_en_cache(tmp_path):
    creer(tmp_path, "mots de passe.txt", "netflix lapin")
    creer(tmp_path, ".env", "netflix=lapin")
    creer(tmp_path, "notes.txt", "netflix IBAN FR76 3000 6000 0112 3456 7890 189")
    cache = str(tmp_path / "cache.db")
    trouves = rd.chercher([str(tmp_path)], "netflix", [], cache)
    assert [t.nom for t in trouves] == ["notes.txt"] and "3000 6000" not in trouves[0].texte
    assert b"lapin" not in open(cache, "rb").read()


def test_cache_relu_et_arret(tmp_path, monkeypatch):
    creer(tmp_path, "a.txt", "toiture")
    cache = str(tmp_path / "cache.db")
    assert rd.chercher([str(tmp_path)], "toiture", [], cache)
    monkeypatch.setattr(rd, "extraire", lambda chemin: pytest.fail("fichier relu"))
    assert rd.chercher([str(tmp_path)], "toiture", [], cache)
    stop = threading.Event()
    stop.set()
    assert rd.chercher([str(tmp_path)], "toiture", [], cache, stop) == []


def test_word_et_excel_lus(tmp_path):
    docx = pytest.importorskip("docx")
    openpyxl = pytest.importorskip("openpyxl")
    d = docx.Document()
    d.add_paragraph("preavis de trois mois")
    d.save(tmp_path / "c.docx")
    wb = openpyxl.Workbook()
    wb.active["A1"] = "chaudiere"
    wb.save(tmp_path / "s.xlsx")
    assert "trois mois" in rd.extraire(str(tmp_path / "c.docx")) and "chaudiere" in rd.extraire(str(tmp_path / "s.xlsx"))


class Faux:
    def __init__(self, reponses):
        self.reponses, self.prompts, self.dit, self.ouverts = list(reponses), [], [], []

    async def demander(self, prompt):
        self.prompts.append(prompt)
        return self.reponses.pop(0)

    def dire(self, texte):
        self.dit.append(texte)

    def ouvrir(self, chemin):
        self.ouverts.append(chemin)


def test_retrouve_ouvre_et_que_dit_repond(tmp_path):
    f = creer(tmp_path, "contrat.txt", "Contrat de bail. " + "x " * 9000 + "Le préavis est de trois mois.")
    cache = str(tmp_path / "cache.db")
    faux = Faux(['["bail"]'])
    asyncio.run(rd.executer(rd.analyser("retrouve mon contrat dans mes documents"), [str(tmp_path)], faux, cache))
    assert faux.ouverts == [str(f)] and "contrat.txt" in faux.dit[-1]
    faux = Faux(['["preavis"]', "Trois mois."])
    asyncio.run(rd.executer(rd.analyser("que dit mon contrat sur le preavis"), [str(tmp_path)], faux, cache))
    assert "trois mois" in faux.prompts[1] and faux.ouverts == [] and "Trois mois." in faux.dit[-1] and "contrat.txt" in faux.dit[-1]


def test_sans_recherche_les_commandes_ne_sont_pas_avalees():
    from plugins import recherche_documents_resolver as r
    assert asyncio.run(r.resoudre_documents("arrête la recherche")) is None
    assert asyncio.run(r.resoudre_documents("ouvre le deuxième")) is None
