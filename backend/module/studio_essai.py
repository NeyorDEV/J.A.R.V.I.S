"""studio_essai.py — Studio de création : essai d'un site dans un vrai navigateur (Chromium sans fenêtre, 127.0.0.1 seulement).

Aux largeurs 1280, 768 et 390 px : erreurs JavaScript, requêtes en échec, images cassées, défilement horizontal, contrastes de texte (WCAG),
focus clavier visible, menu mobile qui s'ouvre, formulaires avec champs obligatoires, et les autres pages du site. Rend la liste des problèmes (vide = propre).
Le code du site tourne dans le navigateur du HUD hôte, mais le navigateur ne charge que des adresses 127.0.0.1 : tout ce qui sort est coupé.
"""
import re
from urllib.parse import urlsplit

LARGEURS = ((1280, 800), (768, 1024), (390, 844))
_SEL_MENU = ("button[aria-expanded], [aria-controls], .burger, .hamburger, .menu-toggle, .nav-toggle, [class*='burger'], [class*='hamburger'], "
             "[class*='menu-toggle'], [class*='nav-toggle'], button[aria-label*='enu' i]")

_JS_CONTRASTE = r"""() => {
  const lire = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(parseFloat); return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1}; };
  const sur = (f, b) => ({r: f.r * f.a + b.r * (1 - f.a), g: f.g * f.a + b.g * (1 - f.a), b: f.b * f.a + b.b * (1 - f.a), a: 1});
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const fond = el => {
    const pile = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== "none") return null;
      const c = lire(s.backgroundColor);
      if (c && c.a > 0) { pile.push(c); if (c.a >= 1) break; }
    }
    let base = {r: 255, g: 255, b: 255, a: 1};
    for (let i = pile.length - 1; i >= 0; i--) base = sur(pile[i], base);
    return base;
  };
  const mauvais = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!el.getClientRects().length) continue;
    const s = getComputedStyle(el);
    if (s.visibility === "hidden" || parseFloat(s.opacity) === 0) continue;
    const texte = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(" ").trim();
    if (!texte) continue;
    const f = fond(el), c = lire(s.color);
    if (!f || !c) continue;
    const avant = sur(c, f), l1 = lum(avant), l2 = lum(f);
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    const taille = parseFloat(s.fontSize), gras = parseInt(s.fontWeight, 10) >= 700;
    const seuil = (taille >= 24 || (taille >= 18.66 && gras)) ? 3 : 4.5;
    if (ratio < seuil) mauvais.push(`texte « ${texte.slice(0, 28)} » : contraste ${ratio.toFixed(1)} (minimum ${seuil})`);
  }
  return [...new Set(mauvais)].slice(0, 6);
}"""

_JS_DIVERS = r"""() => ({
  debord: document.documentElement.scrollWidth > window.innerWidth + 1,
  cassees: [...document.images].filter(i => i.complete && i.naturalWidth === 0).map(i => i.getAttribute("src") || "(sans src)").slice(0, 4),
  formulaires: [...document.forms].filter(f => !f.querySelector("[required]")).length,
  liens: [...document.querySelectorAll("a[href]")].map(a => a.getAttribute("href")).filter(h => h && !/^(#|mailto:|tel:|javascript:|[a-z]+:)/i.test(h) && /\.html?(#|\?|$)/i.test(h)),
  focalisables: document.querySelectorAll("a[href], button, input, select, textarea, [tabindex]").length,
  liensNav: [...document.querySelectorAll("nav a, header a")].filter(a => a.getClientRects().length && getComputedStyle(a).visibility !== "hidden").length,
  liensNavTotal: document.querySelectorAll("nav a, header a").length,
})"""

_JS_FOCUS = r"""() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e);
  return {tag: e.tagName.toLowerCase(), txt: (e.innerText || e.getAttribute("aria-label") || "").trim().slice(0, 30),
          visible: (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== "none"}; }"""


