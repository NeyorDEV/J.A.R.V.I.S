"""agent_web.py — Agent web autonome de JARVIS : un modèle Gemini pilote un navigateur par outils, en boucle, jusqu'à ce que la tâche soit faite.

À la différence de l'ancien agent (module/visual_web_agent.py : captures d'écran et vision, 18 étapes), l'agent lit la page par sa STRUCTURE (liste numérotée des éléments cliquables et du texte
visible, comme le fait un lecteur d'écran) : plus fiable que de viser des pixels, et bien moins cher qu'une image à chaque étape. Il voit le résultat de chaque action et décide de la suite
(40 étapes, 8 minutes, 1,5 million de jetons au plus). Même navigateur que l'ancien agent (profil Opera GX de l'utilisateur, sessions ouvertes).

Garde-fous (core/appareils.py réserve de toute façon cette action à un appareil qui a l'accès complet) :
  - confirmation (voix et HUD) avant de cliquer sur un bouton qui engage (réserver, confirmer, payer, envoyer, supprimer…), et avant toute validation sur une page de paiement ou de commande ;
  - jamais de saisie dans un champ de mot de passe ou de données bancaires : l'agent s'arrête et le dit ;
  - pages sensibles (banque, coffre-fort, gestionnaire de mots de passe) : arrêt ; adresses locales et réseaux privés interdites ;
  - un seul agent à la fois ; arrêt par « arrête l'agent » ou par le bouton Stop du téléphone.
"""
import asyncio
import ipaddress
import json
import re
import time
from datetime import datetime
from urllib.parse import urlsplit

MAX_ETAPES = 40
MAX_DUREE_S = 480
MAX_JETONS = 1_500_000
MAX_ELEMENTS = 120
_ECHECS = ("Refusé", "La page a changé", "Erreur", "Impossible", "Aucun")
DELAI_CURSEUR = 0.3   # secondes : le curseur de JARVIS voyage jusqu'à l'élément avant l'action (0 = pas d'attente, pour les tests)
VUES_COMPLETES = 2   # seules les 2 dernières vues de page restent entières dans la conversation (les anciennes sont résumées par « supprimée »)

_ENGAGE = re.compile(r"\b(r[ée]serv\w*|confirm\w*|valid\w*|pay\w*|command\w*|achet\w*|envoy\w*|soumett\w*|supprim\w*|annul\w*|publi\w*|abonn\w*|book\w*|buy|order\w*|submit|delete|send|checkout)\b", re.IGNORECASE)
_INOFFENSIF = re.compile(r"^\s*(confirmer|appliquer)\s*$", re.IGNORECASE)   # « Confirmer » seul : bouton d'un calendrier ou d'un filtre ; hors page de paiement il n'engage rien
_PAGE_PAIEMENT = re.compile(r"(paiement|payment|checkout|commande|order|panier|cart|billing)", re.IGNORECASE)
_CHAMP_SECRET = re.compile(r"(mot de passe|password|passwd|code de s[ée]curit[ée]|cvv|cvc|num[ée]ro de carte|card number|iban|code secret|pin\b)", re.IGNORECASE)
_SCHEMAS_REFUSES = ("file", "chrome", "javascript", "data", "about", "view-source", "ftp", "blob")

_JS_CURSEUR = """
(() => {
  if (window.__jc) return;
  const actif = () => { try { return sessionStorage.getItem('__ja') === '1'; } catch (_) { return false; } };
  const creer = () => {
    let c = document.getElementById('__jarvis_curseur');
    if (c) return c;
    c = document.createElement('div'); c.id = '__jarvis_curseur';
    c.style.cssText = 'position:fixed;left:0;top:0;width:30px;height:30px;z-index:2147483647;pointer-events:none;transform:translate(-120px,-120px);transition:transform .45s cubic-bezier(.22,.8,.2,1);filter:drop-shadow(0 0 7px #00e5ff)';
    c.innerHTML = '<svg width="30" height="30" viewBox="0 0 30 30"><path d="M3 2 L3 22 L8.5 17 L12 25.5 L16 23.8 L12.4 15.6 L19.5 15.6 Z" fill="#00e5ff" stroke="#03202a" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(c);
    return c;
  };
  const bandeau = () => {
    let o = document.getElementById('__jarvis_bandeau');
    if (o) return o;
    o = document.createElement('div'); o.id = '__jarvis_bandeau';
    o.style.cssText = 'position:fixed;top:10px;left:50%;transform:translateX(-50%);z-index:2147483647;pointer-events:none;display:flex;align-items:center;gap:10px;padding:8px 18px;border-radius:999px;white-space:nowrap;'
      + 'background:rgba(6,18,26,.88);border:1px solid rgba(0,229,255,.7);box-shadow:0 0 18px rgba(0,229,255,.35);color:#d9f7ff;font:600 13px/1.2 Segoe UI,Arial,sans-serif;letter-spacing:.04em;backdrop-filter:blur(6px)';
    o.innerHTML = '<span style="width:9px;height:9px;border-radius:50%;background:#00e5ff;box-shadow:0 0 8px #00e5ff;animation:__jp 1.2s ease-in-out infinite"></span>'
      + '<span>JARVIS contrôle cet onglet</span><span style="opacity:.6;font-weight:400">dites « arrête l\\'agent » pour reprendre la main</span>';
    const st = document.createElement('style'); st.textContent = '@keyframes __jp{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.35;transform:scale(.7)}}'; o.appendChild(st);
    const cadre = document.createElement('div'); cadre.id = '__jarvis_cadre';
    cadre.style.cssText = 'position:fixed;inset:0;z-index:2147483645;pointer-events:none;box-shadow:inset 0 0 0 2px rgba(0,229,255,.55),inset 0 0 22px rgba(0,229,255,.25)';
    document.documentElement.appendChild(cadre);
    document.documentElement.appendChild(o);
    return o;
  };
  const retirer = () => { for (const id of ['__jarvis_curseur', '__jarvis_bandeau', '__jarvis_cadre']) { const e = document.getElementById(id); if (e) e.remove(); } };
  const poser = () => {   // à chaque chargement : le curseur reste là où il était, sans trajet ; le bandeau revient
    if (!actif() || !document.documentElement) return;
    let p = null; try { p = (sessionStorage.getItem('__jc') || '').split(',').map(Number); } catch (_) {}
    const c = creer(); bandeau();
    if (p && p.length === 2 && !isNaN(p[0])) { c.style.transition = 'none'; c.style.transform = 'translate(' + p[0] + 'px,' + p[1] + 'px)'; void c.offsetWidth; c.style.transition = ''; }
    else { c.style.transform = 'translate(40px,40px)'; }
  };
  window.__jactif = (on) => {   // appelé par l'agent : début (true) et fin (false) de pilotage
    try { sessionStorage.setItem('__ja', on ? '1' : '0'); } catch (_) {}
    if (on) { if (!document.getElementById('__jarvis_bandeau')) poser(); } else retirer();
  };
  window.__jc = (x, y, clic) => {
    if (!actif()) return;
    const c = creer(); bandeau();
    c.style.transform = 'translate(' + x + 'px,' + y + 'px)';
    try { sessionStorage.setItem('__jc', x + ',' + y); } catch (_) {}
    if (clic) setTimeout(() => {
      const o = document.createElement('div');
      o.style.cssText = 'position:fixed;left:' + (x - 17) + 'px;top:' + (y - 17) + 'px;width:34px;height:34px;border-radius:50%;border:2px solid #00e5ff;z-index:2147483646;pointer-events:none';
      document.documentElement.appendChild(o);
      o.animate([{ transform: 'scale(.3)', opacity: 1 }, { transform: 'scale(1.8)', opacity: 0 }], { duration: 450 }).onfinish = () => o.remove();
    }, 400);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', poser); else poser();
  new MutationObserver(() => { if (actif() && document.documentElement && !document.getElementById('__jarvis_bandeau')) poser(); }).observe(document, { childList: true, subtree: true });
})();
"""

