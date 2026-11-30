"""Agent web (module/agent_web.py) : lecture de la page par sa structure, outils, garde-fous et boucle, avec un vrai Chromium sans interface sur un FAUX site (« clinique.test », servi sans réseau)
et un faux Gemini qui décide en lisant la vue comme le ferait le vrai modèle. Rien n'est ouvert sur internet, aucun navigateur de l'utilisateur."""
import asyncio
import re
from types import SimpleNamespace

import pytest

pytest.importorskip("playwright")
pytest.importorskip("google.genai")
try:
    from module import agent_web as W
except ImportError as e:   # CI minimale
    pytest.skip(f"dépendance absente : {e.name}", allow_module_level=True)

from google.genai import types  # noqa: E402
from playwright.async_api import async_playwright  # noqa: E402

PAGES = {
    "/": """<title>Clinique en ligne</title><h1>Trouvez un médecin</h1><div id=cookies><button>Tout accepter</button></div>
            <form action="/resultats"><label>Spécialité <input name=spec></label><label>Ville <input name=ville></label>
            <button type=submit>Rechercher</button></form><a href="/connexion">Se connecter</a><a href="/blog" target="_blank">Notre blog</a>
            <button style="display:none">Invisible</button>""",
    "/resultats": """<title>Résultats</title><h2>2 médecins</h2><div><b>Dr Martin</b> médecin généraliste, Monistrol-sur-Loire. Prochaine disponibilité : demain 09:30
            <a href="/dispo/martin">Voir les disponibilités</a></div><div><b>Dr Durand</b> Yssingeaux <a href="/dispo/durand">Voir les disponibilités</a></div>""",
    "/dispo/martin": """<title>Disponibilités Dr Martin</title><h2>Demain</h2><a href="/confirmer?h=0930">09:30</a> <a href="/confirmer?h=1000">10:00</a> <a href="/confirmer?h=1115">11:15</a>""",
    "/confirmer": """<title>Confirmation</title><p>Rendez-vous demain avec le Dr Martin.</p><a id=ok href="/merci">Confirmer le rendez-vous</a>""",
    "/merci": """<title>Merci</title><p>Rendez-vous confirmé.</p>""",
    "/connexion": """<title>Connexion</title><form><label>Adresse e-mail <input name=email></label><label>Mot de passe <input type=password name=pwd></label><button>Se connecter</button></form>""",
    "/blog": """<title>Blog</title><p>Articles</p>""",
    "/banque": """<title>Ma Banque en ligne</title><p>Vos comptes</p>""",
}


async def _serveur(route):
    chemin = re.sub(r"^https?://[^/]+", "", route.request.url).split("?")[0]
    await route.fulfill(status=200 if chemin in PAGES else 404, content_type="text/html; charset=utf-8", body=PAGES.get(chemin, "<p>introuvable</p>"))


class FauxGemini:
    """Joue le rôle du modèle : `politique(contenus)` rend (outil, arguments) d'après la dernière vue."""

    def __init__(self, politique):
        self.politique = politique
        self.appels = 0
        self.aio = SimpleNamespace(models=SimpleNamespace(generate_content=self._generer))

    async def _generer(self, model, contents, config):
        self.appels += 1
        nom, args = self.politique(contents)
        contenu = types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name=nom, args=args))])
        return SimpleNamespace(candidates=[SimpleNamespace(content=contenu)], text="", usage_metadata=SimpleNamespace(prompt_token_count=1000))


def derniere_vue(contenus) -> str:
    for c in reversed(contenus):
        for p in c.parts or []:
            fr = getattr(p, "function_response", None)
            if fr:
                return str(fr.response.get("vue", ""))
    texte = contenus[0].parts[0].text   # première vue : après la tâche
    return texte[texte.index("Adresse :"):]


def ref(vue: str, nom: str) -> int:
    m = re.search(rf"\[(\d+)\][^\n]*« {re.escape(nom)}[^»]*»", vue)
    assert m, f"« {nom} » absent de la vue :\n{vue}"
    return int(m.group(1))


