"""agent_pc_regles.py — Agent PC : classement PUR des actions (libre / à autoriser / interdit), sans aucun effet sur le PC.

Conception : docs/superpowers/specs/2026-12-02-agent-pc-design.md. Tout ce que l'agent veut faire passe d'abord par `classer`.
"""
import os
import re

import core.shared as shared
from module.agent_web import _CHAMP_SECRET, _ENGAGE, _INOFFENSIF

LIBRE, AUTORISER, INTERDIT = "libre", "autoriser", "interdit"

# Outils qui ne changent rien sur le PC (lecture, observation, bookkeeping de l'agent)
_LIBRES = {"lister_dossier", "chercher_fichiers", "lire_fichier", "info_systeme", "liste_fenetres", "liste_processus", "lire_presse_papiers",
           "activer_fenetre", "voir_fenetre", "voir_ecran", "defiler", "choisir", "saisir", "noter", "attendre", "terminer"}
# Outils qui écrivent ou changent l'état : une autorisation à chaque fois
_ECRITURES = {"creer_dossier", "deplacer", "copier", "renommer", "mettre_a_la_corbeille", "ecrire_fichier", "ouvrir_appli", "fermer_appli", "ecrire_presse_papiers"}
_AGISSENT_SUR_UNE_FENETRE = {"cliquer", "saisir", "cliquer_xy", "touche", "choisir"}
_TOUCHES_INTERDITES = re.compile(r"(?:shift|maj)\+(?:delete|suppr)|ctrl\+shift\+(?:delete|suppr)", re.IGNORECASE)

_ESSAI_REEL = os.path.join("scratch", "agent_pc_essai")   # seul dossier du projet où l'agent peut écrire (essai réel demandé par l'utilisateur)


# Boutons propres au PC, en plus de ceux de l'agent web (« fermer » seul n'y est pas : il ferme surtout des boîtes de dialogue)
_ENGAGE_PC = re.compile(r"\b(enregistr\w*|sauvegard\w*|install\w*|d[ée]sinstall\w*|[ée]cras\w*|export\w*|imprim\w*|remplac\w*|restaur\w*|formater|save|print|overwrite|replace|uninstall|install)\b", re.IGNORECASE)


_INOFFENSIF_PC = re.compile(r"^\s*(annuler|cancel|fermer|close|ok|non|no|retour|back)\s*$", re.IGNORECASE)


def engage(nom: str) -> bool:
    """Un bouton dont le nom engage (envoyer, supprimer, payer, enregistrer, installer…) : logique de l'agent web, plus les boutons propres au PC."""
    nom = nom or ""
    if _INOFFENSIF_PC.match(nom):   # « Annuler » ferme une boîte de dialogue : rien ne s'engage
        return False
    return bool(_ENGAGE.search(nom) or _ENGAGE_PC.search(nom)) and not _INOFFENSIF.match(nom)


def champ_secret(nom: str, est_mot_de_passe: bool = False) -> bool:
    return bool(est_mot_de_passe) or bool(_CHAMP_SECRET.search(nom or ""))


def _norm(chemin: str) -> str:
    return os.path.normcase(os.path.abspath(chemin))


def _sous(chemin: str, dossier: str) -> bool:
    d = _norm(dossier).rstrip("\\")
    return chemin == d or chemin.startswith(d + "\\")


