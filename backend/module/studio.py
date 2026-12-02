"""studio.py — Studio de création de JARVIS : un agent développeur écrit, exécute (dans Docker), teste et versionne des projets, par outils, en boucle.

Même squelette que module/agent_pc.py. Outils : studio_outils.py ; règles : studio_regles.py ; projets et versions : studio_projets.py ;
exécution confinée : studio_execution.py. Conception : docs/superpowers/specs/2026-12-02-studio-creation-design.md.
"""
import asyncio
import os
import time
from datetime import datetime

from module.studio_gabarit import CONVENTIONS, creer_gabarit

MAX_ETAPES = 60
MAX_DUREE_S = 1200
MAX_JETONS = 1_500_000
VUES_COMPLETES = 2

_SYSTEME = """Tu es l'agent développeur de JARVIS (le studio de création). À partir d'une demande en français, tu construis ou modifies un projet logiciel (site, script, outil, appli, bot…) dans son dossier, puis tu rends compte en français.

Méthode :
- Regarde d'abord l'état du projet (la vue liste ses fichiers). Lis avant de modifier. Avance par petites étapes et vérifie chaque résultat.
- Si l'exécution est disponible, lance le code, lis les erreurs et corrige-les ; écris des tests simples et lance-les. Sans exécution (Docker indisponible), appelle une fois `activer_execution` si le projet a besoin d'être lancé ou testé ; si l'exécution reste indisponible, dis-le clairement et ne prétends jamais avoir testé.
- Quand une version marche, appelle `figer_version` avec un message court. Tu peux revenir en arrière avec `versions` et `revenir`.
- Tous les chemins sont relatifs au projet. Tu ne peux ni lire ni écrire hors du projet.

Règles absolues :
- Le système demande lui-même l'autorisation de l'utilisateur pour internet, l'installation de paquets, un serveur d'aperçu, la suppression du projet. Si une action revient « Refusé », ne la contourne pas : dis-le dans ton compte rendu.
- N'écris jamais de clé API, de mot de passe ni de donnée personnelle dans le projet ; n'en demande pas.
- Appelle `noter` pour garder ce que tu as appris (les anciennes vues sont oubliées, pas tes notes).
- Quand la demande est réalisée, ou impossible, appelle `terminer` avec un compte rendu de 2 à 5 phrases : ce qui existe, comment l'utiliser, ce qui n'a pas été testé."""
_SYSTEME += "\n\n" + CONVENTIONS