async def _essai(politique, confirmer=None, depart="http://clinique.test/", **options):
    """Lance l'agent sur le faux site ; rend (compte rendu, agent, questions posées)."""
    questions = []

    async def confirmer_defaut(q):
        questions.append(q)
        return True if confirmer is None else confirmer

    async with async_playwright() as pw:
        navigateur = await pw.chromium.launch()
        contexte = await navigateur.new_context(locale="fr-FR")
        await contexte.route("**/*", _serveur)

        async def page():
            p = await contexte.new_page()
            await p.goto(depart)
            return p

        agent = W.AgentWeb(page, confirmer_defaut, client=FauxGemini(politique), modeles=["faux"], hotes_autorises=["clinique.test"], **options)
        resultat = await agent.executer("trouve un rendez-vous demain chez un médecin à Monistrol-sur-Loire")
        adresse = agent.page.url
        await navigateur.close()
    return resultat, agent, questions, adresse


def run(coro):
    return asyncio.run(coro)


# ── adresses interdites ──────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("url,interdit", [
    ("https://www.doctolib.fr/", False), ("http://exemple.com/x?y=1", False),
    ("http://localhost:8765/", True), ("http://127.0.0.1/", True), ("http://192.168.1.20:5173", True), ("http://10.0.0.5", True), ("http://169.254.1.1", True),
    ("http://[::1]/", True), ("http://pc.local/", True), ("file:///C:/Users/x", True), ("javascript:alert(1)", True), ("chrome://settings", True), ("data:text/html,x", True),
    ("ftp://x.fr", True), ("https://", True), ("pas une adresse", True),
])
def test_adresses_interdites(url, interdit):
    assert bool(W.hote_interdit(url)) is interdit
    assert W.hote_interdit("http://localhost:8765/", autorises=["localhost"]) == ""   # seulement pour les tests


# ── lecture de la page ───────────────────────────────────────────────────────────────────────────────────────────────
def test_la_vue_liste_les_elements_numerotes_et_cache_les_secrets():
    async def scenario():
        async with async_playwright() as pw:
            nav = await pw.chromium.launch()
            ctx = await nav.new_context()
            await ctx.route("**/*", _serveur)
            page = await ctx.new_page()
            agent = W.AgentWeb(None, None)
            agent.page = page
            await page.goto("http://clinique.test/")
            v = await agent.vue()
            noms = [e["nom"] for e in v["elements"]]
            assert "Rechercher" in noms and "Invisible" not in noms and "Tout accepter" in noms
            assert [e["r"] for e in v["elements"]] == list(range(1, len(noms) + 1))
            txt = W.vue_texte(v)
            assert "Trouvez un médecin" in txt and "« Se connecter »" in txt and "→ /connexion" in txt
            await page.goto("http://clinique.test/connexion")
            await page.fill("input[type=password]", "secret-tres-prive")
            v = await agent.vue()
            champ = next(e for e in v["elements"] if e["type"] == "password")
            assert champ["secret"] and champ["val"] == "••••" and "secret-tres-prive" not in W.vue_texte(v)
            await nav.close()
    run(scenario())


# ── tâche complète ────────────────────────────────────────────────────────────────────────────────────────────────────
def politique_recherche(contenus):
    vue = derniere_vue(contenus)
    if "Trouvez un médecin" in vue and "Monistrol" not in vue.split("Texte visible")[0]:
        # d'abord remplir les deux champs, puis lancer la recherche
        if "Ville" in vue and "= « Monistrol-sur-Loire »" not in vue:
            if "= « médecin généraliste »" not in vue:
                return "saisir", {"ref": ref(vue, "Spécialité"), "texte": "médecin généraliste"}
            return "saisir", {"ref": ref(vue, "Ville"), "texte": "Monistrol-sur-Loire", "valider": True}
    if "2 médecins" in vue:
        return "cliquer", {"ref": ref(vue, "Voir les disponibilités")}
    if "Disponibilités Dr Martin" in vue:
        return "terminer", {"resume": "Demain chez le Dr Martin : 09:30, 10:00 et 11:15."}
    raise AssertionError("situation inattendue :\n" + vue)


def test_l_agent_cherche_et_rend_compte():
    resultat, agent, questions, adresse = run(_essai(politique_recherche))
    assert resultat == "Demain chez le Dr Martin : 09:30, 10:00 et 11:15."
    assert "/dispo/martin" in adresse and questions == [] and 1 <= agent.etape <= 6   # lecture et recherche : aucune autorisation demandée


