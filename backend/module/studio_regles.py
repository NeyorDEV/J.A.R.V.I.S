"""studio_regles.py — Studio de création : classement PUR des actions (libre / à autoriser / interdit) et confinement des chemins au dossier du projet.

Conception : docs/superpowers/specs/2026-12-02-studio-creation-design.md. Aucun effet sur le PC.
"""
import os
import re
import unicodedata

LIBRE, AUTORISER, INTERDIT = "libre", "autoriser", "interdit"   # mêmes valeurs que module.agent_pc_regles

_NOM = re.compile(r"[a-z0-9_-]{1,40}")
_LIBRES = {"lister_projet", "lire", "ecrire", "renommer", "supprimer", "figer_version", "versions", "comparer", "executer", "tester",
           "arreter_apercu", "capture_apercu", "chercher_doc", "activer_execution", "verifier_site", "generer_image", "essai_site", "nommer_projet", "noter", "attendre", "terminer"}
_AUTORISES = {"supprimer_projet", "promouvoir_competence"}


def slugifier(texte: str) -> str:
    """« Mon Outil é » -> « mon-outil-e » (40 caractères au plus ; « projet » si rien ne reste)."""
    t = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40].strip("-")
    return t or "projet"


def nom_projet_valide(nom: str) -> str:
    if not isinstance(nom, str) or not _NOM.fullmatch(nom):
        raise ValueError(f"nom de projet invalide : {nom!r}")
    return nom


def chemin_dans_projet(dossier_projet: str, relatif: str) -> str:
    """Chemin absolu de `relatif` DANS le projet ; ValueError s'il en sort (absolu, `..`, autre lecteur, lien symbolique vers l'extérieur)."""
    if not isinstance(relatif, str) or not relatif.strip():
        raise ValueError("chemin vide")
    if os.path.isabs(relatif) or re.match(r"^[A-Za-z]:", relatif) or relatif.startswith(("/", "\\")):
        raise ValueError("chemin absolu refusé")
    base = os.path.realpath(dossier_projet)
    cible = os.path.realpath(os.path.join(base, relatif))
    if cible != base and not cible.startswith(base + os.sep):
        raise ValueError("chemin hors du projet")
    return cible


def classer(outil: str, args: dict, ctx: dict) -> tuple:
    """(verdict, phrase d'autorisation). ctx : docker, reseau_autorise, modifie."""
    args = args or {}
    reseau_ok = bool(ctx.get("reseau_autorise"))
    if outil in ("executer", "tester") and args.get("reseau") and not reseau_ok:
        return AUTORISER, "Autoriser l'accès internet pour cette commande du projet ?"
    if outil == "installer_paquets":
        if reseau_ok:
            return LIBRE, ""
        return AUTORISER, "Autoriser l'accès internet pour installer des paquets dans le projet ?"
    if outil == "apercu":
        if args.get("type") == "serveur" and not reseau_ok:
            return AUTORISER, "Lancer le serveur du projet (accès réseau local) pour l'aperçu ?"
        return LIBRE, ""
    if outil == "revenir":
        if ctx.get("modifie"):
            return AUTORISER, "Revenir à cette version écrasera les changements non figés du projet. Continuer ?"
        return LIBRE, ""
    if outil == "supprimer_projet":
        return AUTORISER, "Supprimer définitivement ce projet et son historique ?"
    if outil == "promouvoir_competence":
        return AUTORISER, "Copier ce projet dans vos compétences JARVIS ? Elle devra ensuite être approuvée."
    if outil in _LIBRES:
        return LIBRE, ""
    return INTERDIT, f"outil inconnu : {outil}"
