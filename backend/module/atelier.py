"""atelier.py — atelier 3D : « modélise-moi X » -> questions de cotes -> script paramétrique (modèle) -> STL (sous-processus).

Tout ce qui touche le monde (modèle, exécution, parole, HUD, questions) passe par un objet `effets` injecté :
    modele(consigne, demande, images=None) -> str      appel au LLM (bloquant)
    executer(code, dossier) -> Resultat                 exécution isolée (atelier_script.executer_script)
    parler(texte) / diffuser(etat_hud) / await demander(question) -> str   ("" = pas de réponse)
Les tests utilisent tests/atelier_faux.py, jamais le vrai modèle."""
import asyncio
import base64
import json
import re
import shutil
import tempfile
from pathlib import Path

from module import atelier_bibliotheque as bibliotheque
from module import atelier_script as sc
from module.atelier_prompts import CONSIGNE_CODE, CONSIGNE_QUESTIONS
from module.atelier_projets import Projets, nettoyer_nom

MAX_QUESTIONS = 3
ESSAIS = 2
MAX_PIECES = 10   # au-delà, sans doute des morceaux mal fusionnés : un essai de correction


def extraire_code(texte: str) -> str:
    """Code d'une réponse du modèle : contenu du premier bloc ```, sinon le texte brut ; "" si vide."""
    m = re.search(r"```(?:python)?\s*(.*?)```", texte or "", re.S)
    code = (m.group(1) if m else texte or "").strip()
    return code + "\n" if code else ""