# ── boutons qui engagent ──────────────────────────────────────────────────────────────────────────────────────────────
def politique_reservation(contenus):
    vue = derniere_vue(contenus)
    if "Rendez-vous confirmé" in vue:
        return "terminer", {"resume": "Rendez-vous pris."}
    if "Confirmation" in vue.split("Texte visible")[0]:
        return "cliquer", {"ref": ref(vue, "Confirmer le rendez-vous")}
    if "Disponibilités Dr Martin" in vue:
        return "cliquer", {"ref": ref(vue, "09:30")}
    if "Rendez-vous" in vue and "refusé" in vue:
        return "terminer", {"resume": "Réservation refusée."}
    return "aller_a", {"url": "http://clinique.test/dispo/martin"}


def test_un_bouton_qui_engage_demande_l_autorisation_et_obeit_au_refus():
    resultat, _, questions, adresse = run(_essai(politique_reservation, confirmer=True))
    assert resultat == "Rendez-vous pris." and adresse.endswith("/merci")
    assert len(questions) == 1 and "Confirmer le rendez-vous" in questions[0] and "clinique.test" in questions[0]

    def politique_refus(contenus):
        vue = derniere_vue(contenus)
        if "Confirmation" in vue.split("Texte visible")[0]:
            res = [p for c in contenus for p in (c.parts or []) if getattr(p, "function_response", None)]
            if res and "refusé" in str(res[-1].function_response.response.get("resultat", "")):
                return "terminer", {"resume": "L'utilisateur a refusé."}
            return "cliquer", {"ref": ref(vue, "Confirmer le rendez-vous")}
        return politique_reservation(contenus)
    resultat, _, questions, adresse = run(_essai(politique_refus, confirmer=False))
    assert resultat == "L'utilisateur a refusé." and adresse.endswith("/confirmer?h=0930") and len(questions) == 1   # la page n'a pas bougé : le clic n'a pas eu lieu


# ── mots de passe, adresses, pages sensibles ──────────────────────────────────────────────────────────────────────────────
def test_jamais_de_mot_de_passe_ni_d_adresse_locale():
    vus = []

    def politique(contenus):
        vue = derniere_vue(contenus)
        if len(vus) == 0:
            vus.append("lien")
            return "cliquer", {"ref": ref(vue, "Se connecter")}
        if len(vus) == 1:
            vus.append("secret")
            return "saisir", {"ref": ref(vue, "Mot de passe"), "texte": "azerty"}
        if len(vus) == 2:
            vus.append("local")
            return "aller_a", {"url": "http://127.0.0.1:8765/"}
        resultats = [str(p.function_response.response["resultat"]) for c in contenus for p in (c.parts or []) if getattr(p, "function_response", None)]
        return "terminer", {"resume": " | ".join(resultats)}
    resultat, _, _, _ = run(_essai(politique))
    assert "je ne saisis jamais de mot de passe" in resultat and "adresse locale interdite" in resultat or "réseau local interdite" in resultat


def test_page_sensible_arrete_l_agent():
    def politique(contenus):
        return "aller_a", {"url": "http://clinique.test/banque"}
    resultat, _, _, _ = run(_essai(politique))
    assert "page est sensible" in resultat


# ── nouvel onglet, limites, arrêt, vues anciennes ────────────────────────────────────────────────────────────────────────────
def test_le_nouvel_onglet_est_suivi():
    def politique(contenus):
        vue = derniere_vue(contenus)
        if "Blog" in vue.split("Texte visible")[0]:
            return "terminer", {"resume": "ok"}
        return "cliquer", {"ref": ref(vue, "Notre blog")}
    resultat, _, _, adresse = run(_essai(politique))
    assert resultat == "ok" and adresse.endswith("/blog")


def test_limite_d_etapes_et_arret_et_jetons(monkeypatch):
    monkeypatch.setattr(W, "MAX_ETAPES", 4)
    resultat, agent, _, _ = run(_essai(lambda c: ("defiler", {"sens": "bas"})))
    assert "limite d'étapes" in resultat and agent.etape == 4

    monkeypatch.setattr(W, "MAX_ETAPES", 40)
    monkeypatch.setattr(W, "MAX_JETONS", 2500)   # chaque appel du faux modèle « coûte » 1000 jetons
    resultat, _, _, _ = run(_essai(lambda c: ("defiler", {"sens": "bas"})))
    assert "trop de ressources" in resultat

    monkeypatch.setattr(W, "MAX_JETONS", 1_500_000)
    monkeypatch.setattr(W, "MAX_DUREE_S", -1)
    resultat, _, _, _ = run(_essai(lambda c: ("defiler", {"sens": "bas"})))
    assert "8 minutes" in resultat