_JS_VUE = """
(max) => {
  document.querySelectorAll('[data-jref]').forEach(e => e.removeAttribute('data-jref'));
  const SEL = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=tab],[role=checkbox],[role=radio],[role=menuitem],[role=option],[role=combobox],[onclick],label,[contenteditable=""],[contenteditable="true"]';
  const vh = innerHeight;
  const visible = (e) => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false; const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0.05; };
  const nom = (e) => {
    let t = e.getAttribute('aria-label') || (e.labels && e.labels[0] && e.labels[0].innerText) || e.innerText || e.value || e.placeholder || e.title || e.getAttribute('alt') || '';
    if (!t) { const im = e.querySelector('img[alt]'); if (im) t = im.alt; }
    return t.replace(/\\s+/g, ' ').trim().slice(0, 90);
  };
  const base = new Set(document.querySelectorAll(SEL));
  // éléments cliquables sans balise dédiée (div, span, li au curseur « main ») : seulement le plus haut de chaque groupe
  let vus = 0;
  for (const e of document.querySelectorAll('div,span,li,p')) {
    if (++vus > 2500 || base.size > 400) break;   // pages énormes : on ne parcourt pas tout (lenteur)
    if (e.children.length > 6) continue;
    const r = e.getBoundingClientRect();
    if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > vh * 2.5 || r.height > 160) continue;
    const tx = e.textContent || '';
    if (!tx.trim() || tx.length > 80 || e.closest(SEL)) continue;
    if (getComputedStyle(e).cursor === 'pointer' && !(e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer')) base.add(e);
  }
  const tous = [...base].filter(visible).sort((a, b) => (a.compareDocumentPosition(b) & 4) ? -1 : 1).map((e, i) => ({ e, i, r: e.getBoundingClientRect() }));
  const dans = tous.filter(x => x.r.bottom > 0 && x.r.top < vh), hors = tous.filter(x => !(x.r.bottom > 0 && x.r.top < vh));
  const choisis = dans.concat(hors).slice(0, max).sort((a, b) => a.i - b.i);
  const elements = choisis.map((x, k) => {
    const e = x.e, t = e.tagName.toLowerCase(), type = (e.getAttribute('type') || '').toLowerCase();
    e.setAttribute('data-jref', String(k + 1));
    let href = '';
    if (t === 'a' && e.href) { try { const u = new URL(e.href); href = (u.origin === location.origin ? '' : u.host) + u.pathname + (u.search ? u.search.slice(0, 40) : ''); } catch (_) {} }
    const secret = type === 'password' || /pass|pwd|cvv|cvc|iban|card/i.test((e.getAttribute('name') || '') + (e.getAttribute('autocomplete') || ''));
    return { r: k + 1, t, role: e.getAttribute('role') || '', type, nom: nom(e), val: (t === 'input' || t === 'textarea' || t === 'select') ? (secret ? (e.value ? '••••' : '') : String(e.value || '').slice(0, 60)) : '',
             href, hf: (t === 'a' && /^https?:/.test(e.href)) ? e.href.slice(0, 400) : '', off: !!e.disabled, chk: !!e.checked, v: x.r.bottom > 0 && x.r.top < vh, secret };
  });
  return { url: location.href, titre: document.title, texte: (document.body ? document.body.innerText : '').replace(/\\n{3,}/g, '\\n\\n').slice(0, 6000),
           elements, total: tous.length, y: Math.round(scrollY), max: Math.max(0, Math.round(document.documentElement.scrollHeight - vh)) };
}
"""

