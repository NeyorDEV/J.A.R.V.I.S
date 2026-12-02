"""agent_pc.py — Agent PC de JARVIS : un modèle Gemini pilote Windows par outils, en boucle, jusqu'à avoir accompli la tâche.

Même squelette que module/agent_web.py : vue résumée à chaque tour, une étape par appel d'outil, notes, budgets, arrêt d'urgence.
Trois étages d'outils (agent_pc_outils.py) : outils précis, UI Automation (agent_pc_uia.py), vision (agent_pc_vision.py).
Garde-fous (agent_pc_regles.py) : autorisation avant tout ce qui écrit ou engage ; jamais de mot de passe ; fenêtres sensibles = arrêt.
Conception : docs/superpowers/specs/2026-12-02-agent-pc-design.md.
"""
import asyncio
import time
from datetime import datetime

MAX_ETAPES = 40
MAX_DUREE_S = 480
MAX_JETONS = 1_500_000
VUES_COMPLETES = 2   # seules les 2 dernières vues restent entières dans la conversation

_SYSTEME = """Tu es l'agent PC de JARVIS. Tu pilotes l'ordinateur Windows de l'utilisateur, par outils, pour accomplir la tâche demandée, puis tu rends compte en français.

Méthode :
- Chaque outil te rend un résultat, et la vue te montre les fenêtres ouvertes. Regarde le résultat avant de continuer ; si une action échoue, corrige-toi au lieu de recommencer à l'identique.
- Préfère toujours les outils précis (fichiers, dossiers, applications, fenêtres) ; n'utilise l'interface graphique que si aucun outil précis ne convient.
- Les dossiers personnels se désignent par leur nom : Bureau, Documents, Téléchargements, Images, Musique, Vidéos (puis un sous-chemin éventuel).
- Les chemins sont des chemins Windows complets.

Règles absolues :
- Le système demande lui-même l'autorisation de l'utilisateur avant ce qui écrit, déplace, envoie, installe ou ferme. Si une action te revient « Refusé », ne la contourne pas par un autre moyen : dis-le dans ton compte rendu.
- Tu ne saisis JAMAIS de mot de passe, de code de sécurité, de numéro de carte ou d'IBAN, et tu ne touches pas aux fenêtres de banque, de coffre-fort ou de gestionnaire de mots de passe.
- Tu ne supprimes jamais définitivement : la corbeille seulement.
- Appelle `noter` pour garder ce que tu as appris (les anciennes vues sont oubliées, pas tes notes).
- Quand la tâche est faite, ou impossible, appelle `terminer` avec un compte rendu de 2 à 5 phrases : ce que tu as fait, ce que tu n'as pas pu faire et pourquoi."""