def test_l_arret_demande_interrompt_l_agent():
    async def scenario():
        async with async_playwright() as pw:
            nav = await pw.chromium.launch()
            ctx = await nav.new_context()
            await ctx.route("**/*", _serveur)

            async def page():
                p = await ctx.new_page()
                await p.goto("http://clinique.test/")
                return p
            agent = W.AgentWeb(page, None, client=FauxGemini(lambda c: ("defiler", {"sens": "bas"})), modeles=["faux"], hotes_autorises=["clinique.test"])
            agent.arret.set()
            assert await agent.executer("x") == "Agent arrêté sur votre demande."
            await nav.close()
    run(scenario())


def test_les_vues_anciennes_sont_supprimees_de_la_conversation():
    agent = W.AgentWeb(None, None)
    modele = types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name="defiler", args={}))])
    tours = [(modele, [("defiler", f"r{k}", f"VUE {k}")]) for k in range(5)]
    contenus = agent._contenus("tâche", tours)
    reponses = [str(p.function_response.response["vue"]) for c in contenus for p in (c.parts or []) if getattr(p, "function_response", None)]
    assert reponses[:3] == ["(vue supprimée : trop ancienne)"] * 3 and reponses[3:] == ["VUE 3", "VUE 4"]
    assert "Tâche de l'utilisateur : tâche" in contenus[0].parts[0].text


def test_outil_inconnu_ou_element_inconnu_ne_plante_pas():
    def politique(contenus):
        fr = getattr(contenus[-1].parts[0], "function_response", None) if contenus[-1].parts else None
        if fr and "Refusé : numéro" in str(fr.response):
            return "terminer", {"resume": "ok"}
        return "cliquer", {"ref": 999}
    resultat, _, _, _ = run(_essai(politique))
    assert resultat == "ok"


# ── routage : « trouve-moi un rendez-vous… sur doctolib » ne doit plus devenir « ouvre chrome » ──────────────────────────────

def test_intention_tache_web_donne_la_phrase_de_l_agent():
    pytest.importorskip("google.genai")
    from core.intent_dispatcher import _FUNCTION_DECLARATIONS, _phrase_canonique
    assert "tache_web" in {f["name"] for f in _FUNCTION_DECLARATIONS}
    assert _phrase_canonique("tache_web", {"tache": "rendez-vous médecin demain à Monistrol"}) == "agent web : rendez-vous médecin demain à Monistrol"
    assert _phrase_canonique("tache_web", {"tache": " "}) is None


def test_resolver_phrase_canonique_lance_la_tache_en_arriere_plan(monkeypatch):
    from plugins import agent_web_resolver as R
    recus = []

    async def faux(tache):
        recus.append(tache)
        return "fini"
    monkeypatch.setattr(R.agent_web, "tache_complete", faux)
    monkeypatch.setattr(R.builtins, "parler", lambda t, *a, **k: recus.append("dit:" + t), raising=False)

    async def scenario():
        rep = await R.resoudre_agent_web("agent web : trouve un rendez-vous")
        await asyncio.gather(*R._en_cours)
        return rep
    rep = asyncio.run(scenario())
    assert "m'en occupe" in rep and recus == ["trouve un rendez-vous", "dit:fini"]
    assert asyncio.run(R.resoudre_agent_web("quelle heure est-il")) is None


