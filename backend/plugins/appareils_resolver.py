"""appareils_resolver.py — « active l'accès téléphone », « appaire mon téléphone » (QR code), « mes appareils appairés », « révoque le téléphone … »,
« donne l'accès complet au téléphone », « active le HTTPS Tailscale » (core/appareils.py, core/acces_reseau.py). Refusé à l'invité : un téléphone qui n'a pas les droits complets ne peut pas s'en donner."""
import asyncio
import builtins
import re
import unicodedata

from core import acces_reseau, appareils
from core.interlocuteur import nom_virgule


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")


_APPAREIL = r"(?:telephone|mobile|tablette|appareil)"
_ACCES = re.compile(rf"\b(?:acces|connexion)s?\b.{{0,25}}\b{_APPAREIL}s?\b")
_COUPER = re.compile(r"\b(?:desactive|coupe|ferme|bloque|arrete)\b")
_ACTIVER = re.compile(r"\b(?:active|autorise|ouvre)\b")
_APPAIRER = re.compile(rf"\b(?:appaire|appairer|jumelle|associe|ajoute|connecte)\b.{{0,20}}\b{_APPAREIL}\b")
_LISTER = re.compile(rf"\b{_APPAREIL}s?\b.{{0,25}}\b(?:appaires?|autorises?)\b|\bappareils? (?:appaires?|autorises?)\b")
_REVOQUER = re.compile(rf"\b(?:revoque|oublie|supprime|deconnecte)\b\s+(?:l'|le |la )?({_APPAREIL}\b.*|\w.*)")
_COMPLET = re.compile(r"\b(donne|accorde|retire|enleve)\b.{0,12}\bacces complet\b\s*(?:a|au|de|du)?\s*(.*)")
_HTTPS = re.compile(r"\btailscale\b.{0,25}\bhttps\b|\bhttps\b.{0,25}\btailscale\b")


def _choisir(texte: str, liste: list):
    """L'appareil désigné dans le reste de la phrase : par son nom, ou le seul appareil s'il n'y en a qu'un et qu'on dit « le téléphone »."""
    t = _norm(texte).strip(" .")
    par_nom = [a for a in liste if _norm(a["nom"]) in t or (t and t in _norm(a["nom"]))]
    if len(par_nom) == 1:
        return par_nom[0]
    if not par_nom and len(liste) == 1 and re.search(rf"\b{_APPAREIL}\b", t):
        return liste[0]
    return None


def _carte_redemarrage(texte: str) -> None:
    try:
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync({"action": "ctx_card", "title": "Accès téléphone", "text": texte, "type": "info", "icon": "◈", "duration": 30000,
                           "bouton": {"libelle": "Redémarrer", "type": "restart"}})
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("plugins/appareils_resolver.py:43", _exc_silencieuse)


async def _appairer() -> str:
    try:
        from core import remote_control as RC
    except ImportError:   # bibliothèque de chiffrement absente : pas de Remote Control
        RC = None
    options = []   # (libellé, adresse affichée, fabrique du lien d'appairage)
    if RC is not None and RC.actif() and RC.relais():
        options.append(("Remote Control (partout)", RC.relais(), RC.url_appairage))
    if appareils.acces_actif():
        for lib, base in await asyncio.to_thread(acces_reseau.adresses):
            options.append((lib, base, lambda c, b=base: acces_reseau.url_appairage(b, c)))
    if not options:
        if appareils.acces_actif():
            return f"Je ne trouve aucune adresse réseau pour ce PC{nom_virgule()}. Vérifiez la connexion au wifi."
        return f"L'accès téléphone est désactivé{nom_virgule()}. Dites « active l'accès téléphone » puis redémarrez JARVIS, ou « active le Remote Control »."
    code = appareils.nouveau_code()
    libelle, base, faire = options[0]
    url = faire(code)
    autres = "".join(f" {lib} : {b}" for lib, b, _ in options[1:])
    lien = f"  ·  lien : {url}" if libelle.startswith("Remote") else ""
    legende = f"{libelle} : {base}  ·  code {code[:4]} {code[4:]}  ·  valable 2 min{lien}" + (f"  ·  Autres adresses :{autres}" if autres else "")
    try:
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync({"action": "display_image", "url": acces_reseau.qr_uri(url), "prompt": legende})
    except Exception as e:
        return f"Je n'ai pas pu fabriquer le QR code ({type(e).__name__}){nom_virgule()}. Adresse : {url}"
    securite = "" if libelle.startswith(("Tailscale", "Remote")) else " Hors de la maison, il faudra Tailscale ou le Remote Control."
    return f"Scannez le QR code avec l'appareil photo de votre téléphone{nom_virgule()}. Il est valable deux minutes.{securite}"


_REMOTE = re.compile(r"\b(?:remote control|controle a distance)\b")
_RELAIS = re.compile(r"\b(?:configure|definis|regle|change)\b.{0,12}\brelais\b")


