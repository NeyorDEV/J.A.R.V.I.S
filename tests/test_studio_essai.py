"""Studio : essai d'un site dans un vrai navigateur (Chromium sans fenêtre, sur 127.0.0.1), outil essai_site, contrôles statiques de poids et de référencement, recompression des images."""
import asyncio
import base64
import io
import os
import shutil

import pytest

from module.studio_apercu import ServeurStatique
from module.studio_essai import essayer_site
from module.studio_outils import OutilsDev
from module.studio_projets import Projets
from module.studio_site import verifier_site
from studio_faux import DESIGN_MD, ecrire_site_complet

GIT = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _chromium_ok():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch(headless=True).close()
        return True
    except Exception:  # noqa: BLE001
        return False


CHROMIUM = pytest.mark.skipif(not _chromium_ok(), reason="Chromium indisponible")

BON = ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Bon</title><meta name="viewport" content="width=device-width"><style>'
       'body{margin:0;font:18px sans-serif;color:#111;background:#fff}a:focus{outline:2px solid #00f}.burger{display:none}'
       '@media (max-width:600px){nav a{display:none}.burger{display:block}nav.ouvert a{display:block}}</style></head>'
       '<body><nav><button class="burger" aria-expanded="false" onclick="this.parentNode.classList.toggle(\'ouvert\');this.setAttribute(\'aria-expanded\',\'true\')">Menu</button>'
       '<a href="index.html">Accueil</a><a href="autre.html">Autre</a></nav><h1>Bonjour</h1><form><input required aria-label="Nom"></form></body></html>')
MAUVAIS = ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Mauvais</title><meta name="viewport" content="width=device-width"><style>'
           'body{margin:0;background:#fff}p{color:#ccc}a:focus{outline:none}.large{width:2000px;height:10px;background:red}nav a{display:none}</style>'
           '<script>nonExistante()</script></head><body><nav><a href="autre.html">Autre</a></nav><p>Texte pâle illisible</p><img src="manquante.png" alt="x">'
           '<div class="large"></div><form><input aria-label="Nom"></form><a href="cassé.html">Lien</a></body></html>')


def _servir(tmp_path, html):
    (tmp_path / "index.html").write_text(html, encoding="utf-8")
    (tmp_path / "autre.html").write_text("<!doctype html><html lang='fr'><title>x</title><h1>Autre</h1>", encoding="utf-8")
    s = ServeurStatique(str(tmp_path))
    s.demarrer()
    return s


@CHROMIUM
def test_essai_reel_site_propre(tmp_path):
    s = _servir(tmp_path, BON)
    try:
        assert essayer_site(s.url) == []
    finally:
        s.arreter()


@CHROMIUM
def test_essai_reel_trouve_les_defauts(tmp_path):
    s = _servir(tmp_path, MAUVAIS)
    try:
        p = " | ".join(essayer_site(s.url))
    finally:
        s.arreter()
    for attendu in ("exception JavaScript", "défilement horizontal", "image cassée", "contraste", "focus clavier invisible", "navigation invisible et aucun bouton de menu",
                    "formulaire sans champ obligatoire", "réponse 404"):
        assert attendu in p, attendu


def test_essai_refuse_une_adresse_non_locale():
    with pytest.raises(ValueError):
        essayer_site("http://exemple.org/")


# ── outil essai_site ─────────────────────────────────────────────────────────────────────────────────
def _outils(tmp_path, essayeur=None):
    async def confirmer(q):
        return True
    P = Projets(str(tmp_path / "sb"))
    n = P.creer("t")
    ecrire_site_complet(P.dossier(n))
    return OutilsDev(P, n, confirmer, lambda ev, **d: None, essayeur=essayeur), P, n


def run(o, outil, **a):
    return asyncio.run(o.executer(outil, a))


@GIT
def test_essai_site_propre_debloque_terminer(tmp_path):
    o, *_ = _outils(tmp_path, essayeur=lambda url: [])
    assert "essai navigateur" in o.refus_de_terminer()
    try:
        assert run(o, "essai_site").startswith("Essai navigateur propre")
        assert o.refus_de_terminer() is None
    finally:
        o.arreter_apercu_sync()


