"""studio_site.py — Studio de création : contrôle statique d'un site (pages HTML d'un projet). Lecture seule, rien n'est exécuté.

Cherche ce qui fait un site inachevé : images vides ou manquantes, liens morts, texte de remplissage, base d'accessibilité absente.
`verifier_site(dossier)` rend la liste des problèmes (vide = site propre) ; elle bloque `terminer` tant qu'elle n'est pas vide.
"""
import os
import re
from html.parser import HTMLParser

_EXCLUS = {".git", ".versions", ".deps", "node_modules", "__pycache__", ".github"}
_REMPLISSAGE = re.compile(r"lorem ipsum|ipsum dolor|\bplaceholder\b|[àa] compl[ée]ter|\btodo\b|\bxxx+\b|your (?:text|title|name|company) here|(?:texte|titre|nom) ici|example\.com", re.I)
_URL_CSS = re.compile(r"url\(\s*['\"]?([^'\")]+?)['\"]?\s*\)", re.I)
_EXTERNE = re.compile(r"^(?:https?:)?//", re.I)
_MAX = 25


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = self.viewport = self.description = False
        self.title = ""
        self.h1 = 0
        self.imgs, self.liens, self.scripts, self.css, self.ids, self.textes, self.styles = [], [], [], [], set(), [], []
        self.formulaires: list = []     # un dict par <form> : {"checkbox": case à cocher présente}
        self.icone = False              # <link rel="icon"> présent
        self.og: set = set()            # propriétés Open Graph renseignées
        self._dans = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "html" and a.get("lang"):
            self.lang = True
        elif tag == "meta":
            n = a.get("name", "").lower()
            self.viewport |= n == "viewport"
            self.description |= n == "description" and bool(a.get("content", "").strip())
            prop = a.get("property", "").lower()
            if prop.startswith("og:") and a.get("content", "").strip():
                self.og.add(prop)
        elif tag == "title":
            self._dans = "title"
        elif tag == "h1":
            self.h1 += 1
        elif tag == "form":
            self.formulaires.append({"checkbox": False})
        elif tag == "input" and a.get("type", "").lower() == "checkbox" and self.formulaires:
            self.formulaires[-1]["checkbox"] = True
        elif tag == "img":
            self.imgs.append(a)
        elif tag == "a":
            self.liens.append(a.get("href"))
        elif tag == "script":
            self._dans = "script"
            if a.get("src"):
                self.scripts.append(a["src"])
        elif tag == "link" and "icon" in a.get("rel", "").lower() and a.get("href"):
            self.icone = True
            self.css.append(a["href"])   # le fichier de l'icône doit exister aussi
        elif tag == "link" and a.get("rel", "").lower() == "stylesheet" and a.get("href"):
            self.css.append(a["href"])
        elif tag == "style":
            self._dans = "style"
        if a.get("style"):
            self.styles.append(a["style"])

    def handle_endtag(self, tag):
        if tag in ("title", "script", "style"):
            self._dans = None

    def handle_data(self, data):
        if self._dans == "title":
            self.title += data
        elif self._dans == "style":
            self.styles.append(data)
        elif self._dans is None and data.strip():
            self.textes.append(data)


def _fichiers(dossier: str, fin: str) -> list:
    sortie = []
    for d, sous, fs in os.walk(dossier):
        sous[:] = [s for s in sous if s not in _EXCLUS]
        sortie += [os.path.join(d, f) for f in fs if f.lower().endswith(fin)]
    return sorted(sortie)


def _local(ref: str) -> "str | None":
    """Le chemin sans paramètres ni ancre si la référence est locale ; None pour http, data:, mailto:, tel:…"""
    ref = (ref or "").strip()
    if not ref or _EXTERNE.match(ref) or re.match(r"^[a-z][a-z0-9+.-]*:", ref, re.I):
        return None
    return ref.split("#")[0].split("?")[0]


_ANIM = re.compile(r"@keyframes|\btransition\s*:|\banimation\s*:", re.I)
_TRACEURS = re.compile(r"googletagmanager|google-analytics|gtag|facebook\.net|connect\.facebook|hotjar|clarity\.ms|doubleclick|matomo|plausible", re.I)
_BOUTIQUE = re.compile(r"\bpanier\b|ajouter au panier|\bcommander\b|\bacheter\b|paiement", re.I)
_A_RENSEIGNER = re.compile(r"\[\s*À RENSEIGNER\s*:?([^\]]*)\]")


def _cle(nom: str) -> str:
    return re.sub(r"[^a-z0-9]", "", nom.lower())


def a_renseigner(dossier: str) -> list:
    """Les champs que le studio ne peut pas inventer (raison sociale, SIRET, hébergeur…) : « fichier : champ ». Marqueur : [À RENSEIGNER : champ]."""
    sortie = []
    for d, sous, fs in os.walk(dossier):
        sous[:] = [s for s in sous if s not in _EXCLUS]
        for f in fs:
            if f.lower().endswith((".html", ".md", ".txt", ".xml")):
                try:
                    with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                        for m in _A_RENSEIGNER.findall(fh.read()):
                            sortie.append(f"{os.path.relpath(os.path.join(d, f), dossier).replace(os.sep, '/')} : {m.strip() or 'champ'}")
                except OSError:
                    pass
    return list(dict.fromkeys(sortie))


