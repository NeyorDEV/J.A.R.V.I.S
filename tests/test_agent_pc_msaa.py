"""Lecture de secours (MSAA) : Opera refuse UI Automation. Les contrôles ont la même forme que ceux d'uiautomation."""
import pytest

from module import agent_pc_msaa as M


class Acc:
    def __init__(self, nom="", role=0, etat=0, valeur="", enfants=(), accepte_valeur=True):
        self.nom, self.role, self.etat, self.valeur, self.enfants, self.accepte = nom, role, etat, valeur, list(enfants), accepte_valeur
        self.fait = []

    def accName(self, i):
        return self.nom

    def accRole(self, i):
        return self.role

    def accState(self, i):
        return self.etat

    def accLocation(self, i):
        return (10, 20, 100, 30)

    def accValue(self, i):
        return self.valeur

    def accDoDefaultAction(self, i):
        self.fait.append("clic")

    def _set__accValue(self, i, v):
        if self.accepte:
            self.valeur = v


def test_parcours_roles_ordre_et_hors_ecran():
    page = Acc(enfants=[Acc("Nom", 42), Acc("Mot de passe", 42, etat=0x20000000), Acc("caché", 43, etat=0x10000), Acc("Envoyer", 43)])
    c = list(M.parcourir(page, enfants=lambda a: a.enfants))
    assert [(x.Name, x.ControlTypeName) for x in c if x.ControlTypeName and not x.IsOffscreen] == [("Nom", "EditControl"), ("Mot de passe", "EditControl"), ("Envoyer", "ButtonControl")]
    assert [x.IsPassword for x in c if x.Name == "Mot de passe"] == [True]
    r = c[1].BoundingRectangle
    assert (r.left, r.top, r.width(), r.height()) == (10, 20, 100, 30)


def test_saisie_et_clic():
    champ = M.Controle(Acc("Nom", 42), 42, "Nom")
    champ.GetValuePattern().SetValue("Neyor")
    assert champ.GetValuePattern().Value == "Neyor"
    bouton = Acc("Envoyer", 43)
    M.Controle(bouton, 43, "Envoyer").GetInvokePattern().Invoke()
    assert bouton.fait == ["clic"]


def test_valeur_ignoree_par_la_page_signalee_pour_taper_au_clavier():
    with pytest.raises(ValueError):
        M.Controle(Acc("Nom", 42, accepte_valeur=False), 42, "Nom").GetValuePattern().SetValue("Neyor")