def _declarations(avec_execution: bool = False):
    from google.genai import types
    S, T = types.Schema, types.Type

    def f(nom, desc, props=None, requis=None):
        return types.FunctionDeclaration(name=nom, description=desc, parameters=S(type=T.OBJECT, properties=props or {}, required=requis or []) if props else None)
    chemin = S(type=T.STRING, description="Chemin relatif au dossier du projet, avec des /")
    outils = [
        f("lister_projet", "Liste les fichiers du projet (ou d'un sous-dossier).", {"chemin": chemin}),
        f("lire", "Lit un fichier du projet (8000 caractères au plus).", {"chemin": chemin}, ["chemin"]),
        f("ecrire", "Écrit (ou remplace) un fichier du projet, sous-dossiers créés au besoin.", {"chemin": chemin, "texte": S(type=T.STRING)}, ["chemin", "texte"]),
        f("renommer", "Renomme ou déplace un fichier du projet.", {"chemin": chemin, "nouveau_chemin": chemin}, ["chemin", "nouveau_chemin"]),
        f("supprimer", "Supprime un fichier ou dossier du projet.", {"chemin": chemin}, ["chemin"]),
        f("figer_version", "Enregistre une version du projet dans son historique, après un contrôle de syntaxe (force=true pour figer un travail en cours malgré une erreur).", {"message": S(type=T.STRING), "force": S(type=T.BOOLEAN)}, ["message"]),
        f("versions", "Liste les versions enregistrées du projet."),
        f("revenir", "Ramène le projet à une version (autorisation si des changements ne sont pas figés).", {"version": S(type=T.STRING)}, ["version"]),
        f("comparer", "Résume les différences entre deux versions.", {"a": S(type=T.STRING), "b": S(type=T.STRING)}, ["a", "b"]),
        f("apercu", "Montre le projet : type 'site' (pages statiques, sans Docker), 'serveur' (commande + port, Docker, autorisation) ou 'sortie' (dernière sortie).",
          {"type": S(type=T.STRING, enum=["site", "serveur", "sortie"]), "commande": S(type=T.STRING), "port": S(type=T.INTEGER)}, ["type"]),
        f("arreter_apercu", "Arrête l'aperçu en cours."),
        f("capture_apercu", "Joint une capture de la page ENTIÈRE de l'aperçu du site à la prochaine vue, pour vérifier le visuel. largeur : 1280 (bureau, défaut) ou 390 (mobile).", {"largeur": S(type=T.INTEGER)}),
        f("essai_site", "Essaie le site dans un vrai navigateur à 1280, 768 et 390 px : erreurs JavaScript, requêtes en échec, images cassées, débordement, contrastes, focus clavier, menu mobile, pages liées. Obligatoire avant de terminer un site ; à relancer après chaque correction."),
        f("verifier_site", "Contrôle statique du site : images vides ou manquantes, liens morts, texte de remplissage, accessibilité de base. À lancer avant de terminer."),
        f("generer_image", "Génère une image (illustration, photo, fond) et l'écrit dans le projet, ex. assets/hero.jpg. prompt en anglais, précis et détaillé (sujet, style, lumière). 12 au plus.",
          {"prompt": S(type=T.STRING), "chemin": S(type=T.STRING, description="assets/nom.jpg (.png, .jpg, .jpeg ou .webp)")}, ["prompt", "chemin"]),
        f("attendre", "Attend (1 à 10 secondes).", {"secondes": S(type=T.NUMBER)}, ["secondes"]),
        f("noter", "Écrit une note courte qui te sera redonnée à chaque étape.", {"texte": S(type=T.STRING)}, ["texte"]),
        f("terminer", "Termine la demande et rend compte à l'utilisateur. Refusé tant que le projet n'a pas de test, ou que les tests n'ont pas passé depuis la dernière modification.", {"resume": S(type=T.STRING)}, ["resume"]),
    ]
    outils.append(f("chercher_doc", "Cherche sur le web la documentation d'une bibliothèque ou d'une API (lecture seule).", {"requete": S(type=T.STRING)}, ["requete"]))
    outils.append(f("promouvoir_competence", "Copie le projet (un script .py d'entrée) dans les compétences de JARVIS, NON approuvée : l'utilisateur doit la relire (autorisation demandée).",
                    {"nom": S(type=T.STRING, description="minuscules, chiffres, - et _"), "description": S(type=T.STRING), "script": S(type=T.STRING, description="Fichier .py d'entrée, main.py par défaut"),
                     "declencheurs": S(type=T.STRING, description="Phrases qui lancent la compétence, séparées par des virgules (facultatif)")}, ["nom", "description"]))
    if not avec_execution:
        outils.append(f("activer_execution", "L'exécution est indisponible (Docker absent ou arrêté) : demande à l'utilisateur de l'installer ou de le démarrer (autorisation demandée, une seule fois par demande)."))
    if avec_execution:
        outils += [
            f("executer", "Exécute une commande shell DANS le conteneur du projet (python, node, pip…). reseau=true demande l'autorisation d'accéder à internet.",
              {"commande": S(type=T.STRING), "reseau": S(type=T.BOOLEAN)}, ["commande"]),
            f("tester", "Lance la suite de tests du projet (pytest, npm test…)."),
            f("installer_paquets", "Installe des paquets dans le projet (autorisation internet demandée).",
              {"gestionnaire": S(type=T.STRING, enum=["pip", "npm"]), "paquets": S(type=T.ARRAY, items=S(type=T.STRING))}, ["gestionnaire", "paquets"]),
        ]
    return [types.Tool(function_declarations=outils)]


