"""atelier_resolver.py — Atelier 3D (module/atelier.py) : « modélise-moi un … », « fais-moi … en 3D », « scanne cet objet », « modifie la pièce : … »,
« reviens à la version 2 », « exporte la pièce », « ouvre / ferme / arrête l'atelier ».
Refusé à l'invité ; jamais pendant l'agent PC ou le studio."""
import asyncio
import builtins
import re
import unicodedata

from core import parole
from core.interlocuteur import nom_virgule
from module import atelier


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")


# Formules de politesse retirées en tête (« peux-tu me… », « je voudrais que tu… ») puis en fin de phrase
_POLI = re.compile(r"^\s*(?:(?:(?:hey|dis|ok)\s+)?jarvis\b[\s,]*|(?:s'il (?:te|vous) plait|stp)\b[\s,]*|(?:est-ce que\s+)?(?:tu peux|peux[- ]tu|pourrais[- ]tu|tu pourrais|vous pouvez|pouvez[- ]vous|je voudrais que tu|j'aimerais que tu|je veux que tu|j'aimerais|je voudrais|je veux(?=\s+modelis))\s+)")
_FIN = re.compile(r"(?:[\s,]+(?:s'il (?:te|vous) plait|stp))?[\s.!?]*$")
_MODELISE = re.compile(r"^(?P<moi>me\s+)?modelis(?:e|es|ez|er)(?P<moi2>[\s-]+moi)?\s+(?P<objet>.+)$")
# « modélise la situation » n'est pas une pièce : sans « -moi / me », « le / la / ce » n'est accepté que devant un mot de pièce
_OBJET = re.compile(r"^(?:un|une|des|mon|ma|mes|deux|trois|quatre|cinq|six|\d+)\b|^(?:(?:le|la|ce|cette)\s+|l')(?:piece|support|boitier|objet)\b")
_ARTICLE = re.compile(r"^(?:le|la|les|ce|cette)\b|^l'")
_CREE_3D = re.compile(r"^(?:me\s+)?(?:fais|faire|cree|creer|genere|generer|dessine|dessiner|concois|concevoir|fabrique|fabriquer|realise|realiser)(?:[\s-]+moi)?\s+(?P<objet>(?:un|une|des)\s+.+)$")
_EST_3D = re.compile(r"^(?:un|une)\s+(?:(?:modele|piece|objet|fichier)\s+(?:3d|stl)\b|stl\b|modelisation\b)|\b(?:en 3d|en trois dimensions)$")
_PAS_3D = re.compile(r"^\S+(?:\s+\S+){0,2}?\s+(?:image|photo|illustration|affiche|dessin|animation|video|site|page|carte|vue|jeu|rendu|plan)\b")
# « je voudrais un support en 3D » : pas de verbe de création, mais la demande est claire
_VEUX = re.compile(r"(?:je voudrais|j'aimerais|je veux|il me faut|j'ai besoin d')\s*(?:avoir\s+)?(?P<objet>(?:un|une|des)\s+.+)$")
_PREFIXE_3D = re.compile(r"^(?:un|une)\s+(?:(?:modele|fichier)\s+(?:3d|stl)|stl|modelisation(?:\s+3d)?)\s+(?:(?:de|du|pour)\s+|d')")
_PUIS_MODELISE = re.compile(r"^(?P<objet>.*\b3d\b.*?),\s*modelise[\s-](?:le|la)(?:[\s-]moi)?$")
_SCAN = re.compile(r"^(?:me\s+)?(?:scan|scanne|scanner|numerise|numeriser)(?:[\s-]+moi)?\s+(?:(?:cet|cette|ce|mon|ma)\s+(?:objet|piece)\b|l'\s*(?:objet|piece)\b|ca en 3d\b)|^regarde ce que je te montre$")
_SCAN_ORGA = re.compile(r"^(?:me\s+)?(?:scan|scanne|scanner|numerise|numeriser|modelise|modeliser)(?:[\s-]+moi)?\s+(?:cet objet|cette piece|ca|l'objet|cette figurine|cette peluche)\s+(?:en\s+(?:organique|forme libre|detail|une\s+(?:seule\s+)?photo)|(?:par|avec|a partir d'|d'apres)\s*(?:une\s+|1\s+)?(?:seule\s+)?photo|avec l'ia)$")
_PHOTO_3D = re.compile(r"^(?:transforme|convertis|fais)(?:[\s-]+moi)?\s+(?:cette photo|ca|une photo)\s+en\s+(?:modele\s+)?3d$")
_CANON = re.compile(r"^\s*atelier\s*:\s*(?P<objet>.+)$", re.S)   # phrase canonique (routeur d'intentions, action atelier_task)
_ARRETE = re.compile(r"^(?:arrete|stoppe|stop|coupe|annule|interromps)\s+(?:l'\s*atelier|la modelisation|le scan)(?: 3d| en cours)?$")
# Pièce en cours seulement
_MODIFIE = re.compile(r"^(?:modifie|change|corrige|ajuste)\s+(?:la piece|le modele(?: 3d)?)(?:\s*[:,]\s*|\s+(?!de\b|d'))(?P<objet>.+)$")
_AJUSTE = re.compile(r"^(?P<objet>(?:(?:agrandis|reduis|retrecis|epaissis|affine|allonge|raccourcis|elargis|arrondis|perce)(?:[\s-]+moi)?|rends)\s+(?:la piece|le modele)\b.*|(?:agrandis|reduis|retrecis|epaissis|affine|allonge|raccourcis|elargis|arrondis)-l[ae]\b.*|fais-l[ae] plus \w+|(?:ajoute|enleve|retire)\s+.+\s+(?:a|sur|dans|de)\s+(?:la piece|le modele))$")
_VERSION = re.compile(r"^(?:reviens?|revenir|retourne)\s+(?:a|en arriere a)\s+la\s+version\s+(?P<v>\d{1,3}|precedente|d'avant)$|^annule(?:r)?\s+la\s+derniere\s+modification$")
_EXPORTE = re.compile(r"^exporte[rz]?(?:[\s-]+moi)?\s+(?:la piece|le modele(?: 3d)?|le stl)(?: en stl)?$|^exporte-l[ae] en stl$|^telecharger?(?:-moi)? le stl$")
_OUVRE = re.compile(r"^(?:ouvre|reouvre|rouvre|montre|affiche)(?:[\s-]+moi)?\s+(?:l'\s*atelier(?: 3d)?|la derniere piece)$")
_FERME = re.compile(r"^(?:ferme|quitte)\s+(?:l'\s*atelier(?: 3d)?|la modelisation)$")
# « mets la cote 2 à 30 » (numéro affiché dans le HUD) ou « mets la longueur de la tige à 30 » : sans appel au modèle
_REGLE = re.compile(r"^(?:mets|passe|regle|change|modifie)\s+(?:la\s+cote\s+(?:numero\s+)?(?P<num>\d{1,2}|une|un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix)"
                    r"|(?:la|le|les|l')\s*(?P<nom>.+?))\s+a\s+(?P<val>\d+(?:[.,]\d+)?)\s*(?P<unite>mm|millimetres?|cm|centimetres?)?$")