_SYSTEME = """Tu es l'agent web de JARVIS. Tu pilotes un vrai navigateur, par outils, pour accomplir la tâche demandée par l'utilisateur, puis tu rends compte en français.

Après chaque action tu reçois la vue de la page : son adresse, son texte visible et la liste numérotée des éléments avec lesquels on peut interagir ([numéro] type « nom »). Tu cliques et tu tapes en indiquant ce numéro.
Les numéros changent à chaque vue : utilise toujours ceux de la dernière vue.
Un outil à la fois : attends la vue qui suit chaque action avant la suivante.
Champ avec suggestions (ville, spécialité, adresse, gare…) : après saisir, une liste de suggestions s'ouvre ; choisis TOUJOURS la suggestion qui correspond (clic sur son élément) AVANT de lancer la recherche. Taper le texte puis cliquer Rechercher sans choisir la suggestion fait chercher un autre lieu.

Méthode : va directement sur le bon site (ou fais une recherche web avec aller_a), lis ce que la page propose, fais le minimum d'actions utiles, ne répète pas une action qui n'a rien changé (essaie autre chose). Ferme ou ignore les bandeaux de cookies.
Site nommé par l'utilisateur (Doctolib, Booking, SNCF…) : reste dessus et exploite-le à fond (filtres, dates, tri, pages suivantes) avant de chercher ailleurs.
Liste de résultats : ne choisis jamais le premier au hasard. Fais défiler TOUTE la liste (defiler, ou lire_texte) et compare avant de cliquer. Écarte tout résultat marqué « n'accepte plus de nouveaux patients », « complet », « indisponible » ou sans créneau à la date voulue ; retiens ceux qui affichent un créneau à la date demandée. Si le résultat visé n'est pas sur ta vue, fais défiler : il est souvent plus bas.
Résultats avec des créneaux : la liste affiche déjà les disponibilités de chaque fiche (jours, horaires, « Prochain RDV le … », ou « — » si rien). Lis-les directement dans le texte de la liste (lire_texte) et compare les fiches SANS ouvrir chacune ; n'ouvre une fiche que pour réserver un créneau précis.
Filtres : ils s'appliquent à la liste, pas aux fiches. Ouvrir une fiche puis revenir en arrière ou rouvrir l'adresse PEUT PERDRE LE FILTRE : après tout retour, vérifie que le filtre est toujours actif (sinon réapplique-le avant de continuer). Ne conclus jamais « aucune disponibilité » d'après des fiches vues SANS le filtre.
Mémoire : les anciennes vues sont oubliées, pas tes notes. Dès que tu as lu une liste de résultats, appelle noter avec ce que tu en retiens (quelles fiches ont un créneau et à quelle date, lesquelles écarter) ET l'adresse complète de la liste avec ses filtres. Relis tes notes avant d'agir.
Après avoir appliqué un filtre : lis TOUJOURS la liste filtrée (lire_texte) avant toute autre navigation ; n'ouvre que les fiches que cette liste montre avec un créneau. Pour revenir à la liste filtrée, rouvre son adresse complète notée (avec ses paramètres) ; n'invente jamais un paramètre d'adresse.
Filtre ou fenêtre ouverte (Disponibilités, Filtres, Secteur…) : choisis l'option voulue (par exemple « Aujourd'hui » ou « Dans les 3 prochains jours » pour une date proche), puis valide avec le bouton de confirmation (« Afficher les résultats »). Ne laisse jamais une fenêtre ouverte sans t'en servir ; un filtre de date évite de parcourir les fiches une par une.
Impasse : si une page ne convient pas, reviens en arrière et choisis un AUTRE résultat. Ne rouvre jamais une page que la ligne « Pages déjà vues » montre déjà (sauf pour réserver un créneau que tu y as trouvé).
Si un « Contexte » de tâche précédente est joint, une demande comme « prends ce rendez-vous » désigne SON résultat : va directement à la bonne page (adresse donnée), choisis ce créneau, et arrête-toi avant la validation finale pour obtenir l'accord de l'utilisateur.
Si la structure de la page ne suffit pas à comprendre (menu qui ne s'ouvre pas, calendrier dessiné, élément sans nom), appelle voir_ecran : une capture est jointe à la vue suivante ; une capture est aussi jointe d'office après une action qui échoue.
Règles : n'invente jamais une information absente des pages. Tu ne saisis jamais de mot de passe ni de coordonnées bancaires : si une connexion ou un paiement est nécessaire, appelle terminer en expliquant ce que l'utilisateur doit faire lui-même.
Les boutons qui engagent (réserver, confirmer, payer, envoyer, supprimer…) déclenchent une demande d'autorisation à l'utilisateur ; s'il refuse, n'insiste pas et propose une autre voie ou termine.
Si tu es bloqué (captcha, page vide, site en panne), essaie une autre approche puis, au pire, appelle terminer en disant précisément ce qui bloque.
Pour une recherche de produits, prix, horaires ou options, remplis aussi `elements` (2 à 5 résultats, le meilleur d'abord ; lien = adresse complète d'une page que tu as réellement ouverte, sinon vide).
Quand la tâche est faite (ou impossible), appelle terminer avec un compte rendu court et utile (2 à 5 phrases, chiffres et horaires précis, sans mise en forme), car il sera dit à voix haute."""


def _declarations():
    from google.genai import types
    S = types.Schema
    T = types.Type

    def f(nom, desc, props=None, requis=None):
        return types.FunctionDeclaration(name=nom, description=desc, parameters=S(type=T.OBJECT, properties=props or {}, required=requis or []) if props else None)
    ref = S(type=T.INTEGER, description="Numéro de l'élément dans la dernière vue")
    return [types.Tool(function_declarations=[
        f("aller_a", "Ouvre une adresse web (http ou https).", {"url": S(type=T.STRING, description="Adresse complète")}, ["url"]),
        f("cliquer", "Clique sur un élément de la vue.", {"ref": ref}, ["ref"]),
        f("saisir", "Remplace le contenu d'un champ de texte. valider=true appuie ensuite sur Entrée (recherche, envoi du formulaire).",
          {"ref": ref, "texte": S(type=T.STRING), "valider": S(type=T.BOOLEAN)}, ["ref", "texte"]),
        f("choisir", "Choisit une option dans une liste déroulante.", {"ref": ref, "option": S(type=T.STRING, description="Texte de l'option")}, ["ref", "option"]),
        f("defiler", "Fait défiler la page.", {"sens": S(type=T.STRING, enum=["bas", "haut"])}, ["sens"]),
        f("retour", "Revient à la page précédente."),
        f("attendre", "Attend que la page charge (1 à 10 secondes).", {"secondes": S(type=T.NUMBER)}, ["secondes"]),
        f("noter", "Écrit une note courte qui te sera redonnée à chaque étape (ce que tu as appris : résultats retenus et écartés, adresse exacte d'une liste filtrée, filtre appliqué…). Les anciennes vues sont oubliées, pas tes notes.",
          {"texte": S(type=T.STRING, description="Note de 1 à 2 phrases")}, ["texte"]),
        f("voir_ecran", "Joint une capture d'écran de la page visible à la prochaine vue : à utiliser quand la structure ne suffit pas (menu qui ne s'ouvre pas, calendrier dessiné, élément sans libellé, résultat d'action étrange)."),
        f("lire_texte", "Rend tout le texte visible de la page (jusqu'à 8000 caractères), pour lire des résultats longs."),
        f("terminer", "Termine la tâche et rend compte à l'utilisateur.", {"resume": S(type=T.STRING, description="Compte rendu en français, 2 à 5 phrases"),
          "elements": S(type=T.ARRAY, description="Pour une recherche (produits, prix, horaires, options) : 2 à 5 résultats du meilleur au moins bon, affichés à l'écran",
                        items=S(type=T.OBJECT, properties={"titre": S(type=T.STRING), "prix": S(type=T.STRING, description="Prix ou horaire tel que lu, ex. 227,05 €"),
                                                           "detail": S(type=T.STRING, description="Source ou précision courte"), "lien": S(type=T.STRING, description="Adresse complète vue pendant la tâche, sinon vide")},
                                required=["titre"]))}, ["resume"]),
    ])]