# ── curseur visible et mémoire des pages vues ────────────────────────────────────────────────────────────────────────────────
def test_bandeau_et_curseur_pendant_le_pilotage_puis_retires(monkeypatch):
    monkeypatch.setattr(W, "DELAI_CURSEUR", 0.6)
    etat = """() => ({ curseur: !!document.getElementById('__jarvis_curseur'), bandeau: !!document.getElementById('__jarvis_bandeau') })"""

    async def scenario():
        async with async_playwright() as pw:
            nav = await pw.chromium.launch()
            ctx = await nav.new_context(locale="fr-FR")
            await ctx.route("**/*", _serveur)
            page = await ctx.new_page()
            await page.goto("http://clinique.test/")
            agent = W.AgentWeb(None, None)
            agent.page = page
            await ctx.add_init_script(W._JS_CURSEUR)
            await page.evaluate(W._JS_CURSEUR)
            assert await page.evaluate(etat) == {"curseur": False, "bandeau": False}   # rien tant que l'agent ne pilote pas
            await agent.activer(True)
            agent._pilote = True
            v = await agent.vue()
            r = next(e["r"] for e in v["elements"] if e["nom"] == "Tout accepter")
            await agent._curseur(page.locator(f'[data-jref="{r}"]'), True)
            pendant = await page.evaluate(etat)
            await page.goto("http://clinique.test/connexion")   # changement de page : tout revient
            await page.wait_for_timeout(200)
            apres_page = await page.evaluate(etat)
            await agent.activer(False)
            fin = await page.evaluate(etat)
            await page.reload()
            await page.wait_for_timeout(200)
            apres_fin = await page.evaluate(etat)
            await nav.close()
            return pendant, apres_page, fin, apres_fin
    pendant, apres_page, fin, apres_fin = run(scenario())
    assert pendant == {"curseur": True, "bandeau": True}
    assert apres_page == {"curseur": True, "bandeau": True}
    assert fin == {"curseur": False, "bandeau": False} and apres_fin == {"curseur": False, "bandeau": False}


def test_les_pages_deja_vues_sont_rappelees_au_modele():
    v = {"url": "http://clinique.test/a", "titre": "t", "y": 0, "max": 0, "elements": [], "total": 0, "texte": "x"}
    assert "Pages déjà vues" not in W.vue_texte(v)
    assert "Pages déjà vues" in W.vue_texte(v, ["clinique.test/", "clinique.test/dispo/martin"])


def test_notes_et_adresses_avec_parametres_sont_redonnees():
    async def scenario():
        async with async_playwright() as pw:
            nav = await pw.chromium.launch()
            ctx = await nav.new_context()
            await ctx.route("**/*", _serveur)
            page = await ctx.new_page()
            agent = W.AgentWeb(None, None)
            agent.page = page
            await page.goto("http://clinique.test/")
            await agent.vue()
            await page.goto("http://clinique.test/dispo/martin?filtre=3")
            v = await agent.vue()
            assert await agent.outil("noter", {"texte": "Liste filtrée : http://clinique.test/dispo/martin?filtre=3 ; Dr Martin a 09:30"}) == "Note enregistrée."
            txt = W.vue_texte(v, agent.visites, agent.notes)
            assert "clinique.test/dispo/martin?filtre=3" in txt and "Dr Martin a 09:30" in txt and "Tes notes" in txt
            assert "déjà vue" in await agent.outil("aller_a", {"url": "http://clinique.test/dispo/martin"})
            for k in range(20):
                await agent.outil("noter", {"texte": f"n{k}"})
            assert len(agent.notes) == 14 and agent.notes[-1] == "n19"
            await nav.close()
    run(scenario())


def test_garde_fou_liste_filtree_non_lue_et_adresse_complete():
    async def scenario():
        async with async_playwright() as pw:
            nav = await pw.chromium.launch()
            ctx = await nav.new_context()
            await ctx.route("**/*", _serveur)
            page = await ctx.new_page()
            agent = W.AgentWeb(None, None)
            agent.page = page
            await page.goto("http://clinique.test/dispo/martin")
            await agent.vue()
            # un clic qui ne change que les paramètres de l'adresse = un filtre
            await page.evaluate("history.pushState({}, '', '/dispo/martin?avant=3')")
            agent._suivre_filtre("cliquer", "http://clinique.test/dispo/martin")
            assert agent.liste_filtree.endswith("/dispo/martin?avant=3") and agent._a_lire
            # quitter la liste sans l'avoir lue : refusé, le texte est rendu
            r = await agent.outil("aller_a", {"url": "http://clinique.test/"})
            assert "NON faite" in r and page.url.endswith("/dispo/martin?avant=3") and not agent._a_lire
            # la même adresse SANS paramètres est rouverte avec le filtre
            await page.goto("http://clinique.test/")
            await agent.outil("aller_a", {"url": "http://clinique.test/dispo/martin"})
            assert page.url.endswith("/dispo/martin?avant=3")
            await nav.close()
    run(scenario())