def _json(texte: str) -> dict | None:
    m = re.search(r"\{.*\}", texte or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


class Abandon(Exception):
    """L'utilisateur a répondu « annule » à une question."""


def verifier_annulation(reponse: str) -> None:
    if re.match(r"\s*(annule[rz]?|laisse tomber|arr[eê]te|stop)\b", reponse, re.I):
        raise Abandon


_SANS_AVIS = re.compile(r"peu importe|je (?:ne )?sais pas|par d[eé]faut|comme tu veux|valeur usuelle", re.I)
_NOMBRE = re.compile(r"(-|moins\s+)?(\d+(?:[.,]\d+)?)|\b(?:un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|quinze|vingt|trente|quarante|cinquante|soixante|cent)\b", re.I)


def reponse_valable(reponse: str, defaut) -> bool:
    """Une question de cote (valeur usuelle chiffrée) attend un nombre dans ]0 ; 500] ; les autres acceptent tout."""
    if not reponse or _SANS_AVIS.search(reponse) or not re.search(r"\d", str(defaut or "")):
        return True
    m = _NOMBRE.search(reponse)
    if not m:
        return False
    return m.group(2) is None or (m.group(1) is None and 0 < float(m.group(2).replace(",", ".")) <= sc.COTE_MAX)


class _Etat:
    """Étapes affichées dans le HUD (message atelier_etat) pendant une génération."""
    def __init__(self, effets, projet=""):
        self.effets, self.projet, self.etapes = effets, projet, []

    def etape(self, texte: str, etat: str = "cours", phase: str = "generation") -> None:
        for e in self.etapes:
            if e["etat"] == "cours":
                e["etat"] = "fait"
        self.etapes.append({"texte": texte, "etat": etat})
        self.effets.diffuser({"actif": True, "phase": phase, "etapes": self.etapes, "projet": self.projet})


async def _generer(prompt: str, effets, etat: _Etat, images=None) -> tuple[str, sc.Resultat, Path | None]:
    """Jusqu'à ESSAIS tentatives ; la suivante reçoit l'erreur de la précédente. Rend (code, résultat, dossier de travail)."""
    erreur = ""
    for essai in range(1, ESSAIS + 1):
        p = prompt if not erreur else f"{prompt}\n\nTa version précédente a échoué : {erreur}\nCorrige et renvoie le code complet."
        etat.etape("Écriture du modèle" if essai == 1 else "Correction du modèle")
        texte = await asyncio.to_thread(effets.modele, CONSIGNE_CODE, p, images)
        code = extraire_code(texte)
        if not code:
            erreur = "aucun code dans la réponse"
            continue
        refus = sc.verifier_code(code)
        if not refus:
            try:
                for nom, v in sc.lire_constantes(code).items():
                    sc.remplacer_constantes(code, {nom: v})  # même contrôle de bornes que pour les curseurs
            except ValueError as e:
                refus = [str(e)]
        if refus:
            erreur = "; ".join(refus[:3])
            continue
        etat.etape("Vérification de la pièce")
        dossier = Path(tempfile.mkdtemp(prefix="atelier_"))
        res = await asyncio.to_thread(effets.executer, code, dossier)
        if res.ok and essai < ESSAIS and res.stats.get("pieces", 1) > MAX_PIECES:   # au dernier essai on accepte : 12 entretoises, c'est voulu
            res = sc.Resultat(False, erreur=f"la pièce est en {res.stats['pieces']} morceaux séparés : si ce n'est pas voulu, fais chevaucher les éléments avant l'union")
        if res.ok:
            return code, res, dossier
        shutil.rmtree(dossier, ignore_errors=True)
        erreur = res.erreur
    return "", sc.Resultat(False, erreur=erreur), None


def _nom_par_defaut(demande: str) -> str:
    return " ".join(re.findall(r"[a-zà-ÿ0-9]+", demande.lower())[:4]) or "piece"


async def _questions(demande: str, effets, etat: _Etat, images=None) -> tuple[str, str]:
    """Pose les questions de cotes manquantes. Rend (demande enrichie, nom du projet)."""
    etat.etape("Analyse de la demande", phase="questions")
    d = None
    for _ in range(2):  # une seule relance si le JSON est invalide
        d = _json(await asyncio.to_thread(effets.modele, CONSIGNE_QUESTIONS, demande, images))
        if d is not None:
            break
    d = d or {}
    nom = str(d.get("nom") or _nom_par_defaut(demande))
    liste = d.get("questions")
    for q in (liste if isinstance(liste, list) else [])[:MAX_QUESTIONS]:
        texte, defaut = (q.get("question"), q.get("defaut")) if isinstance(q, dict) else (str(q), None)
        if not texte:
            continue
        reponse = (await effets.demander(texte) or "").strip()   # demander() dit déjà la question
        verifier_annulation(reponse)
        if not reponse_valable(reponse, defaut):   # hors sujet ou cote impossible : reposée une fois, puis valeur usuelle
            reponse = (await effets.demander(f"Je n'ai pas compris la mesure. {texte}") or "").strip()
            verifier_annulation(reponse)
            if not reponse_valable(reponse, defaut):
                reponse = ""
        if _SANS_AVIS.search(reponse):
            reponse = ""
        if not reponse and defaut:
            reponse = f"valeur usuelle retenue : {defaut}"
        demande += f"\n{texte} -> {reponse or 'non précisé'}"
    return demande, nom


# Torx (ISO 10664) : distance entre pointes opposées, en mm. Laissé au modèle, un T7 sortait une fois à 2 mm, une fois à 15.
_TORX = {1: 0.90, 2: 1.00, 3: 1.20, 4: 1.35, 5: 1.48, 6: 1.75, 7: 2.08, 8: 2.40, 9: 2.58, 10: 2.81, 15: 3.35, 20: 3.95, 25: 4.52, 27: 5.07, 30: 5.61,
         40: 6.75, 45: 7.93, 50: 8.95}


def cotes_normalisees(demande: str) -> str:
    """Cotes d'une norme citée dans la demande, ajoutées à ce que reçoit le modèle ; "" sinon."""
    m = re.search(r"\btorx\s*(?:t\s*)?(\d{1,2})\b", demande, re.I)
    if not m or int(m.group(1)) not in _TORX:
        return ""
    n = int(m.group(1))
    a = f"{_TORX[n]:.2f}".replace(".", ",")
    return (f"\nNorme Torx T{n} : {a} mm entre deux pointes opposées, diamètre des creux égal à 0,72 fois cette cote, 6 lobes arrondis. "
            "Ces cotes sont imposées. Si la demande ne dit pas quel objet, c'est un embout de tournevis : tige hexagonale de 4 mm sur plats, "
            "longue de 25 mm, avec l'empreinte Torx en saillie au bout.")


async def modeliser(demande: str, effets, projets: Projets, images=None) -> dict:
    """Demande -> questions éventuelles -> script -> STL -> nouveau projet (version 1)."""
    etat = _Etat(effets)
    base = None if images else bibliotheque.trouver(demande)
    if base and not re.search(r"\d", demande):   # pièce classique sans cote : la version éprouvée, sans appel au modèle
        etat.etape("Pièce de la bibliothèque")
        dossier = Path(tempfile.mkdtemp(prefix="atelier_"))
        res = await asyncio.to_thread(effets.executer, base[1], dossier)
        try:
            if res.ok:
                projet = projets.creer(base[0])
                n = projets.enregistrer(projet, base[1], res.stl, res.stats)
                etat.projet = projet
                etat.etape("Pièce prête", etat="fait", phase="atelier")
                return {"ok": True, "projet": projet, "version": n, "sur": True, "message": f"Pièce prête : {projet}, version de la bibliothèque. Dites « mets la cote 1 à … » pour l'ajuster."}
        finally:
            shutil.rmtree(dossier, ignore_errors=True)
    demande, nom = await _questions(demande, effets, etat, images)
    ajout = f"\nBase éprouvée, à adapter aux cotes demandées (garde sa structure) :\n```python\n{base[1]}```" if base else ""
    code, res, dossier = await _generer(f"Objet : {demande}{cotes_normalisees(demande)}{ajout}", effets, etat, images)
    if dossier is None:
        return {"ok": False, "projet": "", "version": 0, "message": f"Je n'ai pas réussi à modéliser : {res.erreur}"}
    try:
        projet = projets.creer(nettoyer_nom(nom))
        n = projets.enregistrer(projet, code, res.stl, res.stats)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    etat.projet = projet
    etat.etape("Pièce prête", etat="fait", phase="atelier")
    return {"ok": True, "projet": projet, "version": n, "message": f"Pièce prête : {projet}."}


async def modifier(projet: str, phrase: str, effets, projets: Projets, images=None) -> dict:
    """Le modèle réécrit le script courant selon la phrase ; nouvelle version si réussi."""
    actuel, _ = projets.lire(projet)
    etat = _Etat(effets, projet)
    code, res, dossier = await _generer(f"Voici le code actuel :\n```python\n{actuel}```\nModification demandée : {phrase}.", effets, etat, images)
    if dossier is None:
        return {"ok": False, "projet": projet, "version": 0, "message": f"Modification impossible : {res.erreur}"}
    try:
        n = projets.enregistrer(projet, code, res.stl, res.stats)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    etat.etape("Modification appliquée", etat="fait", phase="atelier")
    return {"ok": True, "projet": projet, "version": n, "message": f"Version {n} prête."}


projet_courant: str | None = None   # dernière pièce faite ou ouverte : cible de « modifie la pièce »
_occupe = False                      # une génération tourne (un seul atelier à la fois)
_tache: "asyncio.Task | None" = None


def atelier_actif() -> bool:
    return _occupe or (_tache is not None and not _tache.done())


def suivre(tache: "asyncio.Task") -> None:
    """La tâche de fond du resolver : l'atelier est occupé dès l'installation, la question d'échelle et les photos."""
    global _tache
    _tache = tache


def arreter() -> bool:
    """Interrompt le travail en cours (le sous-processus s'arrête de lui-même au délai)."""
    if _tache is not None and not _tache.done():
        _tache.cancel()
        return True
    return False


async def lancer(demande: str, effets, projets: Projets, projet: str | None = None, images=None) -> dict:
    """Crée une pièce (projet=None) ou modifie celle nommée ; tient l'état « occupé » et la pièce courante.
    Quoi qu'il arrive (échec, erreur, arrêt), le HUD reçoit un dernier état : il ne reste jamais sur « génération »."""
    global projet_courant, _occupe, _tache
    if _occupe:
        return {"ok": False, "projet": "", "version": 0, "message": "Un atelier travaille déjà."}
    moi = asyncio.current_task()
    suivie = _tache is moi
    _occupe, _tache = True, moi
    piece = projet
    try:
        r = await (modifier(projet, demande, effets, projets) if projet else modeliser(demande, effets, projets, images))
        if r["ok"]:
            piece = projet_courant = r["projet"]
            if images:   # scan : comparaison des photos au modèle, corrections en versions de plus
                from module import atelier_comparer
                a = await atelier_comparer.affiner(piece, images, effets, projets)
                if a["tours"]:
                    r["version"] = projets.versions(piece)[-1]["n"]
                    r["message"] += f" Comparé aux photos en {a['tours']} tour{'s' if a['tours'] > 1 else ''}" + (", conforme." if a["conforme"] else ".")
            elif not r.get("sur"):   # pièce écrite par le modèle : il juge des rendus d'après la demande, puis corrige une fois si besoin
                from module import atelier_comparer
                a = await atelier_comparer.affiner(piece, [], effets, projets, tours=2, demande=demande)
                if a["tours"]:
                    r["version"] = projets.versions(piece)[-1]["n"]
                    r["message"] += " Vérifiée sur des rendus" + (", conforme." if a["conforme"] else ", corrigée.")
        return r
    except Abandon:
        return {"ok": False, "projet": "", "version": 0, "message": "Très bien, j'abandonne la modélisation."}
    finally:
        _occupe = False
        if not suivie:
            _tache = None
        effets.diffuser(etat_atelier(piece, projets) if piece else {"actif": False, "phase": "echec", "etapes": [], "projet": ""})


async def importer(chemin: Path, effets, projets: Projets, nom: str | None = None, max_triangles: int | None = None) -> dict:
    """« importe le fichier x.stl » : le maillage devient un projet (version 1), affichable, éclatable, exportable ; pas de cote réglable."""
    global projet_courant
    from module import atelier_import as imp
    try:
        code = await asyncio.to_thread(imp.code_depuis_stl, chemin, max_triangles or imp.MAX_TRIANGLES)
    except (imp.ImportImpossible, OSError) as e:
        return {"ok": False, "projet": "", "version": 0, "message": str(e) if isinstance(e, imp.ImportImpossible) else "Je n'arrive pas à lire ce fichier."}
    dossier = Path(tempfile.mkdtemp(prefix="atelier_"))
    try:
        res = await asyncio.to_thread(effets.executer, code, dossier)
        if not res.ok:
            return {"ok": False, "projet": "", "version": 0, "message": f"Ce fichier n'est pas utilisable : {res.erreur}"}
        projet = projets.creer(nettoyer_nom(nom or Path(chemin).stem))
        n = projets.enregistrer(projet, code, res.stl, res.stats)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    projet_courant = projet
    effets.diffuser(etat_atelier(projet, projets))
    return {"ok": True, "projet": projet, "version": n, "message": f"Fichier importé : {projet}. Vous pouvez le tourner, l'éclater, le couper et l'exporter."}


async def organique(photo: bytes, effets, projets: Projets) -> dict:
    """Une photo -> maillage 3D par le service externe (atelier_image3d) -> projet importé. L'accord de l'utilisateur est demandé AVANT, par l'appelant."""
    from module import atelier_image3d as i3d
    try:
        stl = await asyncio.to_thread(effets.image_vers_stl, photo)
    except i3d.Image3DImpossible as e:
        return {"ok": False, "projet": "", "version": 0, "message": str(e)}
    try:
        r = await importer(stl, effets, projets, nom="objet-organique", max_triangles=MAX_TRIANGLES_ORGANIQUE)
    finally:
        Path(stl).unlink(missing_ok=True)
    if r["ok"]:
        r["message"] = "Modèle organique prêt, fait par un service externe d'après votre photo : forme approximative, sans cote réglable. Vous pouvez le tourner, le couper et l'exporter."
    return r


MAX_TRIANGLES_ORGANIQUE = 60000


def phrase_dimensions(stats: dict) -> str:
    d = stats.get("dims") or []
    if len(d) != 3:
        return "Je n'ai pas les dimensions de cette pièce."
    return f"La pièce mesure {d[0]:.1f} par {d[1]:.1f} par {d[2]:.1f} millimètres, pour {stats.get('volume', 0) / 1000:.1f} centimètres cubes."


def phrase_impression(stats: dict) -> str:
    """Verdict d'impression 3D FDM d'après les mesures du runner : surplombs (> 45°), meilleure pose, taille, pièces séparées."""
    imp = stats.get("impression")
    if not imp:
        return "Je n'ai pas cette analyse pour cette version : changez une cote pour la refaire."
    pct, mieux, pose = imp["surplomb_pct"], imp["meilleure_pct"], imp["meilleure"]
    if pct < 5:
        verdict = f"Imprimable telle quelle, sans supports : {pct} pour cent de surplomb."
    elif mieux < pct - 2:
        verdict = f"Mieux vaut la poser {pose} : {mieux} pour cent de surplomb au lieu de {pct}."
    else:
        verdict = f"Prévoyez des supports : {pct} pour cent de la surface surplombe à plus de 45 degrés."
    if max(stats.get("dims") or [0]) > 220:
        verdict += " Elle dépasse 220 millimètres : vérifiez la taille de votre plateau."
    if stats.get("pieces", 1) > 1:
        verdict += f" Elle est en {stats['pieces']} morceaux séparés : ils s'impriment chacun à part."
    return verdict


STL_MAX_OCTETS = 5_000_000   # au-delà, le STL n'est pas envoyé au HUD (message trop lourd) ; il reste exportable


def etat_atelier(projet: str, projets: Projets, version: int | None = None) -> dict:
    """Message HUD `atelier_etat` d'une pièce prête : cotes réglables, versions, géométrie STL en base64."""
    code, stl = projets.lire(projet, version)
    versions = projets.versions(projet)
    n = version or versions[-1]["n"]
    stats = next((v["stats"] for v in versions if v["n"] == n), {})
    entiers, lues = sc.constantes_entieres(code), sc.constantes_lues(code)
    taille = stl.stat().st_size
    plages = sc.lire_plages(code)
    return {
        "actif": False, "phase": "atelier", "projet": projet, "version": n, "impression": stats.get("impression"),
        "versions": [{"n": v["n"], "date": v["date"]} for v in versions],
        "cotes": {k: {"valeur": v, "min": plages[k][0] if k in plages else 1 if k in entiers else round(max(0.1, v / 3), 3),
                      "max": plages[k][1] if k in plages else round(min(sc.COTE_MAX, v * 3), 3), "entier": k in entiers}
                  for k, v in sc.lire_constantes(code).items() if k in lues},
        "pieces": stats.get("pieces", 1), "dims": stats.get("dims", []), "volume": stats.get("volume", 0),
        "stl_b64": base64.b64encode(stl.read_bytes()).decode("ascii") if taille <= STL_MAX_OCTETS else "",
        "trop_gros": taille > STL_MAX_OCTETS,
    }


def regler(projet: str, valeurs: dict, effets, projets: Projets) -> dict:
    """Change des constantes et réexécute, sans appeler le modèle. Échec : version courante intacte."""
    try:
        code = sc.remplacer_constantes(projets.lire(projet)[0], valeurs)
    except ValueError as e:
        return {"ok": False, "projet": projet, "version": 0, "message": str(e)}
    dossier = Path(tempfile.mkdtemp(prefix="atelier_"))
    try:
        res = effets.executer(code, dossier)
        if not res.ok:
            return {"ok": False, "projet": projet, "version": 0, "message": res.erreur}
        n = projets.enregistrer(projet, code, res.stl, res.stats)
    finally:
        shutil.rmtree(dossier, ignore_errors=True)
    return {"ok": True, "projet": projet, "version": n, "message": f"Version {n} prête."}


async def scanner_et_modeliser(effets, cam, projets: Projets, **options) -> dict:
    """« scanne cet objet » : échelle demandée, 4 à 6 photos prises seules, puis modélisation à partir des photos."""
    from module import atelier_scan as scan
    echelle = await scan.demander_echelle(effets)
    try:
        verifier_annulation(echelle)
    except Abandon:
        return {"ok": False, "projet": "", "version": 0, "message": "Très bien, j'abandonne le scan."}
    try:
        photos = await scan.scanner(cam, effets, **options)
    except scan.ScanImpossible as e:
        return {"ok": False, "projet": "", "version": 0, "message": str(e)}
    demande = (f"Objet photographié sous {len(photos)} angles (images jointes). "
               + (f"Échelle donnée par l'utilisateur : {echelle}." if echelle else "Échelle inconnue : estime-la d'après l'objet."))
    r = await lancer(demande, effets, projets, images=photos)
    if r["ok"] and not echelle:
        r["message"] += " Échelle estimée d'après les photos : vérifiez les cotes."
    return r