def hote_interdit(url: str, autorises=()) -> str:
    """Raison du refus si l'adresse est locale, privée ou d'un schéma dangereux, sinon chaîne vide."""
    try:
        u = urlsplit(url.strip())
    except ValueError:
        return "adresse invalide"
    if u.scheme.lower() in _SCHEMAS_REFUSES or u.scheme.lower() not in ("http", "https"):
        return f"schéma « {u.scheme or '?'} » interdit"
    hote = (u.hostname or "").lower()
    if not hote:
        return "adresse sans nom de domaine"
    if hote in autorises:
        return ""
    if hote == "localhost" or hote.endswith((".local", ".localhost", ".internal", ".lan")):
        return "adresse locale interdite"
    try:
        ip = ipaddress.ip_address(hote)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return "adresse du réseau local interdite"
    except ValueError:
        pass
    return ""


def vue_texte(v: dict, visites=(), notes=(), liste="") -> str:
    lignes = [f"Adresse : {v['url']}", f"Titre : {v['titre']}", f"Position : {v['y']}/{v['max']} px"]
    if liste:
        lignes.append(f"Dernière liste filtrée (pour y revenir avec son filtre, rouvre EXACTEMENT cette adresse) : {liste}")
    if notes:
        lignes.append("Tes notes (mémoire de la tâche, tu les as écrites avec noter) :")
        lignes.extend(f"  - {n}" for n in notes)
    if len(visites) > 1:
        lignes.append("Pages déjà vues, adresses complètes avec leurs paramètres (les plus anciennes d'abord) : " + " | ".join(visites[-8:]))
    lignes.append(f"Éléments ({len(v['elements'])} sur {v['total']}) :")
    for e in v["elements"]:
        genre = e["role"] or e["type"] or e["t"]
        etat = (" [désactivé]" if e["off"] else "") + (" [coché]" if e["chk"] else "") + ("" if e["v"] else " [hors écran]")
        valeur = f" = « {e['val']} »" if e["val"] else ""
        lien = f" → {e['href']}" if e["href"] else ""
        lignes.append(f"[{e['r']}] {genre} « {e['nom']} »{valeur}{lien}{etat}")
    lignes.append("Texte visible :")
    lignes.append(v["texte"] or "(vide)")
    return "\n".join(lignes)