_EXPORTE_3MF = re.compile(r"^exporte[rz]?(?:[\s-]+moi)?(?:\s+la piece|\s+le modele(?: 3d)?)?\s+en\s+(?:3mf|3 mf|trois mf|trois m f)$")
_IMPORTE = re.compile(r"^(?:importe|charge|ouvre)(?:-moi)?\s+(?:le\s+|mon\s+)?(?:fichier\s+|modele\s+)?(?P<nom>.+?)(?:\.stl|\s+stl)$")
_IMPRIMABLE = re.compile(r"^(?:est-ce que\s+)?(?:(?:la piece|le modele|c'est)\s+(?:est\s+)?imprimable|(?:la piece|le modele)\s+est[- ](?:il|elle)\s+imprimable"
                         r"|analyse\s+(?:l'impression|l'imprimabilite)(?:\s+de la piece)?|(?:je peux|peut-on)\s+imprimer\s+(?:la piece|le modele|ca))$")
_DIMENSIONS = re.compile(r"^(?:mesure\s+(?:la piece|le modele)|(?:donne(?:-moi)?|quelles sont)\s+les dimensions de\s+(?:la piece|le modele)|quelle est la taille de\s+(?:la piece|le modele))$")
_COUPE = re.compile(r"^(?:coupe|sectionne)\s+(?:la piece|le modele)(?:\s+en deux|\s+a\s+(?P<pct>\d{1,3})\s*(?:%|pour ?cent))?$")
_SANS_COUPE = re.compile(r"^(?:enleve|retire|supprime|annule|ferme)\s+la coupe$")
_COMME = re.compile(r"^(?:fais|refais|cree|modelise)(?:-moi)?\s+comme\s+(?:le |la |l'|mon |ma )?(?P<nom>.+?)\s+(?:d'hier\s+|de tout a l'heure\s+|de l'autre jour\s+)?(?:mais|avec|sauf)\s+(?P<objet>.+)$")
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}
_en_cours: set = set()