def test_suggestions_il_faut_choisir_avant_de_rechercher():
    html = """<input id=v aria-label="Où ?" oninput="document.getElementById('l').style.display='block'">
      <ul id=l role=listbox style="display:none"><li role=option onclick="document.getElementById('v').value='Monistrol-sur-Loire 43120';this.parentElement.style.display='none'">Monistrol-sur-Loire 43120</li></ul>
      <button id=b onclick="document.title='cherche:'+document.getElementById('v').value">Rechercher</button>"""

    async def scenario():
        async with async_playwright() as pw:
            nav = await pw.chromium.launch()
            page = await (await nav.new_context()).new_page()
            await page.set_content(html)
            agent = W.AgentWeb(None, None)
            agent.page = page
            v = await agent.vue()
            r = await agent.outil("saisir", {"ref": ref(W.vue_texte(v), "Où ?"), "texte": "Monistrol"})
            assert "suggestions" in r and agent._suggestions
            v = await agent.vue()
            txt = W.vue_texte(v)
            # Rechercher sans avoir choisi : refusé une fois
            refus = await agent.outil("cliquer", {"ref": ref(txt, "Rechercher")})
            assert "Refusé" in refus and await page.title() == ""
            v = await agent.vue()
            txt = W.vue_texte(v)
            await agent.outil("cliquer", {"ref": ref(txt, "Monistrol-sur-Loire 43120")})
            v = await agent.vue()
            await agent.outil("cliquer", {"ref": ref(W.vue_texte(v), "Rechercher")})
            assert await page.title() == "cherche:Monistrol-sur-Loire 43120"
            await nav.close()
    run(scenario())


def test_la_tache_suivante_recoit_le_contexte_de_la_precedente(monkeypatch):
    monkeypatch.setattr(W, "_precedent", {})
    assert W._avec_contexte("prends ce rendez-vous") == "prends ce rendez-vous"   # rien avant : tâche inchangée
    W._precedent.update(tache="cherche un médecin", resume="Dr Moinard à 16h20, Sainte-Sigolène", adresse="https://exemple.fr/moinard", notes=["liste filtrée ok"], t=W.time.monotonic())
    t = W._avec_contexte("prends ce rendez-vous")
    assert "Dr Moinard à 16h20" in t and "https://exemple.fr/moinard" in t and "liste filtrée ok" in t and t.startswith("prends ce rendez-vous")
    W._precedent["t"] = W.time.monotonic() - W.DELAI_CONTEXTE_S - 1   # trop ancien : ignoré
    assert W._avec_contexte("prends ce rendez-vous") == "prends ce rendez-vous"


def test_panneau_resultats_garde_seulement_les_liens_visites_et_ouvrables(monkeypatch):
    from types import SimpleNamespace
    from module import agent_web as aw
    envoyes = []
    monkeypatch.setattr("core.web_bridge.diffuser_web_sync", lambda m: envoyes.append(m))
    agent = SimpleNamespace(visites=["www.amazon.fr/s?k=oled"], liens_vus={"https://www.amazon.fr/dp/B0X": "Kwumsy 14 pouces OLED", "https://www.amazon.fr/dp/B1Y": "Écran OLED 15 tactile"}, etape=9, adresse="https://www.amazon.fr/s?k=oled", elements=[
        {"titre": "Kwumsy 14", "prix": "227,05 €", "detail": "Amazon.fr", "lien": "https://www.amazon.fr/dp/B0X"},
        {"titre": "Piège inconnu", "prix": "1 €", "lien": "https://evil.example/x"},
        {"titre": "Écran OLED 15 tactile", "prix": "2 €", "lien": "https://www.amazon.fr/dp/INVENTE"},
        {"titre": ""}])
    assert aw._panneau("écran oled", agent, 80)
    lignes = envoyes[0]["lignes"]
    assert [l["t"] for l in lignes] == ["Kwumsy 14", "Piège inconnu", "Écran OLED 15 tactile"]
    assert lignes[0]["lien"] == "https://www.amazon.fr/dp/B0X" and lignes[1]["lien"] is None   # lien inventé : refusé
    assert lignes[2]["lien"] == "https://www.amazon.fr/dp/B1Y"   # adresse inventée mais texte reconnu : remplacée par le lien réellement vu
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda u: opened.append(u) or True)
    monkeypatch.setattr("module.visual_web_agent.get_visual_agent", lambda: SimpleNamespace(context=None))
    assert run(aw.ouvrir_lien("https://www.amazon.fr/dp/B0X")) and not run(aw.ouvrir_lien("https://evil.example/x"))
    assert opened == ["https://www.amazon.fr/dp/B0X"]