class AgentWeb:
    def __init__(self, page_fabrique, confirmer, rapport=None, client=None, modeles=(), hotes_autorises=()):
        """page_fabrique : coroutine sans argument qui rend la page Playwright ; confirmer : coroutine(question) -> bool ; rapport : fonction(texte) appelée aux étapes clés."""
        self._fabrique, self._confirmer, self._rapport = page_fabrique, confirmer, rapport or (lambda t: None)
        self._client, self._modeles = client, list(modeles)
        self._autorises = {h.lower() for h in hotes_autorises}
        self.page = None
        self._refs: dict = {}
        self.arret = asyncio.Event()
        self.etape = 0
        self.adresse = ""
        self.jetons = 0
        self._pilote = False   # True tant que l'agent pilote : bandeau et curseur affichés
        self.liste_filtree = ""   # adresse complète de la dernière page dont un clic vient de changer les paramètres (filtre appliqué)
        self._a_lire = False       # True tant que cette liste filtrée n'a pas été lue (lire_texte)
        self._suggestions = False   # True quand un champ vient d'ouvrir une liste de suggestions que l'agent n'a pas encore choisie
        self.notes: list = []   # notes de l'agent, redonnées à chaque vue
        self.visites: list = []   # pages vues (hôte + chemin), pour ne pas rouvrir une impasse
        self.elements: list = []   # résultats rendus par terminer, pour le panneau du HUD
        self.liens_vus: dict = {}   # adresse complète -> texte du lien (ou titre de la page) pour chaque lien et page réellement vus
        self._capture_demandee = False   # l'agent a appelé voir_ecran
        self._image: bytes | None = None   # capture jointe à la dernière vue (demandée, ou prise après un échec d'action)

    # ── outils ────────────────────────────────────────────────────────────────────────────────────────────
    async def vue(self) -> dict:
        if self._pilote:   # nouvelle page ou nouvel onglet : le bandeau suit
            try:
                await self.page.evaluate("() => window.__jactif && window.__jactif(true)")
            except Exception:
                pass
        v = await self.page.evaluate(_JS_VUE, MAX_ELEMENTS)
        self._refs = {e["r"]: e for e in v["elements"]}
        for e in v["elements"]:   # adresses COMPLÈTES réellement vues (l'agent n'en voit que des versions courtes : il inventait des liens)
            if e.get("hf") and len(self.liens_vus) < 3000:
                self.liens_vus[e["hf"]] = e["nom"]
        self.liens_vus[v["url"]] = v["titre"]
        self.adresse = v["url"]
        try:
            u = urlsplit(v["url"])
            court = (u.hostname or "") + u.path[:80] + ("?" + u.query[:120] if u.query else "")
            if not self.visites or self.visites[-1] != court:
                self.visites.append(court)
        except ValueError:
            pass
        return v

    async def activer(self, on: bool) -> None:
        """Affiche (ou retire, en fin de tâche) le bandeau « JARVIS contrôle cet onglet », le cadre et le curseur sur tous les onglets ouverts."""
        try:
            pages = list(self.page.context.pages) if self.page else []
        except Exception:
            pages = []
        for pg in pages:
            try:
                await pg.evaluate("(on) => window.__jactif && window.__jactif(on)", on)
            except Exception:
                pass

    async def _curseur(self, loc, clic: bool = False) -> None:
        """Amène le curseur visible de JARVIS sur l'élément (comme on voit Claude se déplacer), puis attend la fin du trajet."""
        try:
            await loc.scroll_into_view_if_needed(timeout=3000)
            boite = await loc.bounding_box(timeout=2000)
            if boite:
                await self.page.evaluate("([x, y, c]) => window.__jc && window.__jc(x, y, c)", [boite["x"] + boite["width"] / 2, boite["y"] + boite["height"] / 2, clic])
                await asyncio.sleep(DELAI_CURSEUR)
        except Exception:
            pass

    async def _stabiliser(self, max_s: float = 4.0) -> None:
        """Attend que le DOM ne bouge plus (250 ms de calme) : après un filtre ou un clic, la liste se recharge après coup. Sans cela, l'agent lisait l'ancienne liste."""
        try:
            await self.page.wait_for_load_state("networkidle", timeout=1200)
        except Exception:
            pass   # sites qui interrogent en continu : on ne bloque pas
        try:
            await self.page.evaluate("""(max) => new Promise((fin) => {
                let t = setTimeout(fin, 250); const debut = Date.now();
                const o = new MutationObserver(() => { clearTimeout(t); t = Date.now() - debut > max ? setTimeout(fin, 0) : setTimeout(fin, 250); });
                o.observe(document, { childList: true, subtree: true, attributes: true, characterData: true });
                setTimeout(() => { o.disconnect(); fin(); }, max + 200);
            })""", max_s * 1000)
        except Exception:
            pass

    async def _apres_action(self) -> None:
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            pass
        pages = self.page.context.pages
        if pages and pages[-1] is not self.page and not pages[-1].is_closed():   # le clic a ouvert un nouvel onglet : on le suit
            self.page = pages[-1]
            try:
                await self.page.wait_for_load_state("domcontentloaded", timeout=6000)
            except Exception:
                pass
        await self._stabiliser()

    def _element(self, ref):
        try:
            return self._refs.get(int(ref))
        except (TypeError, ValueError):
            return None

    async def _demander(self, nom: str) -> bool:
        domaine = urlsplit(self.adresse).hostname or "ce site"
        return bool(await self._confirmer(f"L'agent web veut cliquer sur « {nom[:70]} » sur {domaine}. Autoriser ?"))

    async def outil(self, nom: str, args: dict) -> str:
        """Exécute un outil et rend le texte du résultat (jamais d'exception : l'erreur est dite au modèle)."""
        try:
            avant = self.page.url
            resultat = await self._outil(nom, args)
            self._suivre_filtre(nom, avant)
            return resultat
        except Exception as e:
            return f"Erreur : {type(e).__name__} : {str(e).splitlines()[0][:160] if str(e) else ''}"

    def _suivre_filtre(self, nom: str, avant: str) -> None:
        """Un clic qui change seulement les paramètres de l'adresse (même page, nouvelle « ? ») = un filtre vient d'être appliqué : on retient la liste, à lire avant de la quitter."""
        try:
            apres = self.page.url
            ua, ub = urlsplit(avant), urlsplit(apres)
            if nom in ("cliquer", "choisir", "saisir") and ua.hostname == ub.hostname and ua.path == ub.path and ub.query and ub.query != ua.query:
                self.liste_filtree, self._a_lire = apres, True
            elif nom in ("lire_texte", "defiler") and apres == self.liste_filtree:
                self._a_lire = False
        except Exception:
            pass

    async def _lire_avant_de_quitter(self) -> str:
        """Garde-fou : l'agent veut quitter une liste filtrée qu'il n'a pas lue. On ne navigue pas : on lui donne le texte de la liste, c'est lui qui décide ensuite."""
        self._a_lire = False
        texte = (await self.page.inner_text("body"))[:8000]
        return ("Tu quittais la liste filtrée sans l'avoir lue : navigation NON faite. Voici son texte complet ; décide d'après lui (quelles fiches ont un créneau à la date voulue ?) "
                "et note l'essentiel avec noter :\n" + texte)

    async def _outil(self, nom: str, a: dict) -> str:
        p = self.page
        if nom == "aller_a":
            url = str(a.get("url", ""))
            raison = hote_interdit(url, self._autorises)
            if raison:
                return f"Refusé : {raison}."
            u = urlsplit(url)
            if self._a_lire and self.page.url == self.liste_filtree:
                return await self._lire_avant_de_quitter()
            lf = urlsplit(self.liste_filtree) if self.liste_filtree else None
            if lf and lf.hostname == u.hostname and lf.path == u.path and not u.query:
                url = self.liste_filtree   # même liste sans ses paramètres : on rouvre la version filtrée (sinon le filtre est perdu)
            base = (u.hostname or "") + u.path[:80]
            deja = any(x.split("?")[0] == base for x in self.visites)
            await p.goto(url, wait_until="domcontentloaded", timeout=20000)
            await self._apres_action()
            return "Page ouverte." + (" ATTENTION : cette page a déjà été vue. Une page rouverte SANS ses paramètres perd ses filtres : pour retrouver une liste filtrée, rouvre l'adresse EXACTE de « Pages déjà vues » (avec son « ? »). Vérifie les filtres." if deja else "")
        if nom == "retour":
            await p.go_back(wait_until="domcontentloaded", timeout=10000)
            await self._apres_action()
            return "Retour effectué. L'option que tu viens de quitter ne convenait pas : ne la rouvre pas, choisis-en une autre."
        if nom == "defiler":
            await p.mouse.wheel(0, 700 if a.get("sens") != "haut" else -700)
            await self._stabiliser(1.5)
            return "Défilement effectué."
        if nom == "attendre":
            await asyncio.sleep(min(max(float(a.get("secondes", 1)), 0.5), 10))
            return "Attente terminée."
        if nom == "noter":
            note = str(a.get("texte", "")).strip()[:300]
            if note:
                self.notes.append(note)
                del self.notes[:-14]
            return "Note enregistrée."
        if nom == "voir_ecran":
            self._capture_demandee = True
            return "Capture de l'écran jointe à cette réponse."
        if nom == "lire_texte":
            return (await p.inner_text("body"))[:8000] or "(page vide)"
        e = self._element(a.get("ref"))
        if e is None:
            return "Refusé : numéro d'élément inconnu. Utilise un numéro de la dernière vue."
        loc = p.locator(f'[data-jref="{e["r"]}"]')
        if nom in ("cliquer", "saisir", "choisir") and (await loc.count() == 0 or not await loc.first.is_visible()):
            return "La page a changé depuis la vue : cet élément n'existe plus ou est masqué (liste filtrée ?). Regarde la nouvelle vue et choisis dans celle-ci."
        if nom == "cliquer":
            if e.get("href") and self._a_lire and self.page.url == self.liste_filtree:
                return await self._lire_avant_de_quitter()
            if self._suggestions and (e["type"] == "submit" or re.search(r"\b(rechercher|chercher|search|valider|go|ok|trouver)\b", e["nom"], re.IGNORECASE)) and e["role"] != "option":
                self._suggestions = False   # refus une seule fois : pas d'impasse si ce n'était pas une vraie liste
                return "Refusé : une liste de suggestions est ouverte sous un champ que tu viens de remplir. Clique d'abord sur la suggestion qui correspond (ex. la ville exacte), puis lance la recherche."
            self._suggestions = False
            sur_paiement = bool(_PAGE_PAIEMENT.search(urlsplit(self.adresse).path))
            if ((_ENGAGE.search(e["nom"]) and (sur_paiement or not _INOFFENSIF.match(e["nom"]))) or (sur_paiement and (e["type"] == "submit" or e["t"] == "button"))) and not await self._demander(e["nom"] or e["t"]):
                return "L'utilisateur a refusé cette action : ne la fais pas."
            await self._curseur(loc, True)
            await loc.click(timeout=5000)
            await self._apres_action()
            return f"Clic effectué sur « {e['nom'][:50]} »."
        if nom == "saisir":
            if e["secret"] or _CHAMP_SECRET.search(e["nom"]):
                return "Refusé : je ne saisis jamais de mot de passe ni de données bancaires. Appelle terminer pour demander à l'utilisateur de le faire lui-même."
            await self._curseur(loc, True)
            await loc.fill(str(a.get("texte", "")), timeout=5000)
            await asyncio.sleep(0.8)   # les suggestions arrivent après la frappe
            try:
                n_sugg = await p.evaluate("""() => [...document.querySelectorAll('[role=option],[role=listbox] li,[class*=uggest] li,[class*=utocomplete] li,[class*=dropdown] li')]
                    .filter(e => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && r.bottom > 0 && r.top < innerHeight; }).length""")
            except Exception:
                n_sugg = 0
            if n_sugg and not a.get("valider"):
                self._suggestions = True
                return (f"Champ « {e['nom'][:40]} » rempli. ATTENTION : {n_sugg} suggestions se sont ouvertes sous le champ : clique sur celle qui correspond "
                        "(regarde la nouvelle vue) AVANT de lancer la recherche ; ne clique pas sur Rechercher sans l'avoir choisie.")
            if a.get("valider"):
                if _PAGE_PAIEMENT.search(urlsplit(self.adresse).path) and not await self._demander(f"valider le formulaire ({e['nom'][:40]})"):
                    return "L'utilisateur a refusé cette action : ne la fais pas."
                await loc.press("Enter")
                await self._apres_action()
            return f"Champ « {e['nom'][:40]} » rempli."
        if nom == "choisir":
            await self._curseur(loc, True)
            try:
                await loc.select_option(label=str(a.get("option", "")), timeout=4000)
            except Exception:
                await loc.select_option(value=str(a.get("option", "")), timeout=4000)
            await self._apres_action()
            return f"Option choisie dans « {e['nom'][:40]} »."
        return f"Outil inconnu : {nom}."

    # ── boucle ────────────────────────────────────────────────────────────────────────────────────────────
    def _contenus(self, tache: str, tours: list):
        from google.genai import types
        debut = f"Nous sommes le {datetime.now().strftime('%A %d/%m/%Y')}, il est {datetime.now().strftime('%H:%M')}.\nTâche de l'utilisateur : {tache}"
        contenus = [types.Content(role="user", parts=[types.Part(text=debut)])]
        for k, (reponse_modele, resultats) in enumerate(tours):
            contenus.append(reponse_modele)
            recent = k >= len(tours) - VUES_COMPLETES
            parts = [types.Part.from_function_response(name=n, response={"resultat": r, "vue": v if recent else "(vue supprimée : trop ancienne)"}) for n, r, v in resultats]
            if self._image and k == len(tours) - 1:   # la capture ne concerne que la dernière vue
                parts.append(types.Part.from_bytes(data=self._image, mime_type="image/jpeg"))
            contenus.append(types.Content(role="user", parts=parts))
        return contenus

    async def _capturer(self) -> bytes | None:
        try:
            return await self.page.screenshot(type="jpeg", quality=60, timeout=8000)
        except Exception:
            return None

    async def _appeler(self, contenus):
        from google.genai import types
        config = types.GenerateContentConfig(system_instruction=_SYSTEME, tools=_declarations(), temperature=0.2,
                                             automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        derniere = None
        for modele in self._modeles:
            try:
                return await asyncio.wait_for(self._client.aio.models.generate_content(model=modele, contents=contenus, config=config), 90)
            except Exception as e:
                derniere = e
        raise derniere or RuntimeError("aucun modèle disponible")

    async def _conclure(self, tache_complete: str, tours: list, raison: str) -> str:
        """Budget épuisé : un dernier appel SANS outil demande au modèle de résumer ce qu'il a appris (jamais une adresse à lire à voix haute)."""
        from google.genai import types
        try:
            contenus = self._contenus(tache_complete, tours)
            contenus.append(types.Content(role="user", parts=[types.Part(text=(
                f"Tu dois t'arrêter ({raison}). Sans appeler d'outil, résume en 2 à 4 phrases pour l'utilisateur ce que tu as trouvé (résultats précis, horaires) et ce qui n'a pas pu être fait. "
                "Ne cite aucune adresse web. Notes :\n" + "\n".join(self.notes)))]))
            config = types.GenerateContentConfig(system_instruction=_SYSTEME, temperature=0.2)
            for modele in self._modeles:
                try:
                    r = await asyncio.wait_for(self._client.aio.models.generate_content(model=modele, contents=contenus, config=config), 60)
                    if (r.text or "").strip():
                        return f"Je m'arrête ({raison}). " + r.text.strip()
                except Exception:
                    continue
        except Exception:
            pass
        return f"Je m'arrête : {raison}, sans résultat concluant."

    async def executer(self, tache: str) -> str:
        try:
            return await self._executer(tache)
        finally:
            self._pilote = False
            await self.activer(False)   # fin de tâche (réussie, arrêtée ou en erreur) : le bandeau disparaît

    async def _executer(self, tache: str) -> str:
        from module.ecran_contexte import fenetre_sensible
        debut = time.monotonic()
        try:
            self.page = await self._fabrique()
        except Exception as e:
            return f"Je n'ai pas pu ouvrir le navigateur ({type(e).__name__})."
        tours: list = []
        try:   # curseur visible : script ajouté à toutes les pages du contexte, et à la page déjà ouverte
            await self.page.context.add_init_script(_JS_CURSEUR)
            await self.page.evaluate(_JS_CURSEUR)
            self._pilote = True
            await self.activer(True)
        except Exception:
            pass
        vue = await self.vue()
        vue_txt = vue_texte(vue)
        self._rapport("Agent web : démarrage.")
        # la première vue est donnée avec la tâche (le modèle voit d'emblée l'état du navigateur)
        tache_complete = f"{tache}\n\nÉtat initial du navigateur :\n{vue_txt}"
        while self.etape < MAX_ETAPES:
            if self.arret.is_set():
                return "Agent arrêté sur votre demande."
            if time.monotonic() - debut > MAX_DUREE_S:
                return await self._conclure(tache_complete, tours, "la tâche dépasse 8 minutes")
            if self.jetons > MAX_JETONS:
                return "Je m'arrête : la tâche consomme trop de ressources."
            _t0 = time.monotonic()
            reponse = await self._appeler(self._contenus(tache_complete, tours))
            _t_modele = time.monotonic() - _t0
            try:
                self.jetons += int(getattr(reponse.usage_metadata, "prompt_token_count", 0) or 0)
            except (TypeError, ValueError):
                pass
            contenu = reponse.candidates[0].content
            appels = [p.function_call for p in (contenu.parts or []) if getattr(p, "function_call", None)]
            if not appels:
                return (reponse.text or "").strip() or "L'agent n'a pas rendu de compte rendu."
            resultats = []
            for fc in appels:
                self.etape += 1
                args = dict(fc.args or {})
                if fc.name == "terminer":
                    self.elements = list(args.get("elements") or [])
                    return str(args.get("resume", "")).strip() or "Tâche terminée."
                if self.arret.is_set():
                    return "Agent arrêté sur votre demande."
                _t1 = time.monotonic()
                _cible_avant = (self._refs.get(args.get("ref")) or {}).get("nom", "") if isinstance(args.get("ref"), int) else ""
                resultat = await self.outil(fc.name, args)
                _t2 = time.monotonic()
                vue = await self.vue()
                _cible = _cible_avant
                _detail = args.get("url") or args.get("texte") or args.get("option") or args.get("sens") or ""
                _u = urlsplit(vue["url"])
                print(f"[AGENT WEB] étape {self.etape} {fc.name} {('« ' + _cible[:40] + ' » ') if _cible else ''}{str(_detail)[:60]}-> {_u.hostname or ''}{_u.path[:50]}{('?' + _u.query[:60]) if _u.query else ''} "
                      f"({resultat[:50]}) | modèle {_t_modele:.1f} s, action {_t2 - _t1:.1f} s, page {time.monotonic() - _t2:.1f} s")
                if fenetre_sensible(f"{vue['titre']} {urlsplit(vue['url']).hostname or ''}"):
                    return "Je m'arrête : cette page est sensible (banque, coffre-fort ou mots de passe). Faites-le vous-même."
                self._image = None   # jamais de capture d'une page sensible (la tâche s'arrête juste au-dessus)
                if self._capture_demandee or resultat.startswith(_ECHECS):   # demandée, ou action qui vient d'échouer : l'agent voit la page au lieu de deviner
                    self._capture_demandee = False
                    self._image = await self._capturer()
                reste = MAX_ETAPES - self.etape
                if reste <= 8:
                    resultat += f" [Il te reste {reste} étapes : si tu n'as pas tout trouvé, appelle terminer maintenant avec ce que tu as appris.]"
                resultats.append((fc.name, resultat, vue_texte(vue, self.visites, self.notes, self.liste_filtree)))
                if self.etape % 5 == 0:
                    self._rapport(f"Agent web : étape {self.etape}, {urlsplit(vue['url']).hostname or ''}")
            tours.append((contenu, resultats))
        return await self._conclure(tache_complete, tours, "la limite d'étapes est atteinte")


def ancien_actif() -> bool:
    """Réglage `agent_web_ancien` (jarvis_config.json) : true = retour à l'ancien agent par captures d'écran."""
    from core import i18n
    try:
        with open(i18n._CONFIG, encoding="utf-8") as f:
            return bool(json.load(f).get("agent_web_ancien"))
    except Exception:
        return False


# ── point d'entrée pour JARVIS ────────────────────────────────────────────────────────────────────────────────────────────
_courant: AgentWeb | None = None
_liens_panneau: set = set()   # adresses affichées dans le panneau de résultats : seules celles-ci peuvent être ouvertes depuis le HUD
panneau_envoye = False   # True si le dernier compte rendu a eu son panneau (sinon le résolveur affiche une simple carte)


def _mots(t: str) -> set:
    return {m for m in re.findall(r"[a-z0-9]{3,}", t.lower())}


def _lien_reel(titre: str, lien: str, vus: dict) -> str:
    """Un lien du panneau doit avoir été VU : tel que donné par l'agent, sinon celui dont le texte ressemble le plus au titre (60 % des mots), sinon aucun."""
    if lien in vus:
        return lien if urlsplit(lien).scheme in ("http", "https") else ""
    voulus = list(_mots(titre))[:8]
    if not voulus:
        return ""
    meilleur, score = "", 0.0
    for url, nom in vus.items():
        s = len(set(voulus) & _mots(nom)) / len(voulus)
        if s > score:
            meilleur, score = url, s
    return meilleur if score >= 0.6 and urlsplit(meilleur).scheme in ("http", "https") else ""


def _panneau(tache: str, agent, duree_s: float) -> bool:
    """Envoie au HUD les résultats structurés (écran du cylindre). Les liens doivent pointer vers un site réellement visité."""
    lignes, _liens_panneau_neuf = [], set()
    for e in agent.elements[:5]:
        if not isinstance(e, dict):
            continue
        titre = str(e.get("titre", "")).strip()
        if not titre:
            continue
        lien = _lien_reel(titre, str(e.get("lien", "") or "").strip(), agent.liens_vus)
        if lien:
            _liens_panneau_neuf.add(lien)
        lignes.append({"t": titre[:90], "d": str(e.get("detail", "") or "")[:80], "v": str(e.get("prix", "") or "")[:24], "lien": lien or None, "etat": "on" if not lignes else None})
    if not lignes:
        return False
    _liens_panneau.clear()
    _liens_panneau.update(_liens_panneau_neuf)
    from core.web_bridge import diffuser_web_sync
    diffuser_web_sync({"action": "module_ecran", "categorie": "INTERNET", "sous": "Agent web", "titre": "AGENT WEB", "sous_titre": tache[:60], "lignes": lignes,
                       "pied": f"{agent.etape} étapes · {int(duree_s)} s · {(urlsplit(agent.adresse).hostname or '').removeprefix('www.')}", "duree_ms": 120000})
    return True


async def ouvrir_lien(url: str) -> bool:
    """Ouvre un lien du panneau de résultats (et rien d'autre), de préférence dans le navigateur de l'agent (onglet au premier plan : il est déjà ouvert, avec vos connexions),
    sinon dans le navigateur par défaut."""
    if url not in _liens_panneau:
        print(f"[AGENT WEB] Lien refusé (absent du panneau) : {url[:90]}")
        return False
    try:
        from module.visual_web_agent import get_visual_agent
        ctx = get_visual_agent().context
        if ctx is not None:
            page = await ctx.new_page()
            await page.goto(url, wait_until="domcontentloaded", timeout=15000)
            await page.bring_to_front()
            print(f"[AGENT WEB] Lien ouvert dans le navigateur de l'agent : {url[:90]}")
            return True
    except Exception as e:
        print(f"[AGENT WEB] Navigateur de l'agent indisponible ({type(e).__name__}) : repli sur le navigateur par défaut.")
    import webbrowser
    ok = webbrowser.open(url)
    if not ok:
        try:
            import os
            os.startfile(url)
            ok = True
        except OSError as e:
            print(f"[AGENT WEB] Ouverture du lien impossible : {e}")
    print(f"[AGENT WEB] Lien ouvert dans le navigateur par défaut : {url[:90]}")
    return ok
_precedent: dict = {}   # dernière tâche terminée (tâche, compte rendu, dernière page, notes, heure) : « prends ce rendez-vous », « le premier » y renvoient
DELAI_CONTEXTE_S = 1800


def _avec_contexte(tache: str) -> str:
    """Ajoute à la tâche le résultat de la précédente si elle est récente : sans lui, l'agent ne saurait pas de quel rendez-vous on parle."""
    if not _precedent or time.monotonic() - _precedent["t"] > DELAI_CONTEXTE_S:
        return tache
    p = _precedent
    notes = " | ".join(p["notes"]) if p["notes"] else "aucune"
    return (f"{tache}\n\nContexte : tâche précédente de l'utilisateur, il y a {int((time.monotonic() - p['t']) // 60)} min : « {p['tache'][:200]} ». "
            f"Compte rendu que tu lui as donné : « {p['resume'][:600]} ». Dernière page ouverte : {p['adresse']}. Tes notes d'alors : {notes}. "
            "Si la demande renvoie à ce résultat (« ce rendez-vous », « le premier », « celui-là »), c'est de lui qu'il s'agit : agis dessus directement, sans tout recommencer.")


async def lancer(tache: str) -> str | None:
    """Exécute la tâche avec l'agent. Rend le compte rendu à dire, ou None si l'agent ne peut pas démarrer (l'appelant retombe alors sur l'ancien agent)."""
    global _courant
    from module import studio
    if studio._courant is not None:
        return "Un agent est déjà en cours. Dites « arrête l'agent » pour l'interrompre."
    if _courant is not None:
        return "Un agent web est déjà en cours. Dites « arrête l'agent » pour l'interrompre."
    import core.shared as shared
    from core import audit_log
    from core.confirmation import demander_confirmation
    from core.interlocuteur import nom_virgule
    if not shared.gemini_actif or shared.client is None:
        return None
    try:
        from module.visual_web_agent import get_visual_agent
    except ImportError:
        return None
    visuel = get_visual_agent()
    visuel.slow_mo = 0
    visuel.proposer_connexions = True

    async def page():
        await visuel._start_browser()
        return visuel.page

    def rapport(texte):
        try:
            from core.web_bridge import diffuser_web_sync
            diffuser_web_sync({"action": "ctx_card", "title": "Agent web", "text": texte, "type": "info", "icon": "◈", "duration": 6000})
        except Exception:
            pass

    async def confirmer(question):
        return await demander_confirmation(None, question, timeout=60.0)   # 60 s : la réponse peut venir du téléphone

    modeles = [m for m in (shared.MODELS_LIST[1:2] + shared.MODELS_LIST[3:4] + shared.MODELS_LIST[:1]) if m]
    agent = AgentWeb(page, confirmer, rapport, client=shared.client, modeles=modeles)
    _courant = agent
    audit_log.consigner("agent_web_debut", tache=tache[:200])
    global panneau_envoye
    panneau_envoye = False
    _debut = time.monotonic()
    try:
        resultat = await agent.executer(_avec_contexte(tache))
    except Exception as e:
        import traceback
        print(f"[AGENT WEB] Erreur {type(e).__name__} : {e} | {' / '.join(traceback.format_exc()[-900:].splitlines())}")
        audit_log.consigner("agent_web_erreur", erreur=type(e).__name__)
        return f"L'agent web a rencontré une erreur ({type(e).__name__}){nom_virgule()}."
    finally:
        _courant = None
    _precedent.update(tache=tache, resume=resultat, adresse=agent.adresse, notes=list(agent.notes), t=time.monotonic())
    try:
        panneau_envoye = _panneau(tache, agent, time.monotonic() - _debut)
    except Exception as e:
        print(f"[AGENT WEB] Panneau non affiché : {e}")
    audit_log.consigner("agent_web_fin", etapes=agent.etape, jetons=agent.jetons, adresse=urlsplit(agent.adresse).hostname or "")
    from module import mv_sources
    mv_sources.alimenter("agent_web", f"Tâche web demandée : {tache[:200]}. Résultat : {resultat}")
    return resultat


def arreter() -> bool:
    """Interrompt l'agent en cours (à la prochaine étape). Rend True s'il y en avait un."""
    if _courant is None:
        return False
    _courant.arret.set()
    return True


def etat() -> str:
    if _courant is None:
        return ""
    return f"étape {_courant.etape} sur {urlsplit(_courant.adresse).hostname or 'une page'}"


async def tache_complete(tache: str) -> str:
    """Tâche web demandée par l'utilisateur : autorisation de lancer, nouvel agent, ancien agent en secours. Rend la phrase à dire.
    Commun à l'action `web_agent_task` de l'IA et à la phrase canonique du routeur d'intentions (« agent web : … »)."""
    from core.confirmation import demander_confirmation
    from core.interlocuteur import nom_virgule
    try:
        from module.visual_web_agent import _opera_ouvert
        ou = "dans votre navigateur ; Opera GX étant ouvert, je le ferme puis le rouvre pour utiliser vos connexions, vos onglets reviendront" if _opera_ouvert() else "dans votre navigateur Opera GX, avec vos connexions"
    except Exception:
        ou = "dans un navigateur"
    if not await demander_confirmation(None, f"Je lance l'agent web {ou}, pour : {tache[:140]}. Il vous demandera votre accord avant toute réservation ou validation."):
        return f"Agent annulé{nom_virgule()}."
    resultat = None if ancien_actif() else await lancer(tache)   # None = le nouvel agent ne peut pas démarrer
    if resultat is None:
        from module.visual_web_agent import run_visual_agent
        resultat = await run_visual_agent(tache)
    return resultat