async def _travail(demande: str, projet: str | None) -> None:
    from module import atelier_effets as ef
    from module.atelier_projets import Projets
    try:
        py = await ef.preparer_env()
        if py is None:
            parole.parler("Sans l'environnement isolé, je ne peux pas générer de pièce.")
            return
        effets = ef.EffetsReels(py)
        r = await atelier.lancer(demande, effets, Projets(ef.racine()), projet)
        parole.parler(r["message"])
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"[ATELIER] Erreur : {e}")
        cause = str(e) if isinstance(e, RuntimeError) else type(e).__name__   # « Gemini n'est pas actif » se dit tel quel
        parole.parler(f"L'atelier a rencontré une erreur ({cause}){nom_virgule()}.")


async def _travail_import(chemin) -> None:
    from module import atelier_effets as ef
    from module.atelier_projets import Projets
    try:
        py = await ef.preparer_env()
        if py is None:
            parole.parler("Sans l'environnement isolé, je ne peux pas ouvrir de pièce.")
            return
        r = await atelier.importer(chemin, ef.EffetsReels(py), Projets(ef.racine()))
        parole.parler(r["message"])
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"[ATELIER] Erreur import : {e}")
        parole.parler(f"L'import a rencontré une erreur ({type(e).__name__}){nom_virgule()}.")


def _importer(nom: str) -> str:
    """Cherche le STL dans Téléchargements, Documents et Bureau, puis l'importe en tâche de fond."""
    from core.dossiers import dossier_connu
    from module import atelier_import as imp
    from pathlib import Path
    dossiers = [Path(d) for n in ("téléchargements", "documents", "bureau") if (d := dossier_connu(n))]
    chemin = imp.trouver_fichier(nom, dossiers)
    if chemin is None:
        return f"Je ne trouve pas de fichier STL « {nom} » dans vos Téléchargements, Documents ou Bureau{nom_virgule()}."
    tache = asyncio.create_task(_travail_import(chemin))
    atelier.suivre(tache)
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, j'ouvre {chemin.name}."


def _stats_courantes(projet: str) -> dict:
    from module import atelier_effets as ef
    from module.atelier_projets import Projets
    return Projets(ef.racine()).versions(projet)[-1]["stats"]


async def _travail_scan() -> None:
    from module import atelier_effets as ef
    from module.atelier_projets import Projets
    from module.atelier_scan import WebcamCV
    try:
        py = await ef.preparer_env()
        if py is None:
            parole.parler("Sans l'environnement isolé, je ne peux pas générer de pièce.")
            return
        r = await atelier.scanner_et_modeliser(ef.EffetsReels(py), WebcamCV(), Projets(ef.racine()))
        parole.parler(r["message"])
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"[ATELIER] Erreur scan : {e}")
        parole.parler(f"Le scan a rencontré une erreur ({type(e).__name__}){nom_virgule()}.")


async def _travail_organique() -> None:
    from module import atelier_effets as ef
    from module.atelier_projets import Projets
    from module.atelier_scan import ScanImpossible, WebcamCV, scanner
    try:
        py = await ef.preparer_env()
        if py is None:
            parole.parler("Sans l'environnement isolé, je ne peux pas générer de pièce.")
            return
        effets = ef.EffetsReels(py)
        if not await ef.oui_non("Pour modéliser une forme libre, j'envoie UNE photo de l'objet à un service externe, Hugging Face TripoSR. La photo quitte le PC. D'accord ?"):
            parole.parler(f"Très bien{nom_virgule()}, rien n'est envoyé.")
            return
        try:
            photos = await scanner(WebcamCV(), effets, une_photo=True)
        except ScanImpossible as e:
            parole.parler(str(e))
            return
        r = await atelier.organique(photos[0], effets, Projets(ef.racine()))
        parole.parler(r["message"])
    except asyncio.CancelledError:
        raise
    except Exception as e:  # noqa: BLE001
        print(f"[ATELIER] Erreur modèle organique : {e}")
        parole.parler(f"Le modèle organique a rencontré une erreur ({type(e).__name__}){nom_virgule()}.")


def _lancer_organique_en_tache() -> str:
    tache = asyncio.create_task(_travail_organique())
    atelier.suivre(tache)
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, je vous demande d'abord l'accord pour l'envoi de la photo."


def _lancer_scan_en_tache() -> str:
    tache = asyncio.create_task(_travail_scan())
    atelier.suivre(tache)
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, montrez-moi l'objet à la caméra."