def _controle_site(dossier: str, pages: list, analyses: dict) -> list:
    """Ce qu'un site complet doit avoir : animations sobres, pages légales, 404, favicon, consentement des formulaires."""
    if not any(n == "index.html" for n in analyses):
        return []
    p: list = []
    noms = {os.path.basename(n): n for n in analyses}
    cles = {_cle(os.path.basename(n)): n for n in analyses}
    css = ""
    for c in _fichiers(dossier, ".css"):
        try:
            with open(c, encoding="utf-8", errors="replace") as f:
                css += f.read()
        except OSError:
            pass
    css += " ".join(s for pg in analyses.values() for s in pg.styles)
    if not _ANIM.search(css):
        p.append("aucune transition ni animation : ajoute des transitions qui répondent aux gestes (survol et focus des boutons, menu) et au plus un moment animé marquant")
    elif "prefers-reduced-motion" not in css:
        p.append("animations sans règle @media (prefers-reduced-motion: reduce) : désactive-les pour les personnes qui le demandent")
    if not any("mentionslegales" in k for k in cles):
        p.append("page de mentions légales absente (mentions-legales.html : éditeur, hébergeur, contact ; ce que tu ignores : [À RENSEIGNER : champ])")
    elif not any("mentionslegales" in _cle(h or "") for h in analyses["index.html"].liens):
        p.append("index.html : pas de lien vers les mentions légales (dans le pied de page)")
    if "404.html" not in noms:
        p.append("page 404.html absente")
    if not any(pg.icone for pg in analyses.values()):
        p.append("pas de favicon (fichier favicon.svg ou .ico lié par <link rel=\"icon\">)")
    formulaires = [f for pg in analyses.values() for f in pg.formulaires]
    if formulaires and not any("confidentialite" in k or "donneespersonnelles" in k or "rgpd" in k for k in cles):
        p.append("formulaire présent mais pas de page de politique de confidentialité (politique-confidentialite.html : données collectées, finalité, durée, droits RGPD)")
    if any(not f["checkbox"] for f in formulaires):
        p.append("formulaire sans case de consentement (RGPD) : ajoute une case à cocher obligatoire avec lien vers la politique de confidentialité")
    scripts = " ".join(s for pg in analyses.values() for s in pg.scripts)
    texte = " ".join(t for pg in analyses.values() for t in pg.textes).lower()
    if _TRACEURS.search(scripts) and not ("cookies" in texte and "refuser" in texte):
        p.append("traceur ou analytique externe sans bandeau de consentement aux cookies (avec « Refuser »), ou retire-le : par défaut aucun traceur")
    idx = analyses["index.html"]
    if not {"og:title", "og:description"} <= idx.og:
        p.append("index.html : balises de partage Open Graph manquantes (og:title, og:description, og:image si possible)")
    for fichier, aide in (("sitemap.xml", "sitemap.xml absent (adresses : [À RENSEIGNER : URL du site]/page.html)"), ("robots.txt", "robots.txt absent (avec la ligne Sitemap:)")):
        if not os.path.exists(os.path.join(dossier, fichier)):
            p.append(aide)
    if len(idx.imgs) > 3 and not any(i.get("loading", "").lower() == "lazy" for i in idx.imgs):
        p.append("index.html : plus de 3 images sans loading=\"lazy\" (chargement différé)")
    lourdes = []
    for d, sous, fs in os.walk(dossier):
        sous[:] = [s for s in sous if s not in _EXCLUS]
        lourdes += [(os.path.getsize(os.path.join(d, f)), os.path.relpath(os.path.join(d, f), dossier).replace(os.sep, "/")) for f in fs
                    if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")) and os.path.getsize(os.path.join(d, f)) > 500_000]
    for taille, nom in sorted(lourdes, reverse=True)[:3]:
        p.append(f"{nom} : image trop lourde ({taille // 1024} Ko, 500 Ko au plus) : redimensionne ou génère-la en .jpg")
    if _BOUTIQUE.search(texte) and not any("cgv" in k or "conditionsgenerales" in k for k in cles):
        p.append("site de vente : conditions générales de vente absentes (cgv.html : prix, paiement, livraison, rétractation, médiation)")
    p += _controle_design(dossier, css, analyses)
    return p


_HEX = re.compile(r"#[0-9a-fA-F]{6}(?![0-9a-fA-F])|#[0-9a-fA-F]{3}(?![0-9a-fA-F])")
_CLICHES = re.compile(r"#d97757|#f4f1ea", re.I)   # le crème et la terre cuite que produit tout site généré


def _controle_design(dossier: str, css: str, analyses: dict) -> list:
    """Démarche de design : plan écrit (DESIGN.md), palette déclarée, pas de réglages génériques."""
    p: list = []
    try:
        with open(os.path.join(dossier, "DESIGN.md"), encoding="utf-8") as f:
            plan = f.read()
    except OSError:
        plan = None
    if plan is None:
        p.append("DESIGN.md absent : écris d'abord le plan de design (couleurs, typographie, mise en page, principes) avant le code")
    else:
        bas = plan.lower()
        manque = [m for m, cle in (("couleurs", "couleur"), ("typographie", "typograph"), ("mise en page", "mise en page"), ("principes", "principe"), ("hypothèses", "hypoth")) if cle not in bas]
        if manque:
            p.append("DESIGN.md incomplet : il manque " + ", ".join(manque))
        if len(set(h.lower() for h in _HEX.findall(plan))) < 4:
            p.append("DESIGN.md : la palette doit nommer au moins 4 couleurs avec leur valeur hexadécimale")
    if not re.search(r"--[\w-]+\s*:", css):
        p.append("aucune variable CSS (--couleur…) : déclare la palette dans :root et utilise-la partout")
    if _CLICHES.search(css):
        p.append("palette générique (crème #F4F1EA ou terre cuite #D97757) : choisis des couleurs propres au sujet du site")
    if len(re.findall(r"text-transform\s*:\s*uppercase", css, re.I)) > 3:
        p.append("majuscules espacées utilisées partout (text-transform: uppercase plus de 3 fois) : réserve-les à de rares cas où elles servent")
    numerotes = sum(1 for pg in analyses.values() for t in pg.textes if re.fullmatch(r"0?[1-9]", t.strip()) and len(t.strip()) == 2)
    if numerotes >= 3 and not any("étape" in " ".join(pg.textes).lower() for pg in analyses.values()):
        p.append("numérotation 01 / 02 / 03 sans suite réelle : ne numérote que de vraies étapes")
    return p


def verifier_site(dossier: str) -> list:
    pages = _fichiers(dossier, ".html")
    if not pages:
        return []
    problemes: list = []
    analyses: dict = {}
    existe = lambda base, ref: os.path.exists(os.path.normpath(os.path.join(base, ref.lstrip("/")) if ref.startswith("/") else os.path.join(os.path.dirname(base), ref)))  # noqa: E731
    for p in pages:
        nom = os.path.relpath(p, dossier).replace(os.sep, "/")
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                brut = f.read()
        except OSError:
            continue
        pg = _Page()
        pg.feed(brut)
        analyses[os.path.relpath(p, dossier).replace(os.sep, "/")] = pg
        if not pg.lang:
            problemes.append(f"{nom} : balise <html> sans lang")
        if not pg.title.strip():
            problemes.append(f"{nom} : pas de <title>")
        if not pg.viewport:
            problemes.append(f"{nom} : pas de meta viewport (page non adaptée au mobile)")
        if not pg.description:
            problemes.append(f"{nom} : pas de meta description")
        if pg.h1 != 1:
            problemes.append(f"{nom} : {pg.h1} titre(s) <h1> (il en faut exactement un)")
        if _REMPLISSAGE.search(" ".join(pg.textes)) or _REMPLISSAGE.search(pg.title):
            problemes.append(f"{nom} : texte de remplissage (lorem ipsum, « à compléter », TODO, example.com…)")
        for i in pg.imgs:
            src = i.get("src", "").strip()
            if not src or src == "#":
                problemes.append(f"{nom} : image vide (<img> sans src)")
            elif _EXTERNE.match(src):
                problemes.append(f"{nom} : image externe {src[:60]} (le site doit marcher hors ligne : génère l'image ou dessine un SVG)")
            elif _local(src) is not None and not existe(p, _local(src)):
                problemes.append(f"{nom} : image introuvable {src[:60]}")
            if "alt" not in i:
                problemes.append(f"{nom} : image sans attribut alt ({src[:40]})")
        for href in pg.liens:
            h = (href or "").strip()
            if h in ("", "#") or h.lower().startswith("javascript:"):
                problemes.append(f"{nom} : lien mort (href vide ou « # »)")
            elif h.startswith("#"):
                if h[1:] and h[1:] not in pg.ids and h[1:] != "top":
                    problemes.append(f"{nom} : ancre {h} sans élément correspondant")
            elif _local(h) and not existe(p, _local(h)):
                problemes.append(f"{nom} : lien vers une page introuvable {h[:60]}")
        for s in pg.scripts + pg.css:
            if _local(s) and not existe(p, _local(s)):
                problemes.append(f"{nom} : fichier introuvable {s[:60]}")
        for bloc in pg.styles:
            for u in _URL_CSS.findall(bloc):
                if _local(u) and not existe(p, _local(u)):
                    problemes.append(f"{nom} : image de fond introuvable {u[:60]}")
    for c in _fichiers(dossier, ".css"):
        try:
            with open(c, encoding="utf-8", errors="replace") as f:
                texte = f.read()
        except OSError:
            continue
        for u in _URL_CSS.findall(texte):
            if _local(u) and not existe(c, _local(u)):
                problemes.append(f"{os.path.relpath(c, dossier).replace(os.sep, '/')} : image ou police introuvable {u[:60]}")
    problemes += _controle_site(dossier, pages, analyses)
    uniques = list(dict.fromkeys(problemes))
    return uniques[:_MAX] + ([f"… et {len(uniques) - _MAX} autres problèmes"] if len(uniques) > _MAX else [])