async def _remote(t: str, cmd: str):
    """Commandes du Remote Control (core/remote_control.py) : activer, couper, état, adresse du relais."""
    m = _RELAIS.search(t)
    if not m and not _REMOTE.search(t):
        return None   # le module (et sa bibliothèque de chiffrement) ne se charge que pour ces phrases
    from core import remote_control as RC
    if m:
        url = re.search(r"https?://\S+", cmd)
        if not url or not RC.definir_relais(url.group(0).rstrip(".,;")):
            return f"Je n'ai pas compris l'adresse du relais{nom_virgule()} : elle doit commencer par https://."
        if RC.actif():
            RC.arreter()
            RC.lancer()
        return f"Relais enregistré{nom_virgule()}. Dites « active le Remote Control » pour le connecter."
    if _COUPER.search(t):
        RC.definir_actif(False)
        RC.arreter()
        return f"Remote Control désactivé{nom_virgule()} : le PC ne se connecte plus au relais."
    if _ACTIVER.search(t):
        if not RC.relais():
            return f"Indiquez d'abord l'adresse de votre relais{nom_virgule()} : « configure le relais https://… »."
        RC.definir_actif(True)
        RC.lancer()
        return f"Remote Control activé{nom_virgule()}. Dites « appaire mon téléphone » pour relier un navigateur."
    e = RC.ETAT
    if not RC.actif():
        return f"Le Remote Control est désactivé{nom_virgule()}."
    if e["connecte"]:
        n = e["navigateurs"]
        return f"Le Remote Control est connecté au relais{nom_virgule()}, {n} navigateur{'s' if n > 1 else ''} en ligne."
    return f"Le Remote Control est activé mais le relais est injoignable{nom_virgule()}." + (f" ({e['erreur']})" if e["erreur"] else "")


async def resoudre_appareils(cmd: str):
    t = _norm(cmd.strip())
    reponse = await _remote(t, cmd)
    if reponse:
        return reponse
    if _HTTPS.search(t) and re.search(r"\b(?:active|configure|publie|installe|mets)\b", t):
        ts = await asyncio.to_thread(acces_reseau.tailscale)
        if not ts:
            return f"Tailscale n'est pas installé ou pas connecté sur ce PC{nom_virgule()}."
        from core.confirmation import demander_confirmation
        if not await demander_confirmation(None, "Publier JARVIS en HTTPS sur votre réseau Tailscale (commande « tailscale serve ») ?"):
            return f"D'accord{nom_virgule()}, je ne touche pas à Tailscale."
        ok, msg = await asyncio.to_thread(acces_reseau.activer_https_tailscale)
        return f"JARVIS est publié en HTTPS sur votre réseau Tailscale{nom_virgule()}." if ok else f"Tailscale a refusé : {msg}"
    if _ACCES.search(t) and (_COUPER.search(t) or _ACTIVER.search(t)):
        actif = not _COUPER.search(t)
        appareils.definir_acces(actif)
        texte = ("Accès téléphone activé : le port s'ouvre au réseau local au prochain démarrage, avec un jeton obligatoire pour chaque appareil. Redémarrez JARVIS."
                 if actif else "Accès téléphone désactivé : le port se referme au prochain démarrage. Redémarrez JARVIS.")
        _carte_redemarrage(texte)
        return texte
    if _APPAIRER.search(t):
        return await _appairer()
    if _LISTER.search(t):
        liste = appareils.lister()
        if not liste:
            return f"Aucun appareil n'est appairé{nom_virgule()}."
        morceaux = [f"{a['nom']}{' (accès complet)' if a.get('complet') else ''}" for a in liste]
        return f"{len(liste)} appareil{'s' if len(liste) > 1 else ''} appairé{'s' if len(liste) > 1 else ''} : " + ", ".join(morceaux) + "."
    m = _COMPLET.search(t)
    if m:
        donne = m.group(1) in ("donne", "accorde")
        a = _choisir(m.group(2), appareils.lister())
        if not a:
            return f"Je ne vois pas de quel appareil vous parlez{nom_virgule()}. Dites « mes appareils appairés » pour les lister."
        if donne:
            from core.confirmation import demander_confirmation
            if not await demander_confirmation(None, f"Donner à « {a['nom']} » les mêmes droits que le clavier du PC (fichiers, mails, extinction…) ?"):
                return f"D'accord{nom_virgule()}, les droits de « {a['nom']} » ne changent pas."
        appareils.definir_complet(a["id"], donne)
        return f"« {a['nom']} » a maintenant l'accès complet{nom_virgule()}." if donne else f"« {a['nom']} » est de nouveau limité{nom_virgule()}."
    m = _REVOQUER.search(t)
    if m and (re.search(r"\brevoque\b", t) or re.search(rf"\b{_APPAREIL}\b", t)):
        a = _choisir(m.group(1), appareils.lister())
        if a:
            appareils.revoquer(a["id"])
            return f"« {a['nom']} » est révoqué{nom_virgule()} : son jeton ne fonctionne plus."
        if re.search(rf"\b{_APPAREIL}\b.*\b(?:appaire|autorise)", t):
            return f"Je ne vois pas de quel appareil vous parlez{nom_virgule()}."
    return None


builtins.resoudre_appareils = resoudre_appareils