def _lancer_en_tache(demande: str, projet: str | None = None) -> str:
    tache = asyncio.create_task(_travail(demande, projet))   # en arrière-plan : le verrou de traitement reste libre
    atelier.suivre(tache)
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)
    return f"Très bien{nom_virgule()}, je modélise."


def _occupation() -> str | None:
    from module import agent_pc, studio
    if agent_pc.agent_actif():
        return f"L'agent PC travaille encore{nom_virgule()} : arrêtez-le avant de lancer l'atelier."
    if studio.studio_actif():
        return f"Le studio travaille encore{nom_virgule()} : arrêtez-le avant de lancer l'atelier."
    if atelier.atelier_actif():
        return f"L'atelier travaille déjà{nom_virgule()}."
    return None


def _annoncer() -> None:
    from core import module_catalogue
    module_catalogue.annoncer("CRÉATION", "Projet")


def _tache_hud(message: dict) -> None:
    from module import atelier_ws
    tache = asyncio.create_task(atelier_ws.gerer(message))
    _en_cours.add(tache)
    tache.add_done_callback(_en_cours.discard)


def _numeros(projet: str) -> list[int]:
    from module import atelier_effets as ef
    from module.atelier_projets import Projets
    return [v["n"] for v in Projets(ef.racine()).versions(projet)]


def _noms_cotes(projet: str) -> list[str]:
    """Constantes réglables, dans l'ordre (et donc les numéros) du panneau COTES."""
    from module import atelier_effets as ef, atelier_script as sc
    from module.atelier_projets import Projets
    code = Projets(ef.racine()).lire(projet)[0]
    lues = sc.constantes_lues(code)
    return [k for k in sc.lire_constantes(code) if k in lues]


def _regler_cote(m: re.Match, projet: str) -> str | None:
    try:
        noms = _noms_cotes(projet)
    except ValueError:
        return None
    if num := m.group("num"):
        n = int(num) if num.isdigit() else _NOMBRES[num]
        if not 1 <= n <= len(noms):
            return f"Cette pièce a {len(noms)} cotes{nom_virgule()}."
    else:
        dits = set(re.findall(r"[a-z0-9]+", m.group("nom"))) - {"de", "du", "des", "la", "le", "les", "l", "d"}
        trouves = [i for i, k in enumerate(noms, 1) if dits and dits <= set(_norm(k).split("_"))]
        if not trouves:
            return None   # « mets le volume à 50 » n'est pas une cote
        if len(trouves) > 1:
            return f"Plusieurs cotes correspondent : les numéros {' et '.join(map(str, trouves))}{nom_virgule()}. Dites « mets la cote {trouves[0]} à … »."
        n = trouves[0]
    valeur = float(m.group("val").replace(",", ".")) * (10 if (m.group("unite") or "").startswith("c") else 1)
    _annoncer()
    _tache_hud({"type": "atelier_regler", "projet": projet, "valeurs": {noms[n - 1]: valeur}})
    return f"Cote {n} à {valeur:g} millimètres{nom_virgule()}."


def _commande_piece(t: str) -> str | None:
    """Versions, export, ouverture, fermeture : sans modèle. None si la phrase n'est pas une de ces commandes."""
    projet = atelier.projet_courant
    if _FERME.match(t):
        from core.web_bridge import diffuser_web_sync
        diffuser_web_sync({"action": "atelier_etat", "phase": "ferme"})
        return f"Je ferme l'atelier{nom_virgule()}."
    if _OUVRE.match(t):
        if projet is None:
            from module import atelier_effets as ef
            from module.atelier_projets import Projets
            projet = atelier.projet_courant = Projets(ef.racine()).dernier()
        if projet is None:
            return f"Aucune pièce n'a encore été créée{nom_virgule()}."
        _annoncer()
        _tache_hud({"type": "atelier_ouvrir", "projet": projet})
        return f"Voici la pièce{nom_virgule()}."
    if projet is None:
        return None
    if m := _REGLE.match(t):
        return _regler_cote(m, projet)
    if _IMPRIMABLE.match(t):
        _annoncer()
        return atelier.phrase_impression(_stats_courantes(projet))
    if _DIMENSIONS.match(t):
        _annoncer()
        return atelier.phrase_dimensions(_stats_courantes(projet))
    if (_COUPE.match(t) or _SANS_COUPE.match(t)):
        from core.web_bridge import diffuser_web_sync
        m = _COUPE.match(t)
        valeur = 0.0 if m is None else min(100, int(m.group("pct"))) / 100 if m.group("pct") else 0.5
        _annoncer()
        diffuser_web_sync({"action": "atelier_etat", "coupe": valeur})
        return f"Pièce coupée{nom_virgule()}." if valeur else f"Coupe retirée{nom_virgule()}."
    if _EXPORTE_3MF.match(t):
        _annoncer()
        _tache_hud({"type": "atelier_export", "projet": projet, "format": "3mf"})
        return f"J'exporte la pièce en 3MF{nom_virgule()}."
    if _EXPORTE.match(t):
        _annoncer()
        _tache_hud({"type": "atelier_export", "projet": projet})
        return f"J'exporte la pièce{nom_virgule()}."
    if m := _VERSION.match(t):
        if atelier.atelier_actif():
            return f"L'atelier travaille déjà{nom_virgule()}."
        numeros = _numeros(projet)
        if (v := m.group("v")) and v.isdigit():
            n = int(v)
        else:
            n = numeros[-2] if len(numeros) > 1 else 0
        if n not in numeros:
            return f"Cette version n'existe pas{nom_virgule()}."
        _annoncer()
        _tache_hud({"type": "atelier_version", "projet": projet, "n": n})
        return f"Retour à la version {n}{nom_virgule()}."
    return None