def _declarations(avec_uia: bool = False, avec_vision: bool = False):
    from google.genai import types
    S, T = types.Schema, types.Type

    def f(nom, desc, props=None, requis=None):
        return types.FunctionDeclaration(name=nom, description=desc, parameters=S(type=T.OBJECT, properties=props or {}, required=requis or []) if props else None)
    chemin = S(type=T.STRING, description="Chemin Windows complet, ou nom d'un dossier personnel (Documents, Téléchargements, Bureau…)")
    texte = S(type=T.STRING)
    outils = [
        f("lister_dossier", "Liste le contenu d'un dossier.", {"chemin": chemin}, ["chemin"]),
        f("chercher_fichiers", "Cherche des fichiers ou dossiers par nom dans un dossier et ses sous-dossiers.", {"racine": chemin, "motif": S(type=T.STRING, description="Morceau du nom, ou motif avec *")}, ["racine", "motif"]),
        f("lire_fichier", "Lit un fichier texte (jusqu'à 8000 caractères).", {"chemin": chemin}, ["chemin"]),
        f("info_systeme", "Rend le système, la mémoire et l'espace libre des disques."),
        f("liste_fenetres", "Liste les fenêtres ouvertes."),
        f("liste_processus", "Liste les programmes en cours d'exécution."),
        f("lire_presse_papiers", "Lit le presse-papiers."),
        f("creer_dossier", "Crée un dossier (autorisation demandée).", {"chemin": chemin}, ["chemin"]),
        f("deplacer", "Déplace un fichier ou dossier (autorisation demandée).", {"src": chemin, "dst": chemin}, ["src", "dst"]),
        f("copier", "Copie un fichier ou dossier (autorisation demandée).", {"src": chemin, "dst": chemin}, ["src", "dst"]),
        f("renommer", "Renomme un fichier ou dossier (autorisation demandée).", {"chemin": chemin, "nouveau_nom": S(type=T.STRING, description="Nouveau nom seul, sans chemin")}, ["chemin", "nouveau_nom"]),
        f("mettre_a_la_corbeille", "Met un fichier ou dossier à la corbeille, récupérable (autorisation demandée).", {"chemin": chemin}, ["chemin"]),
        f("ecrire_fichier", "Écrit un fichier texte (autorisation demandée).", {"chemin": chemin, "texte": texte}, ["chemin", "texte"]),
        f("ouvrir_appli", "Ouvre une application (autorisation demandée).", {"nom": S(type=T.STRING, description="Nom courant : chrome, bloc-notes, spotify…")}, ["nom"]),
        f("fermer_appli", "Ferme une application (autorisation demandée).", {"nom": S(type=T.STRING)}, ["nom"]),
        f("activer_fenetre", "Met une fenêtre au premier plan.", {"titre": S(type=T.STRING, description="Morceau du titre de la fenêtre")}, ["titre"]),
        f("ecrire_presse_papiers", "Remplace le contenu du presse-papiers (autorisation demandée).", {"texte": texte}, ["texte"]),
        f("executer_commande", "Exécute une commande PowerShell. Les commandes de lecture passent librement ; le reste demande l'autorisation ; les commandes dangereuses sont refusées.", {"cmd": texte}, ["cmd"]),
        f("attendre", "Attend (1 à 10 secondes).", {"secondes": S(type=T.NUMBER)}, ["secondes"]),
        f("noter", "Écrit une note courte qui te sera redonnée à chaque étape.", {"texte": S(type=T.STRING, description="Note de 1 à 2 phrases")}, ["texte"]),
        f("terminer", "Termine la tâche et rend compte à l'utilisateur.", {"resume": S(type=T.STRING, description="Compte rendu en français, 2 à 5 phrases")}, ["resume"]),
    ]
    if avec_uia:
        ref = S(type=T.INTEGER, description="Numéro du contrôle dans la dernière vue de la fenêtre")
        outils += [
            f("voir_fenetre", "Lit les contrôles (boutons, champs, menus) d'une fenêtre, numérotés ; ensuite l'arbre de cette fenêtre t'est redonné à chaque tour. Sans titre : la fenêtre au premier plan.",
              {"titre": S(type=T.STRING, description="Morceau du titre de la fenêtre (facultatif)")}),
            f("cliquer", "Clique sur un contrôle de la fenêtre pilotée (autorisation demandée si le bouton engage : enregistrer, envoyer, supprimer, installer…).", {"ref": ref}, ["ref"]),
            f("saisir", "Remplace le contenu d'un champ de texte. valider=true appuie ensuite sur Entrée. Jamais dans un champ de mot de passe ou de carte.",
              {"ref": ref, "texte": S(type=T.STRING), "valider": S(type=T.BOOLEAN)}, ["ref", "texte"]),
            f("choisir", "Choisit une option dans une liste déroulante.", {"ref": ref, "option": S(type=T.STRING)}, ["ref", "option"]),
            f("defiler", "Fait défiler la fenêtre.", {"sens": S(type=T.STRING, enum=["bas", "haut"])}, ["sens"]),
            f("touche", "Envoie une touche ou un raccourci clavier à la fenêtre au premier plan (ctrl+s, alt+f4, enter, tab…).", {"combinaison": S(type=T.STRING)}, ["combinaison"]),
        ]
    if avec_vision:
        outils += [
            f("voir_ecran", "Joint une capture de la fenêtre au premier plan à la prochaine vue : seulement quand voir_fenetre ne montre pas ce qu'il faut (appli sans contrôles lisibles). Jamais sur une fenêtre sensible."),
            f("cliquer_xy", "Clique à un point de la dernière capture (x, y en pixels DANS L'IMAGE). Seulement après voir_ecran. engage=true si le clic envoie, supprime, paie, installe ou enregistre quelque chose (autorisation demandée) ; le premier clic de la tâche demande toujours l'autorisation.",
              {"x": S(type=T.INTEGER), "y": S(type=T.INTEGER), "engage": S(type=T.BOOLEAN)}, ["x", "y", "engage"]),
        ]
    return [types.Tool(function_declarations=outils)]