def _nouvelle_page(nav, largeur, hauteur, origine, erreurs):
    page = nav.new_page(viewport={"width": largeur, "height": hauteur})
    page.on("console", lambda m: m.type == "error" and erreurs.append(f"erreur JavaScript : {m.text[:120]}"))
    page.on("pageerror", lambda e: erreurs.append(f"exception JavaScript : {str(e)[:120]}"))
    page.on("requestfailed", lambda r: erreurs.append(f"requête en échec : {r.url[:80]}"))
    page.on("response", lambda r: r.status >= 400 and r.url.startswith(origine) and erreurs.append(f"réponse {r.status} : {r.url[len(origine):][:80]}"))
    return page


def _controles_page(page, largeur: int, complet: bool) -> list:
    p = []
    d = page.evaluate(_JS_DIVERS)
    if d["debord"]:
        p.append(f"[{largeur} px] défilement horizontal : un élément dépasse la largeur de l'écran")
    p += [f"[{largeur} px] image cassée : {s}" for s in d["cassees"]]
    if complet:
        p += [f"[{largeur} px] {c}" for c in page.evaluate(_JS_CONTRASTE)]
    return p, d


def essayer_site(url: str) -> list:
    """Problèmes trouvés en essayant le site dans Chromium (liste vide = propre). Lève ValueError pour une adresse non locale."""
    if not re.match(r"^http://127\.0\.0\.1:\d+/", url):
        raise ValueError("essai limité aux aperçus locaux")
    from playwright.sync_api import sync_playwright
    parts = urlsplit(url)
    origine = f"{parts.scheme}://{parts.netloc}"
    problemes: list = []
    with sync_playwright() as pw:
        nav = pw.chromium.launch(headless=True)
        try:
            autres: list = []
            for largeur, hauteur in LARGEURS:
                erreurs: list = []
                page = _nouvelle_page(nav, largeur, hauteur, origine, erreurs)
                page.goto(url, timeout=15000, wait_until="load")
                page.wait_for_timeout(500)
                p, d = _controles_page(page, largeur, complet=True)
                problemes += p
                if largeur == 1280:
                    autres = list(dict.fromkeys(d["liens"]))[:5]
                    if d["formulaires"]:
                        problemes.append("[1280 px] formulaire sans champ obligatoire (attribut required) : aucune validation")
                    for _ in range(min(12, d["focalisables"])):
                        page.keyboard.press("Tab")
                        f = page.evaluate(_JS_FOCUS)
                        if f and not f["visible"]:
                            problemes.append(f"[1280 px] focus clavier invisible sur <{f['tag']}> « {f['txt']} »")
                            break
                if largeur == 390 and d["liensNavTotal"] and not d["liensNav"]:
                    bouton = page.query_selector(_SEL_MENU)
                    if bouton is None or not bouton.is_visible():
                        problemes.append("[390 px] navigation invisible et aucun bouton de menu")
                    else:
                        bouton.click()
                        page.wait_for_timeout(500)
                        apres = page.evaluate(_JS_DIVERS)["liensNav"]
                        if not apres and bouton.get_attribute("aria-expanded") != "true":
                            problemes.append("[390 px] le bouton de menu ne fait rien (la navigation reste invisible)")
                problemes += [f"[{largeur} px] {e}" for e in dict.fromkeys(erreurs)]
                page.close()
            for lien in autres:   # les autres pages du site : chargent sans erreur, ni débordement, ni image cassée
                erreurs = []
                page = _nouvelle_page(nav, 390, 844, origine, erreurs)
                cible = origine + "/" + lien.split("#")[0].split("?")[0].lstrip("/")
                page.goto(cible, timeout=15000, wait_until="load")
                page.wait_for_timeout(300)
                p, _ = _controles_page(page, 390, complet=False)
                problemes += [f"{lien} {x}" for x in p] + [f"{lien} [390 px] {e}" for e in dict.fromkeys(erreurs)]
                page.close()
        finally:
            nav.close()
    return list(dict.fromkeys(problemes))[:25]
