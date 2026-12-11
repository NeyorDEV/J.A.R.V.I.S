"""Cohérence de la chaîne de resolvers (core/traitement._ORDRE_RESOLVEURS) : la faute classique est d'ajouter un resolver
et d'oublier de le placer, ou de le placer mais pas dans `_PLUGINS`. Lecture du code source : aucun module lourd importé."""
import os
import re

import pytest

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PLUGINS = os.path.join(RACINE, "backend", "plugins")


def _lire(chemin):
    with open(chemin, encoding="utf-8") as f:
        return f.read()


def _liste_python(source, nom):
    """Éléments entre guillemets de `nom = [ ... ]` (commentaires # retirés ligne par ligne)."""
    corps = re.search(rf"^{nom} *= *\[(.*?)^\]", source, re.S | re.M).group(1)
    corps = "\n".join(re.sub(r"\s#.*$", "", ligne) for ligne in corps.split("\n"))
    return re.findall(r'"([\w.]+)"|(None)', corps)


@pytest.fixture(scope="module")
def traitement_src():
    return _lire(os.path.join(RACINE, "backend", "core", "traitement.py"))


@pytest.fixture(scope="module")
def ordre(traitement_src):
    return [n or None for n, none in _liste_python(traitement_src, "_ORDRE_RESOLVEURS")]


@pytest.fixture(scope="module")
def declares():
    """Nom -> fichier, pour chaque `builtins.resoudre_xxx = ...` des plugins."""
    trouves = {}
    for f in sorted(os.listdir(PLUGINS)):
        if f.endswith(".py"):
            for nom in re.findall(r"builtins\.(resoudre_\w+) *=", _lire(os.path.join(PLUGINS, f))):
                trouves[nom] = f
    return trouves


def test_aucun_doublon_et_un_seul_emplacement_a_chaud(ordre):
    noms = [n for n in ordre if n]
    assert len(noms) == len(set(noms)), sorted({n for n in noms if noms.count(n) > 1})
    assert ordre.count(None) == 1


def test_chaque_resolver_declare_est_dans_la_chaine(ordre, declares, traitement_src):
    hors_chaine = set(re.findall(r'"(\w+)"', re.search(r"_HORS_CHAINE = \{(.*?)\}", traitement_src, re.S).group(1)))
    oublies = sorted(n for n in declares if n not in ordre and n not in hors_chaine)
    assert not oublies, f"déclarés mais jamais essayés : {oublies}"


def test_chaque_resolver_de_la_chaine_est_defini(ordre, declares):
    internes = {"commandes_locales", "traiter_infos_systeme", "resoudre_commandes_systeme", "resoudre_temps_localement", "traiter_conversion_locale", "traiter_traduction_locale",
                "traiter_question_francais", "traiter_extras_locaux", "traiter_globe_local", "resoudre_listes_locales", "resoudre_apps_localement", "resoudre_memoire_locale",
                "resoudre_tv_localement", "resoudre_uninstaller_localement", "resoudre_images_locales", "resoudre_steam_jeux"}
    sources = "\n".join(_lire(os.path.join(PLUGINS, f)) for f in os.listdir(PLUGINS) if f.endswith(".py"))
    manquants = sorted(n for n in ordre if n and n not in declares and n not in internes
                       and not re.search(rf"builtins\.{n}\b|def {n}\b|\b{n} *=", sources))
    assert not manquants, f"dans la chaîne mais définis nulle part : {manquants}"


def test_les_interdits_a_l_invite_sont_dans_la_chaine(ordre, traitement_src):
    corps = re.search(r"_INTERDITS_INVITE = \{(.*?)^\}", traitement_src, re.S | re.M).group(1)
    interdits = set(re.findall(r'"(\w+)"', re.sub(r"#.*", "", corps)))
    assert not (interdits - set(ordre)), sorted(interdits - set(ordre))


def test_les_plugins_declares_sont_charges():
    source = _lire(os.path.join(RACINE, "backend", "core", "chargement_plugins.py"))
    charges = {m.split(".")[-1] for m, _ in _liste_python(source, "_PLUGINS") if m}
    fichiers = {f[:-3] for f in os.listdir(PLUGINS) if f.endswith("_resolver.py")}
    # competence_*.py et les plugins créés en cours de route sont chargés à chaud, pas listés
    assert not (fichiers - charges), f"fichiers *_resolver.py absents de _PLUGINS : {sorted(fichiers - charges)}"