async def resoudre_atelier(cmd: str):
    brut = unicodedata.normalize("NFC", cmd.strip())
    t = _norm(brut)
    canon = _CANON.match(t)
    debut = 0
    if not canon:
        while p := _POLI.match(t[debut:]):
            debut += p.end()
        t = t[:debut] + _FIN.sub("", t[debut:])
    reste = t[debut:]

    def objet(m: re.Match, base: int = debut) -> str:
        """Le texte d'origine (avec ses accents) : _norm garde la longueur d'une phrase NFC."""
        source = brut if len(brut) == len(_norm(brut)) else _norm(brut)
        return source[base + m.start("objet"):base + m.end("objet")].strip()

    if _ARRETE.match(reste):
        if not atelier.atelier_actif():
            return None
        atelier.arreter()
        return f"J'interromps l'atelier{nom_virgule()}."
    if _SCAN_ORGA.match(reste) or _PHOTO_3D.match(reste):
        if (refus := _occupation()) is not None:
            return refus
        _annoncer()
        return _lancer_organique_en_tache()
    if _SCAN.match(reste):
        if (refus := _occupation()) is not None:
            return refus
        _annoncer()
        return _lancer_scan_en_tache()
    if m := _IMPORTE.match(reste):
        if (refus := _occupation()) is not None:
            return refus
        _annoncer()
        return _importer(m.group("nom"))
    if (reponse := _commande_piece(reste)) is not None:
        return reponse
    if m := _COMME.match(reste):   # « fais comme le boîtier d'hier mais plus grand » : copie d'une pièce déjà faite, puis modification
        from module import atelier_effets as ef
        from module.atelier_projets import Projets
        projets = Projets(ef.racine())
        if (source := projets.chercher(m.group("nom"))) is not None:
            if (refus := _occupation()) is not None:
                return refus
            atelier.projet_courant = nouveau = projets.dupliquer(source, source)
            _annoncer()
            return _lancer_en_tache(objet(m), nouveau)

    demande, projet = None, None
    if canon:
        demande = objet(canon, 0)
    elif (m := _PUIS_MODELISE.match(reste)):
        demande = objet(m)
    elif (m := _MODELISE.match(reste)) and (_OBJET.match(m.group("objet")) or (_ARTICLE.match(m.group("objet")) and (m.group("moi") or m.group("moi2")))):
        demande = objet(m)
    elif (m := _CREE_3D.match(reste)) and _EST_3D.search(m.group("objet")) and not _PAS_3D.match(m.group("objet")):
        demande = objet(m)
        if p := _PREFIXE_3D.match(m.group("objet")):
            demande = demande[p.end():]
    elif (m := _VEUX.search(t)) and _EST_3D.search(m.group("objet")) and not _PAS_3D.match(m.group("objet")):
        demande = objet(m, 0)
        if p := _PREFIXE_3D.match(m.group("objet")):
            demande = demande[p.end():]
    elif atelier.projet_courant and (m := _MODIFIE.match(reste) or _AJUSTE.match(reste)):
        demande, projet = objet(m), atelier.projet_courant
    if demande is None:
        return None
    if (refus := _occupation()) is not None:
        return refus
    _annoncer()
    return _lancer_en_tache(demande, projet)


builtins.resoudre_atelier = resoudre_atelier