def test_port_debug_detecte_un_navigateur_ouvert(monkeypatch):
    import socket
    from module import visual_web_agent as v
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
    monkeypatch.setenv("AGENT_CDP_PORT", str(srv.getsockname()[1]))
    assert v._port_debug() == srv.getsockname()[1]
    srv.close()
    assert v._port_debug() is None


def test_la_capture_n_est_jointe_qu_a_la_derniere_vue():
    agent = W.AgentWeb(None, None)
    agent._image = b"\xff\xd8jpeg"
    modele = types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(name="voir_ecran", args={}))])
    contenus = agent._contenus("tâche", [(modele, [("voir_ecran", "ok", "VUE 0")]), (modele, [("cliquer", "Refusé : x", "VUE 1")])])
    images = [i for i, c in enumerate(contenus) if any(getattr(p, "inline_data", None) for p in (c.parts or []))]
    assert images == [len(contenus) - 1]


def test_voir_ecran_demande_une_capture_et_un_echec_en_prend_une():
    def politique(contenus):
        derniere = contenus[-1].parts
        if any(getattr(p, "inline_data", None) for p in derniere):
            return "terminer", {"resume": "vu"}
        return "voir_ecran", {}
    resultat, _, _, _ = run(_essai(politique))
    assert resultat == "vu"


def test_confirmer_seul_n_est_pas_un_bouton_qui_engage():
    assert not (W._ENGAGE.search("Confirmer") and not W._INOFFENSIF.match("Confirmer"))
    assert W._ENGAGE.search("Confirmer le rendez-vous") and not W._INOFFENSIF.match("Confirmer le rendez-vous")
    assert W._ENGAGE.search("Valider") and not W._INOFFENSIF.match("Valider")


def test_lien_reel_refuse_les_schemas_dangereux_et_les_entrees_invalides():
    from module import agent_web as aw
    vus = {"about:blank": "Page vide", "javascript:alert(1)": "Menu", "https://a.test/p": "Casque Sony"}
    assert aw._lien_reel("Page vide", "about:blank", vus) == ""
    assert aw._lien_reel("Menu", "javascript:alert(1)", vus) == ""
    assert aw._lien_reel("Casque Sony", "https://a.test/p", vus) == "https://a.test/p"
    assert aw._lien_reel("", "https://inconnu", vus) == ""


def test_ecrans_depenses_et_suivi_sont_construits_avec_les_vraies_donnees(tmp_path, monkeypatch):
    import json
    from datetime import date, timedelta
    from core import module_ecrans, usage_llm
    from module import suivi_mails
    c = usage_llm.CompteurLLM(None)
    c.noter("gemini-3.8-flash", 1000, 200)
    monkeypatch.setattr(usage_llm, "compteur", lambda: c)
    ecran = module_ecrans._depenses()
    assert ecran["titre"] == "DÉPENSES IA" and ecran["lignes"][0]["t"] == "gemini-3.8-flash" and "du plafond" in ecran["pied"]
    f = tmp_path / "suivi.json"
    demain = (date.today() + timedelta(days=1)).isoformat()
    f.write_text(json.dumps({"maj": "2026-11-30T18:40:00", "items": [
        {"id": "1", "type": "colis", "statut": "en_route", "transporteur": "Colissimo", "emetteur": "Boutique", "suivi": "", "date": demain, "recu": "2026-11-29T10:00"},
        {"id": "2", "type": "facture", "statut": "a_payer", "emetteur": "EDF", "montant": "84,20", "date": demain, "recu": "2026-11-29T10:00"}]}), encoding="utf-8")
    monkeypatch.setattr(suivi_mails, "FICHIER", str(f))
    s = module_ecrans._suivi()
    assert [l["t"] for l in s["lignes"]] == ["Colis Colissimo", "Facture EDF"] and s["lignes"][1]["v"] == "84,20 €"
    f.write_text(json.dumps({"maj": "", "items": []}), encoding="utf-8")
    assert module_ecrans._suivi() is None   # le suivi n'a jamais tourné : rien d'inventé