class AgentDev:
    def __init__(self, outils, client, modeles, rapport=None, panneau=None, max_etapes: int = MAX_ETAPES, max_duree_s: float = MAX_DUREE_S):
        """outils : OutilsDev ; client : client Gemini ; modeles : noms essayés dans l'ordre ; rapport : fonction(texte) ; panneau : fonction(dict) à chaque étape (HUD)."""
        self.outils, self._client, self._modeles = outils, client, list(modeles)
        self._rapport, self._panneau = rapport or (lambda t: None), panneau
        self.max_etapes, self.max_duree_s = max_etapes, max_duree_s
        self.arret = asyncio.Event()
        self.etape = 0
        self.jetons = 0
        self.notes: list = []
        self.historique: list = []
        self.demande = ""
        self.question = ""
        self._refus_fin = 0           # `terminer` refusé au plus 2 fois (tests absents ou en échec), puis accepté avec le bilan
        self.apercu = None            # {"type", "url"} renseigné par les outils d'aperçu
        self._image = None
        self._debut = time.monotonic()
        self.outils.sur_attente = self._sur_attente

    @property
    def projet(self) -> str:
        return self.outils.projet

    def _sur_attente(self, en_attente: bool, question: str = "") -> None:
        self.question = question if en_attente else ""
        self._emettre("En attente de votre accord" if en_attente else "Accord reçu")

    def _docker(self) -> str:
        try:
            return self.outils.ctx_docker()
        except Exception:  # noqa: BLE001
            return "absent"

    def vue(self) -> str:
        etat = self._docker()
        try:
            fichiers = self.outils._o_lister_projet({})
        except Exception:  # noqa: BLE001
            fichiers = "(illisible)"
        t = f"Projet : {self.projet}\nExécution : {'disponible (Docker prêt)' if etat == 'pret' else 'INDISPONIBLE (Docker ' + etat + ') : écris et versionne seulement'}\nFichiers :\n{fichiers}"
        if self.outils.derniere_sortie:
            t += f"\nDernière sortie :\n{self.outils.derniere_sortie[-1500:]}"
        if self.notes:
            t += "\nTes notes :\n" + "\n".join(f"- {n}" for n in self.notes)
        return t

    def _etat(self, texte: str, actif: bool) -> dict:
        try:
            fichiers = [ligne.split(" (")[0] for ligne in self.outils._o_lister_projet({}).splitlines()[:12]]
            version = (self.outils.projets.versions(self.projet) or [{"id": ""}])[0]["id"]
        except Exception:  # noqa: BLE001
            fichiers, version = [], ""
        return {"actif": actif, "projet": self.projet, "version": version, "demande": self.demande, "etape": self.etape, "max_etapes": self.max_etapes,
                "duree_s": round(time.monotonic() - self._debut), "jetons": self.jetons, "texte": texte, "attente": bool(self.question), "question": self.question,
                "fichiers": fichiers, "sortie": self.outils.derniere_sortie[-600:], "historique": self.historique[-6:], "apercu": getattr(self.outils, "apercu", None), "docker": self._docker()}

    def _emettre(self, texte: str, actif: bool = True) -> None:
        if self._panneau:
            try:
                self._panneau(self._etat(texte, actif))
            except Exception:  # noqa: BLE001
                pass

    def _contenus(self, demande: str, tours: list):
        from google.genai import types
        debut = f"Nous sommes le {datetime.now().strftime('%A %d/%m/%Y')}, il est {datetime.now().strftime('%H:%M')}.\nDemande de l'utilisateur : {demande}"
        contenus = [types.Content(role="user", parts=[types.Part(text=debut)])]
        for k, (reponse_modele, resultats) in enumerate(tours):
            contenus.append(reponse_modele)
            recent = k >= len(tours) - VUES_COMPLETES
            parts = [types.Part.from_function_response(name=n, response={"resultat": r, "vue": v if recent else "(vue supprimée : trop ancienne)"}) for n, r, v in resultats]
            if self._image and k == len(tours) - 1:
                parts.append(types.Part.from_bytes(data=self._image, mime_type="image/jpeg"))
            contenus.append(types.Content(role="user", parts=parts))
        return contenus

    async def _appeler(self, contenus):
        from google.genai import types
        config = types.GenerateContentConfig(system_instruction=_SYSTEME, tools=_declarations(self._docker() == "pret"), temperature=0.2,
                                             automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        derniere = None
        for modele in self._modeles:
            try:
                return await asyncio.wait_for(self._client.aio.models.generate_content(model=modele, contents=contenus, config=config), 90)
            except Exception as e:  # noqa: BLE001
                derniere = e
        raise derniere or RuntimeError("aucun modèle disponible")

    async def _conclure(self, demande_complete: str, tours: list, raison: str) -> str:
        from google.genai import types
        try:
            contenus = self._contenus(demande_complete, tours)
            contenus.append(types.Content(role="user", parts=[types.Part(text=(
                f"Tu dois t'arrêter ({raison}). Sans appeler d'outil, résume en 2 à 4 phrases pour l'utilisateur ce qui existe dans le projet et ce qui reste à faire. Notes :\n" + "\n".join(self.notes)))]))
            config = types.GenerateContentConfig(system_instruction=_SYSTEME, temperature=0.2)
            for modele in self._modeles:
                try:
                    r = await asyncio.wait_for(self._client.aio.models.generate_content(model=modele, contents=contenus, config=config), 60)
                    if (r.text or "").strip():
                        return f"Je m'arrête ({raison}). " + r.text.strip() + " " + self.outils.bilan()
                except Exception:  # noqa: BLE001
                    continue
        except Exception:  # noqa: BLE001
            pass
        return f"Je m'arrête : {raison}, sans résultat concluant."

    async def executer(self, demande: str) -> str:
        try:
            return await self._executer(demande)
        finally:
            self._emettre("Terminé.", actif=False)

    async def _executer(self, demande: str) -> str:
        debut = self._debut = time.monotonic()
        self.demande = demande[:200]
        self._rapport(f"Studio : projet {self.projet}.")
        self._emettre("Démarrage")
        demande_complete = f"{demande}\n\nProjet : {self.projet}"
        tours: list = []
        while self.etape < self.max_etapes:
            if self.arret.is_set():
                return "Agent arrêté sur votre demande."
            if time.monotonic() - debut > self.max_duree_s:
                return await self._conclure(demande_complete, tours, "la demande dépasse le temps prévu")
            if self.jetons > MAX_JETONS:
                return "Je m'arrête : la demande consomme trop de ressources."
            reponse = await self._appeler(self._contenus(demande_complete, tours))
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
                    refus = self.outils.refus_de_terminer() if self._refus_fin < 2 else None
                    if not refus:
                        bilan = await asyncio.to_thread(self.outils.finaliser)
                        return ((str(args.get("resume", "")).strip() or "Demande terminée.") + " " + bilan).strip()
                    self._refus_fin += 1
                if self.arret.is_set():
                    return "Agent arrêté sur votre demande."
                if fc.name == "terminer":
                    resultat = f"Refusé : {refus}."
                elif fc.name == "noter":
                    self.notes.append(str(args.get("texte", ""))[:300])
                    resultat = "Noté."
                elif fc.name == "attendre":
                    await asyncio.sleep(max(0.0, min(float(args.get("secondes") or 1), 10.0)))
                    resultat = "Attendu."
                else:
                    self._emettre(f"{fc.name} {str(args.get('chemin') or args.get('commande') or args.get('message') or '')[:60]}")
                    resultat = await self.outils.executer(fc.name, args)
                self.historique.append(f"{fc.name} : {resultat[:80]}")
                self._image = self.outils.prendre_image() if hasattr(self.outils, "prendre_image") else None
                print(f"[STUDIO] étape {self.etape} {fc.name} -> {resultat[:70]}")
                reste = self.max_etapes - self.etape
                if reste <= 8:
                    resultat += f" [Il te reste {reste} étapes : si tu n'as pas fini, appelle terminer maintenant avec ce que tu as fait.]"
                resultats.append((fc.name, resultat, self.vue()))
                if self.etape % 5 == 0:
                    self._rapport(f"Studio : étape {self.etape}")
            tours.append((contenu, resultats))
        return await self._conclure(demande_complete, tours, "la limite d'étapes est atteinte")


# ── point d'entrée pour JARVIS ─────────────────────────────────────────────────────────────────────────────────────────
_courant: "AgentDev | None" = None
dernier_projet: "str | None" = None   # dernier projet travaillé : « reviens à la version précédente », « mets ça dans mes compétences »


def racine_projets() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sandbox")


def studio_actif() -> bool:
    return _courant is not None


def arreter() -> bool:
    """Interrompt l'agent en cours (à la prochaine étape) et coupe les conteneurs et aperçus. Rend True s'il y en avait un."""
    if _courant is None:
        return False
    _courant.arret.set()
    try:
        ex = _courant.outils.executeur
        if ex is not None:
            ex.arreter_tout()
        _courant.outils.arreter_apercu_sync()
    except Exception:  # noqa: BLE001
        pass
    return True


def etat() -> str:
    return f"étape {_courant.etape} sur le projet {_courant.projet}" if _courant is not None else ""


def _autre_agent_actif() -> bool:
    from module import agent_pc, agent_web
    return agent_pc._courant is not None or agent_web._courant is not None


async def lancer(demande: str, projet: "str | None" = None) -> "str | None":
    """Exécute la demande. Rend le compte rendu à dire, ou None si le studio ne peut pas démarrer (Gemini inactif)."""
    global _courant, dernier_projet
    import core.shared as shared
    from core import audit_log
    from core.confirmation import demander_confirmation
    from core.interlocuteur import nom_virgule
    from module import mv_sources
    if _courant is not None or _autre_agent_actif():
        return "Un agent est déjà en cours. Dites « arrête l'agent » pour l'interrompre."
    if not getattr(shared, "gemini_actif", False) or getattr(shared, "client", None) is None:
        return None
    from module.studio_execution import ExecuteurDocker, etat_docker
    from module.studio_outils import OutilsDev
    from module.studio_projets import Projets
    from module.studio_regles import slugifier

    projets = Projets(racine_projets())
    try:
        if projet:
            nom = slugifier(projet)
            projets.dossier(nom)
            projets.ouvrir(nom)
        else:
            nom = projets.creer(demande[:40])
            creer_gabarit(projets.dossier(nom), nom, demande)
    except FileNotFoundError:
        return f"Je ne trouve pas de projet « {projet} »{nom_virgule()}."

    dernier_projet = nom

    async def confirmer(question):
        return await demander_confirmation(None, question, timeout=60.0)

    def rapport(texte):
        try:
            from core.web_bridge import diffuser_web_sync
            diffuser_web_sync({"action": "ctx_card", "title": "Studio", "text": texte, "type": "info", "icon": "◈", "duration": 6000})
        except Exception:  # noqa: BLE001
            pass

    def panneau(etat_hud):
        try:
            from core.web_bridge import diffuser_web_sync
            diffuser_web_sync({"action": "studio_etat", **etat_hud})
        except Exception:  # noqa: BLE001
            pass

    modeles = [m for m in (shared.MODELS_LIST[1:2] + shared.MODELS_LIST[3:4] + shared.MODELS_LIST[:1]) if m]
    outils = OutilsDev(projets, nom, confirmer, audit_log.consigner, executeur=ExecuteurDocker(), ctx_docker=etat_docker)
    agent = AgentDev(outils, shared.client, modeles, rapport, panneau)
    _courant = agent
    audit_log.consigner("studio_debut", projet=nom, demande=demande[:200])
    try:
        resultat = await agent.executer(demande)
    except Exception as e:  # noqa: BLE001
        print(f"[STUDIO] Erreur {type(e).__name__} : {e}")
        audit_log.consigner("studio_erreur", erreur=type(e).__name__)
        return f"Le studio a rencontré une erreur ({type(e).__name__}){nom_virgule()}."
    finally:
        try:
            outils.executeur.arreter_tout()
            outils.arreter_apercu_sync()
        except Exception:  # noqa: BLE001
            pass
        _courant = None
    audit_log.consigner("studio_fin", projet=nom, etapes=agent.etape, jetons=agent.jetons)
    mv_sources.alimenter("studio", f"Projet « {nom} » : {demande[:200]}. Résultat : {resultat}")
    return resultat