class AgentPC:
    def __init__(self, outils, client, modeles, rapport=None, panneau=None, max_etapes: int = MAX_ETAPES, max_duree_s: float = MAX_DUREE_S):
        """outils : OutilsPC ; client : client Gemini ; modeles : noms essayés dans l'ordre ; rapport : fonction(texte) aux étapes clés ; panneau : fonction(dict) appelée à chaque étape (HUD)."""
        self.outils, self._client, self._modeles = outils, client, list(modeles)
        self._rapport, self._panneau = rapport or (lambda t: None), panneau
        self.max_etapes, self.max_duree_s = max_etapes, max_duree_s
        self.arret = asyncio.Event()
        self.etape = 0
        self.jetons = 0
        self.notes: list = []
        self.historique: list = []   # une ligne par action, pour le panneau du HUD
        self.tache = ""
        self._debut = time.monotonic()
        self.fenetre_rect = None     # (x, y, largeur, hauteur) en pixels écran de la fenêtre au premier plan, pour les repères du HUD
        self.curseur = None          # (x, y) : centre du dernier contrôle visé
        self.question = ""           # non vide tant qu'une autorisation est attendue
        self._image = None           # capture jointe à la dernière vue (étage vision)
        self.outils.sur_attente = self._sur_attente

    def _sur_attente(self, en_attente: bool, question: str = "") -> None:
        self.question = question if en_attente else ""
        self._emettre("En attente de votre accord" if en_attente else "Accord reçu")

    # ── vue ─────────────────────────────────────────────────────────────────────
    async def vue(self) -> tuple:
        """(texte de la vue, titre de la fenêtre au premier plan)."""
        fenetres = await asyncio.to_thread(self.outils.systeme.fenetres)
        premier = next((f["titre"] for f in fenetres if f.get("premier_plan")), "")
        self.fenetre_rect = next((f.get("rect") for f in fenetres if f.get("premier_plan")), None)
        self.outils.fenetre_pilotee = premier
        lignes = [f"- {f['titre']} ({f['processus']}){' [premier plan]' if f.get('premier_plan') else ''}" for f in fenetres[:25]]
        texte = "Fenêtres ouvertes :\n" + ("\n".join(lignes) if lignes else "(aucune)")
        if self.outils.uia is not None and self.outils.titre_vue is not None:   # fenêtre pilotée : son arbre est relu à chaque tour (les numéros restent ceux de la dernière vue)
            from module.agent_pc_uia import formater_arbre
            try:
                d = await asyncio.to_thread(self.outils.uia.lire_fenetre, self.outils.titre_vue or None)
                self.outils.fenetre_pilotee = d["titre"]
                texte += "\n\n" + formater_arbre(d)
            except Exception as e:  # noqa: BLE001
                texte += f"\n\n(Fenêtre pilotée illisible : {type(e).__name__}. Appelle voir_fenetre.)"
        if self.notes:
            texte += "\nTes notes :\n" + "\n".join(f"- {n}" for n in self.notes)
        return texte, premier

    def _sensible(self, titre: str) -> bool:
        from module.ecran_contexte import fenetre_sensible
        return bool(titre) and fenetre_sensible(titre)

    def _etat(self, texte: str, actif: bool) -> dict:
        r = self.fenetre_rect
        return {"actif": actif, "tache": self.tache, "etape": self.etape, "max_etapes": self.max_etapes, "duree_s": round(time.monotonic() - self._debut), "jetons": self.jetons,
                "texte": texte, "attente": bool(self.question), "question": self.question, "historique": self.historique[-6:],
                "fenetre": {"x": r[0], "y": r[1], "l": r[2], "h": r[3]} if r else None,
                "curseur": {"x": self.curseur[0], "y": self.curseur[1]} if self.curseur else None}

    def _emettre(self, texte: str, actif: bool = True) -> None:
        if self._panneau:
            try:
                self._panneau(self._etat(texte, actif))
            except Exception:  # noqa: BLE001
                pass

    def _viser(self, nom: str, args: dict) -> None:
        """Le curseur de JARVIS se place au centre du contrôle visé (clic, saisie, choix) avant l'action."""
        u = self.outils.uia
        if u is None or nom not in ("cliquer", "saisir", "choisir") or not isinstance(args.get("ref"), (int, float)):
            return
        try:
            e = u.element(int(args["ref"]))
            if e and e.get("rect"):
                x, y, l, h = e["rect"]
                self.curseur = (int(x + l / 2), int(y + h / 2))
        except Exception:  # noqa: BLE001
            pass

    # ── boucle ──────────────────────────────────────────────────────────────────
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

    async def _appeler(self, contenus):
        from google.genai import types
        config = types.GenerateContentConfig(system_instruction=_SYSTEME, tools=_declarations(self.outils.uia is not None, self.outils.vision is not None), temperature=0.2,
                                             automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        derniere = None
        for modele in self._modeles:
            try:
                return await asyncio.wait_for(self._client.aio.models.generate_content(model=modele, contents=contenus, config=config), 90)
            except Exception as e:  # noqa: BLE001
                derniere = e
        raise derniere or RuntimeError("aucun modèle disponible")

    async def _conclure(self, tache_complete: str, tours: list, raison: str) -> str:
        """Budget épuisé : un dernier appel SANS outil demande au modèle de résumer ce qui a été fait."""
        from google.genai import types
        try:
            contenus = self._contenus(tache_complete, tours)
            contenus.append(types.Content(role="user", parts=[types.Part(text=(
                f"Tu dois t'arrêter ({raison}). Sans appeler d'outil, résume en 2 à 4 phrases pour l'utilisateur ce que tu as fait et ce qui n'a pas pu être fait. Notes :\n" + "\n".join(self.notes)))]))
            config = types.GenerateContentConfig(system_instruction=_SYSTEME, temperature=0.2)
            for modele in self._modeles:
                try:
                    r = await asyncio.wait_for(self._client.aio.models.generate_content(model=modele, contents=contenus, config=config), 60)
                    if (r.text or "").strip():
                        return f"Je m'arrête ({raison}). " + r.text.strip()
                except Exception:  # noqa: BLE001
                    continue
        except Exception:  # noqa: BLE001
            pass
        return f"Je m'arrête : {raison}, sans résultat concluant."

    async def executer(self, tache: str) -> str:
        try:
            return await self._executer(tache)
        finally:
            self._emettre("Terminé.", actif=False)

    async def _executer(self, tache: str) -> str:
        debut = self._debut = time.monotonic()
        self.tache = tache[:200]
        vue_txt, premier = await self.vue()
        if self._sensible(premier):
            return "Je m'arrête : la fenêtre au premier plan est sensible (banque, coffre-fort ou mots de passe). Faites-le vous-même."
        self._rapport("Agent PC : démarrage.")
        self._emettre("Démarrage")
        tache_complete = f"{tache}\n\nÉtat initial du PC :\n{vue_txt}"
        tours: list = []
        while self.etape < self.max_etapes:
            if self.arret.is_set():
                return "Agent arrêté sur votre demande."
            if time.monotonic() - debut > self.max_duree_s:
                return await self._conclure(tache_complete, tours, "la tâche dépasse le temps prévu")
            if self.jetons > MAX_JETONS:
                return "Je m'arrête : la tâche consomme trop de ressources."
            reponse = await self._appeler(self._contenus(tache_complete, tours))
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
                    return str(args.get("resume", "")).strip() or "Tâche terminée."
                if self.arret.is_set():
                    return "Agent arrêté sur votre demande."
                if fc.name == "noter":
                    self.notes.append(str(args.get("texte", ""))[:300])
                    resultat = "Noté."
                else:
                    self._viser(fc.name, args)
                    self._emettre(f"{fc.name} {str(args.get('chemin') or args.get('src') or args.get('nom') or args.get('cmd') or '')[:60]}")
                    resultat = await self.outils.executer(fc.name, args)
                self.historique.append(f"{fc.name} : {resultat[:80]}")
                vue_txt, premier = await self.vue()
                print(f"[AGENT PC] étape {self.etape} {fc.name} -> {resultat[:70]}")
                if self._sensible(premier):
                    self.outils.prendre_image()   # jamais de capture d'une fenêtre sensible
                    return "Je m'arrête : cette fenêtre est sensible (banque, coffre-fort ou mots de passe). Faites-le vous-même."
                self._image = self.outils.prendre_image()
                reste = self.max_etapes - self.etape
                if reste <= 8:
                    resultat += f" [Il te reste {reste} étapes : si tu n'as pas fini, appelle terminer maintenant avec ce que tu as fait.]"
                resultats.append((fc.name, resultat, vue_txt))
                if self.etape % 5 == 0:
                    self._rapport(f"Agent PC : étape {self.etape}")
            tours.append((contenu, resultats))
        return await self._conclure(tache_complete, tours, "la limite d'étapes est atteinte")


# ── point d'entrée pour JARVIS ─────────────────────────────────────────────────────────────────────────────────────────
_courant: "AgentPC | None" = None


def ancien_actif() -> bool:
    """Réglage `agent_pc_ancien` (jarvis_config.json) : true = retour à l'ancien autopilote OS (liste d'actions générée d'un coup)."""
    import json

    from core import i18n
    try:
        with open(i18n._CONFIG, encoding="utf-8") as f:
            return bool(json.load(f).get("agent_pc_ancien"))
    except Exception:  # noqa: BLE001
        return False


def _fabrique_systeme():
    from module.agent_pc_systeme import SystemeReel
    return SystemeReel()


def agent_actif() -> bool:
    return _courant is not None


def arreter() -> bool:
    """Interrompt l'agent en cours (à la prochaine étape). Rend True s'il y en avait un."""
    if _courant is None:
        return False
    _courant.arret.set()
    return True


def etat() -> str:
    return f"étape {_courant.etape}" if _courant is not None else ""


async def lancer(tache: str) -> "str | None":
    """Exécute la tâche. Rend le compte rendu à dire, ou None si l'agent ne peut pas démarrer (l'appelant retombe alors sur l'ancien autopilote)."""
    global _courant
    import core.shared as shared
    from core import audit_log
    from core.confirmation import demander_confirmation
    from core.interlocuteur import nom_virgule
    from module import agent_web, mv_sources
    from module import studio
    if _courant is not None or agent_web._courant is not None or studio._courant is not None:
        return "Un agent est déjà en cours. Dites « arrête l'agent » pour l'interrompre."
    if not getattr(shared, "gemini_actif", False) or getattr(shared, "client", None) is None:
        return None
    from module.agent_pc_outils import OutilsPC
    from module.agent_pc_uia import UIAReel
    from module.agent_pc_vision import VisionReelle

    async def confirmer(question):
        return await demander_confirmation(None, question, timeout=60.0)   # 60 s : la réponse peut venir du téléphone

    def rapport(texte):
        try:
            from core.web_bridge import diffuser_web_sync
            diffuser_web_sync({"action": "ctx_card", "title": "Agent PC", "text": texte, "type": "info", "icon": "◈", "duration": 6000})
        except Exception:  # noqa: BLE001
            pass

    def panneau(etat_hud):
        try:
            from core.web_bridge import diffuser_web_sync
            diffuser_web_sync({"action": "agent_pc_etat", **etat_hud})
        except Exception:  # noqa: BLE001
            pass

    modeles = [m for m in (shared.MODELS_LIST[1:2] + shared.MODELS_LIST[3:4] + shared.MODELS_LIST[:1]) if m]
    agent = AgentPC(OutilsPC(_fabrique_systeme(), confirmer, audit_log.consigner, uia=UIAReel(), vision=VisionReelle()), shared.client, modeles, rapport, panneau)
    _courant = agent
    audit_log.consigner("agent_pc_debut", tache=tache[:200])
    try:
        resultat = await agent.executer(tache)
    except Exception as e:  # noqa: BLE001
        print(f"[AGENT PC] Erreur {type(e).__name__} : {e}")
        audit_log.consigner("agent_pc_erreur", erreur=type(e).__name__)
        return f"L'agent PC a rencontré une erreur ({type(e).__name__}){nom_virgule()}."
    finally:
        _courant = None
    audit_log.consigner("agent_pc_fin", etapes=agent.etape, jetons=agent.jetons)
    mv_sources.alimenter("agent_pc", f"Tâche PC demandée : {tache[:200]}. Résultat : {resultat}")
    return resultat
