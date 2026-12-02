"""Studio : un site doit être complet (contrôle statique), images générées dans le projet, jamais d'image vide."""
import asyncio
import base64
import os
import shutil

import pytest

from module.studio_outils import OutilsDev
from module.studio_projets import Projets
from module.studio_site import verifier_site
from studio_faux import DESIGN_MD

PROPRE = ('<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Club</title><meta name="viewport" content="width=device-width">'
          '<meta name="description" content="Le club"><meta property="og:title" content="Club"><meta property="og:description" content="Le club"><link rel="stylesheet" href="css/style.css"><link rel="icon" href="favicon.svg"><script src="js/app.js"></script></head>'
          '<body><h1>Club de lecture</h1><a href="#bas">Bas</a><a href="contact.html">Contact</a><img src="assets/a.jpg" alt="Salle de lecture"><p id="bas">Bienvenue</p><footer><a href="mentions-legales.html">Mentions légales</a></footer></body></html>')


def _site(tmp_path, html=PROPRE, avec_fichiers=True):
    d = tmp_path / "s"
    (d / "css").mkdir(parents=True)
    (d / "js").mkdir()
    (d / "assets").mkdir()
    (d / "index.html").write_text(html, encoding="utf-8")
    if avec_fichiers:
        (d / "css" / "style.css").write_text(":root{--encre:#1b2a41}body{background:url(../assets/a.jpg);transition:opacity .3s}@media (prefers-reduced-motion: reduce){*{transition:none}}", encoding="utf-8")
        (d / "DESIGN.md").write_text(DESIGN_MD, encoding="utf-8")
        (d / "sitemap.xml").write_text("<urlset/>", encoding="utf-8")
        (d / "robots.txt").write_text("Sitemap: sitemap.xml", encoding="utf-8")
        (d / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
        page = PROPRE.replace("Club de lecture", "Mentions légales").replace('<a href="contact.html">Contact</a>', "").replace('<a href="#bas">Bas</a>', "")
        (d / "mentions-legales.html").write_text(page.replace('<footer><a href="mentions-legales.html">Mentions légales</a></footer>', ""), encoding="utf-8")
        (d / "404.html").write_text(page.replace("Mentions légales", "Page introuvable").replace('<footer><a href="mentions-legales.html">Page introuvable</a></footer>', ""), encoding="utf-8")
        (d / "js" / "app.js").write_text("1", encoding="utf-8")
        (d / "assets" / "a.jpg").write_bytes(b"\xff\xd8\xff")
        (d / "contact.html").write_text(html.replace("Club de lecture", "Contact").replace("contact.html", "index.html"), encoding="utf-8")
    return str(d)


def test_site_propre(tmp_path):
    assert verifier_site(_site(tmp_path)) == []


def test_pas_de_html_pas_de_probleme(tmp_path):
    assert verifier_site(str(tmp_path)) == []


@pytest.mark.parametrize("remplace,attendu", [
    ('<img src="assets/a.jpg" alt="Salle de lecture">', "image sans attribut alt" if False else "image vide"),
])
def test_image_vide(tmp_path, remplace, attendu):
    html = PROPRE.replace(remplace, '<img src="" alt="x">')
    assert any("image vide" in p for p in verifier_site(_site(tmp_path, html)))


def test_image_manquante_externe_et_sans_alt(tmp_path):
    p = verifier_site(_site(tmp_path, PROPRE.replace('src="assets/a.jpg" alt="Salle de lecture"', 'src="assets/absente.jpg"')))
    assert any("introuvable" in x for x in p) and any("sans attribut alt" in x for x in p)
    p = verifier_site(_site(tmp_path / "b", PROPRE.replace("assets/a.jpg", "https://placehold.co/600x400")))
    assert any("externe" in x for x in p)


def test_liens_morts_ancres_et_pages(tmp_path):
    html = PROPRE.replace('<a href="#bas">Bas</a>', '<a href="#">Mort</a><a href="#nulle-part">Ancre</a><a href="">Vide</a><a href="inexistante.html">Page</a>')
    p = verifier_site(_site(tmp_path, html))
    assert sum("lien mort" in x for x in p) == 2 and any("#nulle-part" in x for x in p) and any("inexistante.html" in x for x in p)


def test_texte_de_remplissage(tmp_path):
    for t in ("Lorem ipsum dolor sit amet", "Texte à compléter", "TODO ajouter", "contact@example.com"):
        p = verifier_site(_site(tmp_path / t[:4], PROPRE.replace("Bienvenue", t)))
        assert any("remplissage" in x for x in p), t


def test_placeholder_d_un_champ_de_formulaire_est_permis(tmp_path):
    html = PROPRE.replace("<p id", '<form><input placeholder="Votre nom" aria-label="Nom"><input type="checkbox" aria-label="J accepte"></form><p id')
    d = _site(tmp_path, html)
    open(os.path.join(d, "politique-confidentialite.html"), "w", encoding="utf-8").write(PROPRE.replace("Club de lecture", "Confidentialité"))
    assert not any("remplissage" in x for x in verifier_site(d))


def test_bases_manquantes(tmp_path):
    html = '<html><head></head><body><p>x</p></body></html>'
    p = " | ".join(verifier_site(_site(tmp_path, html)))
    for attendu in ("sans lang", "pas de <title>", "viewport", "meta description", "0 titre(s) <h1>"):
        assert attendu in p


def test_css_et_scripts_manquants(tmp_path):
    d = _site(tmp_path, avec_fichiers=False)
    p = " | ".join(verifier_site(d))
    assert "css/style.css" in p and "js/app.js" in p and "assets/a.jpg" in p


def test_image_de_fond_css_manquante(tmp_path):
    d = _site(tmp_path)
    os.remove(os.path.join(d, "assets", "a.jpg"))
    assert any("introuvable" in x and "../assets/a.jpg" in x for x in verifier_site(d))


# ── outils : generer_image, verifier_site, terminer refusé ───────────────────────────────────────────
pytestmark_git = pytest.mark.skipif(shutil.which("git") is None, reason="git absent")


def _outils(tmp_path, generateur=None):
    async def confirmer(q):
        return True
    P = Projets(str(tmp_path / "sb"))
    n = P.creer("t")
    return OutilsDev(P, n, confirmer, lambda ev, **d: None, generateur=generateur), P, n


def run(o, outil, **a):
    return asyncio.run(o.executer(outil, a))


def _uri(octets=b"\x89PNG\r\n\x1a\nxxxx"):
    return "data:image/png;base64," + base64.b64encode(octets).decode()


@pytestmark_git
def test_generer_image_ecrit_le_fichier(tmp_path):
    o, P, n = _outils(tmp_path, generateur=lambda prompt: _uri())
    assert run(o, "generer_image", prompt="a cozy reading room, warm light", chemin="assets/hero.png").startswith("Image écrite")
    assert open(os.path.join(P.dossier(n), "assets", "hero.png"), "rb").read().startswith(b"\x89PNG")


@pytestmark_git
def test_generer_image_echec_ne_laisse_pas_d_image_vide(tmp_path):
    o, P, n = _outils(tmp_path, generateur=lambda prompt: None)
    r = run(o, "generer_image", prompt="a cozy reading room", chemin="assets/hero.png")
    assert r.startswith("Impossible") and "jamais d'image vide" in r and not os.path.exists(os.path.join(P.dossier(n), "assets", "hero.png"))


@pytestmark_git
@pytest.mark.parametrize("chemin,prompt", [("../x.png", "a cozy reading room"), ("assets/x.exe", "a cozy reading room"), ("assets/x.png", "abc"), ("assets/x.png", "a" * 500)])
def test_generer_image_refus(tmp_path, chemin, prompt):
    o, *_ = _outils(tmp_path, generateur=lambda p: _uri())
    assert run(o, "generer_image", prompt=prompt, chemin=chemin).startswith("Refusé")


@pytestmark_git
def test_generer_image_douze_au_plus_et_donnees_non_image(tmp_path):
    o, *_ = _outils(tmp_path, generateur=lambda p: _uri())
    for i in range(12):
        assert run(o, "generer_image", prompt="a cozy reading room", chemin=f"assets/i{i}.png").startswith("Image écrite")
    assert run(o, "generer_image", prompt="a cozy reading room", chemin="assets/i13.png").startswith("Refusé")
    o2, *_ = _outils(tmp_path / "b", generateur=lambda p: "data:text/html;base64,PGI+")
    assert run(o2, "generer_image", prompt="a cozy reading room", chemin="assets/x.png").startswith("Impossible")


@pytestmark_git
def test_verifier_site_outil_et_terminer_refuse_un_site_inacheve(tmp_path):
    o, P, n = _outils(tmp_path)
    run(o, "ecrire", chemin="index.html", texte='<!doctype html><html lang="fr"><head><title>x</title></head><body><img src=""><p>Lorem ipsum</p></body></html>')
    assert "problème(s) à corriger" in run(o, "verifier_site")
    assert "le site n'est pas fini" in o.refus_de_terminer()
    base = PROPRE.replace('<script src="js/app.js"></script>', "").replace('<a href="contact.html">Contact</a>', "").replace('<img src="assets/a.jpg" alt="Salle de lecture">', "")
    run(o, "ecrire", chemin="index.html", texte=base)
    run(o, "ecrire", chemin="mentions-legales.html", texte=base.replace("Club de lecture", "Mentions légales").replace('<footer><a href="mentions-legales.html">Mentions légales</a></footer>', ""))
    run(o, "ecrire", chemin="404.html", texte=base.replace("Club de lecture", "Page introuvable").replace('<footer><a href="mentions-legales.html">Mentions légales</a></footer>', ""))
    run(o, "ecrire", chemin="css/style.css", texte=":root{--encre:#1b2a41}a{transition:color .2s}@media (prefers-reduced-motion: reduce){a{transition:none}}")
    run(o, "ecrire", chemin="DESIGN.md", texte=DESIGN_MD)
    run(o, "ecrire", chemin="sitemap.xml", texte="<urlset/>")
    run(o, "ecrire", chemin="robots.txt", texte="Sitemap: sitemap.xml")
    run(o, "ecrire", chemin="favicon.svg", texte="<svg xmlns='http://www.w3.org/2000/svg'/>")
    assert "essai navigateur" in o.refus_de_terminer()
    o.essai_ok = True
    assert o.refus_de_terminer() is None


# ── pages légales, animations, consentement ──────────────────────────────────────────────────────────
def _retirer(d, *noms):
    for n in noms:
        os.remove(os.path.join(d, n))


def test_mentions_legales_404_et_favicon_exiges(tmp_path):
    d = _site(tmp_path)
    _retirer(d, "mentions-legales.html", "404.html")
    p = " | ".join(verifier_site(d))
    assert "mentions légales absente" in p and "404.html absente" in p
    d2 = _site(tmp_path / "b")
    for nom in ("index.html", "mentions-legales.html", "404.html", "contact.html"):
        f = os.path.join(d2, nom)
        open(f, "w", encoding="utf-8").write(open(f, encoding="utf-8").read().replace('<link rel="icon" href="favicon.svg">', ""))
    assert any("favicon" in x for x in verifier_site(d2))


def test_lien_vers_les_mentions_legales_dans_index(tmp_path):
    d = _site(tmp_path, PROPRE.replace('<footer><a href="mentions-legales.html">Mentions légales</a></footer>', ""))
    assert any("pas de lien vers les mentions légales" in x for x in verifier_site(d))


def test_animations_et_reduced_motion(tmp_path):
    d = _site(tmp_path)
    css = os.path.join(d, "css", "style.css")
    open(css, "w").write(":root{--a:#111}body{margin:0}")
    assert any("aucune transition ni animation" in x for x in verifier_site(d))
    open(css, "w").write(":root{--a:#111}a{transition:color .2s}")
    assert any("prefers-reduced-motion" in x for x in verifier_site(d))
    open(css, "w").write(":root{--a:#111}@keyframes a{to{opacity:1}}@media (prefers-reduced-motion: reduce){*{animation:none}}")
    assert not any("animation" in x for x in verifier_site(d))


def test_formulaire_exige_politique_et_consentement(tmp_path):
    d = _site(tmp_path, PROPRE.replace("<p id", '<form><input aria-label="Mail"></form><p id'))
    p = " | ".join(verifier_site(d))
    assert "politique de confidentialité" in p and "case de consentement" in p


def test_traceur_sans_bandeau_et_site_de_vente_sans_cgv(tmp_path):
    d = _site(tmp_path, PROPRE.replace('<script src="js/app.js"></script>', '<script src="js/app.js"></script><script src="https://www.googletagmanager.com/gtag/js"></script>'))
    assert any("traceur" in x for x in verifier_site(d))
    d2 = _site(tmp_path / "b", PROPRE.replace("Bienvenue", "Ajouter au panier"))
    assert any("conditions générales de vente" in x for x in verifier_site(d2))
    open(os.path.join(d2, "cgv.html"), "w", encoding="utf-8").write(PROPRE.replace("Club de lecture", "CGV"))
    assert not any("conditions générales de vente" in x for x in verifier_site(d2))


def test_a_renseigner_est_liste_et_ne_bloque_pas(tmp_path):
    from module.studio_site import a_renseigner
    d = _site(tmp_path)
    open(os.path.join(d, "mentions-legales.html"), "a", encoding="utf-8").write("<p>SIRET : [À RENSEIGNER : SIRET]</p>")
    assert a_renseigner(d) == ["mentions-legales.html : SIRET"]
    assert not any("RENSEIGNER" in x or "remplissage" in x for x in verifier_site(d))


@pytestmark_git
def test_le_bilan_dit_ce_que_l_utilisateur_doit_renseigner(tmp_path):
    o, P, n = _outils(tmp_path)
    run(o, "ecrire", chemin="mentions-legales.html", texte="<p>[À RENSEIGNER : SIRET] [À RENSEIGNER : hébergeur]</p>")
    b = o.bilan()
    assert "À renseigner par vous : 2 champ(s)" in b and "SIRET" in b and "pas un avis juridique" in b


@pytestmark_git
def test_terminer_refuse_un_readme_a_completer(tmp_path):
    from module.studio_gabarit import creer_gabarit
    o, P, n = _outils(tmp_path)
    creer_gabarit(P.dossier(n), n, "un outil")
    assert "README" in o.refus_de_terminer()
    run(o, "ecrire", chemin="README.md", texte="# t\n\nCompte les mots.\n")
    assert o.refus_de_terminer() is None


# ── démarche de design : plan écrit, palette déclarée, pas de réglages génériques ─────────────────────
def test_plan_de_design_exige(tmp_path):
    d = _site(tmp_path)
    os.remove(os.path.join(d, "DESIGN.md"))
    assert any("DESIGN.md absent" in x for x in verifier_site(d))
    open(os.path.join(d, "DESIGN.md"), "w", encoding="utf-8").write("# Design\n\n## Couleurs\n- Encre #1b2a41\n")
    p = " | ".join(verifier_site(d))
    assert "il manque typographie, mise en page, principes, hypothèses" in p and "au moins 4 couleurs" in p


def test_variables_css_exigees(tmp_path):
    d = _site(tmp_path)
    open(os.path.join(d, "css", "style.css"), "w").write("a{transition:color .2s}@media (prefers-reduced-motion: reduce){a{transition:none}}")
    assert any("aucune variable CSS" in x for x in verifier_site(d))


def test_palette_cliche_refusee(tmp_path):
    d = _site(tmp_path)
    open(os.path.join(d, "css", "style.css"), "w").write(":root{--accent:#D97757}a{transition:color .2s}@media (prefers-reduced-motion: reduce){a{transition:none}}")
    assert any("palette générique" in x for x in verifier_site(d))


def test_majuscules_partout_refusees(tmp_path):
    d = _site(tmp_path)
    regles = "".join(f".t{i}{{text-transform:uppercase}}" for i in range(5))
    open(os.path.join(d, "css", "style.css"), "w").write(":root{--a:#111}" + regles + "a{transition:color .2s}@media (prefers-reduced-motion: reduce){a{transition:none}}")
    assert any("majuscules espacées" in x for x in verifier_site(d))


def test_numerotation_sans_suite_refusee_sauf_etapes(tmp_path):
    num = PROPRE.replace("<p id", "<p>01</p><p>02</p><p>03</p><p id")
    assert any("numérotation 01" in x for x in verifier_site(_site(tmp_path, num)))
    avec_etapes = num.replace("Bienvenue", "Les étapes de notre méthode")
    assert not any("numérotation 01" in x for x in verifier_site(_site(tmp_path / "b", avec_etapes)))