@GIT
def test_essai_site_avec_problemes_bloque_et_modifier_invalide(tmp_path):
    o, *_ = _outils(tmp_path, essayeur=lambda url: ["[390 px] navigation invisible et aucun bouton de menu"])
    try:
        r = run(o, "essai_site")
        assert "1 problème(s)" in r and "bouton de menu" in r and "essai navigateur" in o.refus_de_terminer()
        o._essayeur = lambda url: []
        run(o, "essai_site")
        assert o.refus_de_terminer() is None
        run(o, "ecrire", chemin="css.txt", texte="x")
        assert "essai navigateur" in o.refus_de_terminer()   # toute modification invalide l'essai
    finally:
        o.arreter_apercu_sync()


@GIT
def test_navigateur_indisponible_ne_bloque_pas_et_le_dit(tmp_path):
    def casse(url):
        raise RuntimeError("pas de chromium")
    o, *_ = _outils(tmp_path, essayeur=casse)
    try:
        assert run(o, "essai_site").startswith("Impossible")
        assert o.refus_de_terminer() is None
        assert "Essai navigateur : indisponible (non vérifié)" in o.bilan()
    finally:
        o.arreter_apercu_sync()


@GIT
def test_essai_sans_index(tmp_path):
    o, P, n = _outils(tmp_path)
    os.remove(os.path.join(P.dossier(n), "index.html"))
    assert run(o, "essai_site").startswith("Aucun index.html")


@GIT
def test_le_bilan_renvoie_aux_hypotheses(tmp_path):
    o, *_ = _outils(tmp_path)
    assert "Hypothèses et contenus à fournir" in o.bilan() and "DESIGN.md" in o.bilan()


# ── contrôles statiques : poids, partage, référencement, hypothèses ──────────────────────────────────
def _site(tmp_path):
    d = str(tmp_path / "s")
    os.makedirs(d)
    ecrire_site_complet(d)
    return d


def test_site_complet_de_reference_est_propre(tmp_path):
    assert verifier_site(_site(tmp_path)) == []


def test_open_graph_sitemap_robots_exiges(tmp_path):
    d = _site(tmp_path)
    os.remove(os.path.join(d, "sitemap.xml"))
    os.remove(os.path.join(d, "robots.txt"))
    html = open(os.path.join(d, "index.html"), encoding="utf-8").read().replace('<meta property="og:title" content="Club"><meta property="og:description" content="Club">', "")
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(html)
    p = " | ".join(verifier_site(d))
    assert "Open Graph" in p and "sitemap.xml absent" in p and "robots.txt absent" in p


def test_image_trop_lourde_et_chargement_differe(tmp_path):
    d = _site(tmp_path)
    open(os.path.join(d, "gros.jpg"), "wb").write(b"\xff\xd8\xff" + b"0" * 600_000)
    html = open(os.path.join(d, "index.html"), encoding="utf-8").read().replace("</body>", "".join(f'<img src="gros.jpg" alt="{i}">' for i in range(4)) + "</body>")
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(html)
    p = " | ".join(verifier_site(d))
    assert "gros.jpg : image trop lourde (585 Ko" in p and 'sans loading="lazy"' in p
    html = html.replace('<img src="gros.jpg"', '<img loading="lazy" src="gros.jpg"')
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(html)
    assert 'sans loading="lazy"' not in " | ".join(verifier_site(d))


def test_hypotheses_exigees_dans_design(tmp_path):
    d = _site(tmp_path)
    open(os.path.join(d, "DESIGN.md"), "w", encoding="utf-8").write(DESIGN_MD.split("## Hypothèses")[0])
    assert any("il manque hypothèses" in x for x in verifier_site(d))


# ── images recompressées ─────────────────────────────────────────────────────────────────────────────
def _png_lourd():
    pytest.importorskip("PIL")
    from PIL import Image
    img = Image.effect_noise((3000, 2000), 90).convert("RGB")
    sortie = io.BytesIO()
    img.save(sortie, "PNG")
    return sortie.getvalue()


@GIT
def test_generer_image_redimensionne_et_recompresse(tmp_path):
    pytest.importorskip("PIL")
    from PIL import Image
    brut = _png_lourd()
    uri = "data:image/png;base64," + base64.b64encode(brut).decode()

    async def confirmer(q):
        return True
    P = Projets(str(tmp_path / "sb"))
    n = P.creer("t")
    o = OutilsDev(P, n, confirmer, lambda ev, **d: None, generateur=lambda prompt: uri)
    assert run(o, "generer_image", prompt="a cozy reading room", chemin="assets/h.jpg").startswith("Image écrite")
    chemin = os.path.join(P.dossier(n), "assets", "h.jpg")
    img = Image.open(chemin)
    assert max(img.size) == 1600 and img.format == "JPEG" and os.path.getsize(chemin) < len(brut)