def chemin_interdit(chemin: str) -> str:
    """"" si l'écriture est permise ; sinon la raison. Dossiers système, racine d'un lecteur et dossier de JARVIS : jamais."""
    if not chemin:
        return "chemin vide"
    p = _norm(chemin)
    lecteur, reste = os.path.splitdrive(p)
    if reste in ("", "\\"):
        return "la racine d'un lecteur est protégée"
    systeme = {os.environ.get("SystemRoot", "C:\\Windows"), "C:\\Windows", os.environ.get("ProgramFiles", "C:\\Program Files"), "C:\\Program Files",
               os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"), "C:\\Program Files (x86)", os.environ.get("ProgramData", "C:\\ProgramData"), "C:\\ProgramData"}
    for s in systeme:
        if _sous(p, s):
            return "ce dossier système est protégé"
    projet = getattr(shared, "RACINE_PROJET", "") or ""
    if projet and _sous(p, projet) and not _sous(p, os.path.join(projet, _ESSAI_REEL)):
        return "le dossier de JARVIS est protégé"
    return ""


_DANGER_PS = re.compile(
    r"clear-recyclebin|format-volume|\b(?:set|add)-mppreference|\breg(?:\.exe)?\s+(?:add|delete|import)\b|\b(?:stop|set|new|remove)-service\b|\bsc(?:\.exe)?\s+(?:stop|delete|config)\b|"
    r"set-executionpolicy|disable-netfirewallrule|set-netfirewallprofile|netsh\s+advfirewall|invoke-expression|\biex\b|downloadstring|invoke-webrequest|\biwr\b|\bcurl\b|\bwget\b|"
    r"\bbcdedit\b|\bdiskpart\b|cipher\s+/w|\bvssadmin\b|disable-computerrestore|enablelua", re.IGNORECASE)
_SUPPRESSION_FORCEE = re.compile(r"remove-item\b(?=.*-recurse)(?=.*-force)", re.IGNORECASE)
_LISTE_BLANCHE_PS = {"get-childitem", "get-item", "get-content", "get-process", "get-date", "get-computerinfo", "get-volume", "get-psdrive", "test-path",
                     "select-string", "select-object", "where-object", "sort-object", "measure-object", "format-table", "out-string"}
_ENCHAINEMENTS = re.compile(r";|&&|\|\||`|\$\(|>|<")


def commande_ps(cmd: str) -> tuple:
    """Verdict d'une commande PowerShell : libre si ce n'est que de la lecture, interdit si dangereuse, sinon à autoriser."""
    cmd = (cmd or "").strip()
    if not cmd:
        return INTERDIT, "commande vide"
    if _DANGER_PS.search(cmd) or _SUPPRESSION_FORCEE.search(cmd):
        return INTERDIT, "cette commande est trop dangereuse : je ne l'exécute pas"
    if not _ENCHAINEMENTS.search(cmd):
        morceaux = [m.strip() for m in cmd.split("|")]
        if all(m and m.split()[0].lower() in _LISTE_BLANCHE_PS for m in morceaux):
            return LIBRE, ""
    return AUTORISER, f"Exécuter cette commande PowerShell : {cmd[:120]} ?"


def _fenetre_sensible(titre: str) -> bool:
    from module.ecran_contexte import fenetre_sensible
    return bool(titre) and fenetre_sensible(titre)


def _ecrit_sur(outil: str, args: dict) -> list:
    """Chemins que l'outil modifie (pour vérifier qu'aucun n'est protégé)."""
    chemins = [args.get(c) for c in ("src", "dst", "chemin") if args.get(c)]
    if outil == "renommer" and args.get("chemin") and args.get("nouveau_nom"):
        chemins.append(os.path.join(os.path.dirname(args["chemin"]), args["nouveau_nom"]))
    return chemins


def _phrase(outil: str, args: dict) -> str:
    nom = lambda c: os.path.basename(str(c).rstrip("\\/")) or str(c)   # noqa: E731
    if outil in ("deplacer", "copier"):
        return f"{'Déplacer' if outil == 'deplacer' else 'Copier'} {nom(args.get('src', ''))} vers {args.get('dst', '')} ?"
    if outil == "renommer":
        return f"Renommer {nom(args.get('chemin', ''))} en {args.get('nouveau_nom', '')} ?"
    if outil == "mettre_a_la_corbeille":
        return f"Mettre {nom(args.get('chemin', ''))} à la corbeille ?"
    if outil == "creer_dossier":
        return f"Créer le dossier {args.get('chemin', '')} ?"
    if outil == "ecrire_fichier":
        return f"Écrire dans le fichier {args.get('chemin', '')} ?"
    if outil == "ouvrir_appli":
        return f"Ouvrir {args.get('nom', '')} ?"
    if outil == "fermer_appli":
        return f"Fermer {args.get('nom', '')} ?"
    if outil == "ecrire_presse_papiers":
        return "Remplacer le contenu de votre presse-papiers ?"
    return f"Autoriser {outil} ?"


def classer(outil: str, args: dict, ctx: dict) -> tuple:
    """(verdict, phrase). Pour AUTORISER la phrase est la question posée ; pour INTERDIT, la raison dite à l'agent."""
    args, ctx = args or {}, ctx or {}
    if outil in _AGISSENT_SUR_UNE_FENETRE and _fenetre_sensible(ctx.get("fenetre", "")):
        return INTERDIT, "cette fenêtre est sensible (banque, coffre-fort ou mots de passe) : faites-le vous-même"
    if outil in ("saisir", "cliquer_xy") and ctx.get("champ_secret"):
        return INTERDIT, "je ne saisis jamais de mot de passe, de code ou de numéro de carte"
    if outil == "executer_commande":
        return commande_ps(args.get("cmd", ""))
    if outil == "touche":
        return (INTERDIT, "cette combinaison supprime définitivement : je ne l'utilise pas") if _TOUCHES_INTERDITES.search(args.get("combinaison", "")) else (LIBRE, "")
    if outil == "cliquer":
        return (AUTORISER, f"Cliquer sur « {ctx.get('nom_cible', '')} » ?") if engage(ctx.get("nom_cible", "")) else (LIBRE, "")
    if outil == "cliquer_xy":
        if ctx.get("premier_clic_vision") or ctx.get("engage"):
            return AUTORISER, "Cliquer à cet endroit de l'écran ?"
        return LIBRE, ""
    if outil in _ECRITURES:
        for chemin in _ecrit_sur(outil, args):
            raison = chemin_interdit(chemin)
            if raison:
                return INTERDIT, raison
        return AUTORISER, _phrase(outil, args)
    if outil in _LIBRES:
        return LIBRE, ""
    return INTERDIT, f"outil inconnu : {outil}"
