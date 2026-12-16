"""
intent_dispatcher.py — Routeur d'intentions par function calling Gemini.

Quand aucun resolver par mots-clés n'a compris la phrase, on demande à un
modèle rapide de la mapper sur une intention connue. Chaque intention est
traduite en "phrase canonique" — une formulation que les resolvers existants
comprennent — puis repassée dans la chaîne de resolvers par main2.py.

Un faux négatif (pas d'appel de fonction) fait simplement suivre le chemin
historique vers interroger_ia : le dispatch est un raccourci, jamais un mur.
"""

import re
import unicodedata
from google.genai import types
from core.ai_clients import client_gemini as client

# Modèle rapide et peu coûteux : le routage est une tâche simple
INTENT_MODEL = "gemini-3.1-flash-lite"

_SYSTEM_INSTRUCTION = (
    "Tu es le routeur d'intentions de JARVIS, un assistant vocal domestique français. "
    "La phrase de l'utilisateur n'a pas été reconnue par les commandes par mots-clés. "
    "Si elle correspond CLAIREMENT et SANS AMBIGUÏTÉ à une des fonctions disponibles, appelle cette fonction. "
    "Sinon (conversation, question générale, demande d'information, requête complexe, "
    "phrase vague, interjection, ponctuation isolée, bruit de transcription, ou simplement "
    "le mot de réveil « jarvis » seul sans suite exploitable), "
    "ne fais AUCUN appel de fonction et ne réponds rien. "
    "Les fonctions tache_pc, tache_studio et tache_web sont faites pour des demandes dites en langage naturel, sans mot-clé : l'utilisateur n'a pas à nommer l'agent. "
    "Si la demande est un travail à faire sur son PC, un logiciel à écrire ou une démarche sur un site, appelle-les même si la phrase est une question (« combien de fichiers… »). "
    "En cas de doute, NE PAS appeler de fonction : un faux négatif est sans conséquence "
    "(la conversation continue normalement), un faux positif peut déclencher une action "
    "réelle non voulue par l'utilisateur. "
    "L'utilisateur peut parler anglais : comprends-le de la même façon (les arguments, comme un titre de chanson ou une ville, restent tels qu'il les dit)."
)

_FUNCTION_DECLARATIONS = [
    {
        "name": "afficher_widget",
        "description": "Afficher ou masquer un widget du HUD : calendrier, météo ou lecteur de musique.",
        "parameters": {
            "type": "object",
            "properties": {
                "widget": {"type": "string", "enum": ["calendrier", "meteo", "musique"]},
                "visible": {"type": "boolean", "description": "true pour afficher, false pour masquer"},
            },
            "required": ["widget", "visible"],
        },
    },
    {
        "name": "tache_pc",
        "description": "Accomplir une TÂCHE sur l'ordinateur de l'utilisateur à sa place, ou répondre à une question qui demande de regarder dans son PC : ranger, trier, déplacer, copier ou renommer des fichiers et dossiers, "
                       "retrouver un fichier, compter ou lister des fichiers (« combien de fichiers dans mes Téléchargements », « qu'est-ce qu'il y a sur mon Bureau »), vider ou nettoyer un dossier, "
                       "régler un paramètre de Windows, utiliser une application du PC pour une opération précise. "
                       "Pas pour simplement ouvrir une application nommée (lancer_application), ni pour une démarche sur un site web (tache_web).",
        "parameters": {
            "type": "object",
            "properties": {"tache": {"type": "string", "description": "La demande complète, reformulée avec tous ses détails (dossier, type de fichiers, application…)"}},
            "required": ["tache"],
        },
    },
    {
        "name": "tache_studio",
        "description": "CRÉER ou MODIFIER un logiciel : un outil, un script, un programme, une appli, un bot, un petit service, ou un projet de code déjà commencé (écrire le code, le tester, le corriger). "
                       "Exemples : « fais-moi un script qui compte les mots d'un texte », « code-moi un bot Discord », « corrige le bug de mon projet ». "
                       "Pas pour un simple site web vitrine (le mode site web de l'essaim s'en charge), ni pour agir sur le PC (tache_pc).",
        "parameters": {
            "type": "object",
            "properties": {"demande": {"type": "string", "description": "La demande complète, avec tous ses détails (ce que le programme doit faire, langage éventuel, nom du projet à modifier)"}},
            "required": ["demande"],
        },
    },
    {
        "name": "tache_atelier",
        "description": "MODÉLISER un objet 3D pour l'impression ou la CAO : pièce mécanique, support, boîtier, engrenage, embout, vase, adaptateur (« modélise-moi un embout de tournevis Torx T7 », « fais-moi un support de téléphone en 3D »), "
                       "ou modifier la pièce en cours. Pas pour un logiciel (tache_studio), ni pour une image ou un dessin.",
        "parameters": {
            "type": "object",
            "properties": {"demande": {"type": "string", "description": "L'objet voulu avec toutes ses cotes connues (type de pièce, dimensions, norme)"}},
            "required": ["demande"],
        },
    },
    {
        "name": "tache_video",
        "description": "CRÉER une VIDÉO (clip animé) à partir d'une description (« tourne-moi un petit clip d'un chat astronaute »), ou retoucher la vidéo affichée. "
                       "Pas pour lire, mettre en pause ou chercher une vidéo existante, ni pour une image.",
        "parameters": {
            "type": "object",
            "properties": {"demande": {"type": "string", "description": "Ce que montre la vidéo, avec la durée en secondes si elle est dite ; pour une retouche, commencer par « modifie la vidéo : »"}},
            "required": ["demande"],
        },
    },
    {
        "name": "tache_web",
        "description": "Accomplir une TÂCHE sur des sites web à la place de l'utilisateur : trouver ou prendre un rendez-vous (médecin, dentiste, Doctolib…), voir des créneaux "
                       "ou des disponibilités, réserver (restaurant, hôtel, train, vol, billets), comparer des prix, commander, remplir un formulaire, faire une démarche en ligne. "
                       "À CHOISIR à la place de lancer_application dès que la phrase demande un résultat à obtenir sur un site, même si un site ou un navigateur est nommé.",
        "parameters": {
            "type": "object",
            "properties": {"tache": {"type": "string", "description": "La demande complète, reformulée avec tous ses détails (lieu, jour, spécialité, budget…)"}},
            "required": ["tache"],
        },
    },
    {
        "name": "lancer_application",
        # (l'exemple « spotify » faisait ouvrir Spotify pour « j'aimerais écouter de la musique »,
        #  au lieu de la musique par défaut — Deezer : c'est le rôle de controle_musique)
        "description": "Ouvrir/lancer une application ou un logiciel sur le PC nommé explicitement, SANS autre tâche. "
                       "Pas pour une envie d'écouter de la musique : utiliser controle_musique ou jouer_musique_recherche. "
                       "Pas pour une recherche ou une démarche sur un site (rendez-vous, réservation…) : utiliser tache_web.",
        "parameters": {
            "type": "object",
            "properties": {"nom": {"type": "string", "description": "Nom de l'application, ex: chrome, discord"}},
            "required": ["nom"],
        },
    },
    {
        "name": "fermer_application",
        "description": "Fermer/quitter une application sur le PC.",
        "parameters": {
            "type": "object",
            "properties": {"nom": {"type": "string"}},
            "required": ["nom"],
        },
    },
    {
        "name": "controle_musique",
        "description": "Mettre de la musique (« jouer » : playlist par défaut) ou contrôler la lecture en cours "
                       "(pause, reprise, changement de piste ; « passe / change la musique » = suivant).",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["jouer", "pause", "reprendre", "suivant", "precedent"]},
            },
            "required": ["action"],
        },
    },
    {
        "name": "jouer_musique_recherche",
        "description": "Jouer un artiste, une chanson ou un genre musical précis.",
        "parameters": {
            "type": "object",
            "properties": {"recherche": {"type": "string", "description": "Artiste, titre ou genre, ex: Daft Punk"}},
            "required": ["recherche"],
        },
    },
    {
        "name": "volume",
        "description": "Monter ou baisser le volume sonore.",
        "parameters": {
            "type": "object",
            "properties": {"action": {"type": "string", "enum": ["monter", "baisser"]}},
            "required": ["action"],
        },
    },
    {
        "name": "minuteur",
        "description": "Démarrer ou annuler un minuteur / timer / rappel dans X temps.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["demarrer", "annuler"]},
                "duree": {"type": "string", "description": "Durée en français, ex: '10 minutes', '1 heure 30'"},
            },
            "required": ["action"],
        },
    },
    {
        "name": "alarme",
        "description": "Programmer une alarme ou un réveil à une heure précise.",
        "parameters": {
            "type": "object",
            "properties": {"heure": {"type": "string", "description": "Heure au format français, ex: '7h30'"}},
            "required": ["heure"],
        },
    },
    {
        "name": "memoriser",
        "description": "Retenir/mémoriser une information que l'utilisateur veut que JARVIS n'oublie pas.",
        "parameters": {
            "type": "object",
            "properties": {"information": {"type": "string", "description": "L'information à retenir"}},
            "required": ["information"],
        },
    },
    {
        "name": "globe",
        "description": "Afficher un lieu, une ville ou un pays sur le globe 3D / la carte.",
        "parameters": {
            "type": "object",
            "properties": {"lieu": {"type": "string", "description": "Ville, pays ou lieu, ex: Tokyo"}},
            "required": ["lieu"],
        },
    },
    {
        "name": "tv",
        "description": "Lancer un contenu (film, série, vidéo, chaîne) sur la télévision.",
        "parameters": {
            "type": "object",
            "properties": {"contenu": {"type": "string", "description": "Le contenu à lancer sur la TV"}},
            "required": ["contenu"],
        },
    },
    # NOTE : « créer un site web » a été retiré de ce dispatcher. C'est une action
    # lourde (mobilise un swarm de 6 agents LLM, écrit des fichiers, prend des
    # minutes) qui a déjà son propre resolver dédié avec une vraie détection
    # verbe+nom (website_resolver.py). La confier à un modèle de classification
    # rapide sur du texte parfois très court est exactement le genre de décision
    # qui ne doit pas dépendre d'une heuristique faillible — vécu en réel : un
    # simple « Jarvis ! » sans suite a été classifié comme demande de site web.
]

_TOOLS = [types.Tool(function_declarations=_FUNCTION_DECLARATIONS)]


def _phrase_canonique(name: str, args: dict) -> str | None:
    """Traduit un appel de fonction en phrase que les resolvers par mots-clés comprennent."""
    if name == "afficher_widget":
        widget = args.get("widget")
        visible = args.get("visible", True)
        if widget == "calendrier":
            return "montre le calendrier" if visible else "masque le calendrier"
        if widget == "meteo":
            return "montre moi la meteo" if visible else "masque la meteo"
        if widget == "musique":
            return "montre la musique" if visible else "cache la musique"
        return None

    if name == "tache_web":
        tache = (args.get("tache") or "").strip()
        return f"agent web : {tache}" if tache else None

    if name == "tache_pc":
        tache = (args.get("tache") or "").strip()
        return f"agent pc : {tache}" if tache else None

    if name == "tache_studio":
        demande = (args.get("demande") or "").strip()
        return f"studio : {demande}" if demande else None

    if name == "tache_atelier":
        demande = (args.get("demande") or "").strip()
        return f"atelier : {demande}" if demande else None

    if name == "tache_video":
        demande = (args.get("demande") or "").strip()
        if not demande:
            return None
        return demande if demande.lower().startswith("modifie la vid") else f"vidéo : {demande}"

    if name == "lancer_application":
        nom = (args.get("nom") or "").strip()
        return f"ouvre {nom}" if nom else None

    if name == "fermer_application":
        nom = (args.get("nom") or "").strip()
        return f"ferme {nom}" if nom else None

    if name == "controle_musique":
        return {
            "jouer": "mets de la musique",
            "pause": "mets en pause la musique",
            "reprendre": "reprends la musique",
            "suivant": "musique suivante",
            "precedent": "musique précédente",
        }.get(args.get("action"))

    if name == "jouer_musique_recherche":
        recherche = (args.get("recherche") or "").strip()
        return f"joue {recherche}" if recherche else None

    if name == "volume":
        return {"monter": "monte le volume", "baisser": "baisse le volume"}.get(args.get("action"))

    if name == "minuteur":
        if args.get("action") == "annuler":
            return "arrête le minuteur"
        duree = (args.get("duree") or "").strip()
        return f"mets un minuteur de {duree}" if duree else None

    if name == "alarme":
        heure = (args.get("heure") or "").strip()
        return f"mets une alarme à {heure}" if heure else None

    if name == "memoriser":
        info = (args.get("information") or "").strip()
        return f"retiens que {info}" if info else None

    if name == "globe":
        lieu = (args.get("lieu") or "").strip()
        return f"montre-moi {lieu}" if lieu else None

    if name == "tv":
        contenu = (args.get("contenu") or "").strip()
        return f"mets {contenu} sur la tv" if contenu else None

    return None


_AUTRES_APPAREILS = re.compile(r"\b(tele|tv|television|homepod|home pod|tache|taches|agent|projet|video|navigateur|diaporama|presentation)\b")
_MOTS_WIDGET = re.compile(r"\b(meteo|temps|pluie|pleuvoir|temperature|calendrier|agenda|musique|lecteur|widget|chanson)\b")
_GOOGLE = re.compile(r"\b(e-?mails?|mails?|courriels?|messages? recus?|google docs?|docs?|document|documents|evenements?|agenda|calendrier|rendez-vous|invitation|partage\w*|tache google|google tasks?|drive|feuille de calcul|sheets?)\b")   # services Google : actions JSON du prompt, pas un agent qui pilote un navigateur
_VERBES_LANCEMENT = re.compile(r"\b(lance|lancer|ouvre|ouvrir|demarre|demarrer|active|activer|execute|mets|mettre|charge|va sur|open|start)\b")


def _norm(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower().replace("’", "'")) if unicodedata.category(c) != "Mn")


def intention_coherente(texte: str, nom_fonction: str) -> bool:
    """Garde-fou : le modèle choisit parfois une fonction sans rapport avec ce qui a été dit (« active les parkings » devenait « montre la
    météo », « zoome » « ouvre Zoom », « reprends la télé » « reprends la musique »). La fonction n'est gardée que si la phrase d'origine la justifie."""
    t = _norm(texte)
    if nom_fonction == "afficher_widget":
        return bool(_MOTS_WIDGET.search(t))
    if nom_fonction in ("controle_musique", "volume"):
        return not _AUTRES_APPAREILS.search(t)
    if nom_fonction == "lancer_application":
        return bool(_VERBES_LANCEMENT.search(t))
    if nom_fonction in ("tache_web", "tache_pc"):
        return not _GOOGLE.search(t)
    return True


async def resoudre_intention_llm(texte: str) -> str | None:
    """Retourne la phrase canonique correspondant à l'intention, ou None.

    None = pas d'intention reconnue → main2.py continue vers interroger_ia.
    Toute erreur (réseau, quota…) retourne None : le dispatch ne bloque jamais.
    """
    try:
        response = await client.aio.models.generate_content(
            model=INTENT_MODEL,
            contents=[texte],
            config=types.GenerateContentConfig(
                system_instruction=_SYSTEM_INSTRUCTION,
                tools=_TOOLS,
                temperature=0.0,
            ),
        )
        function_calls = response.function_calls
        if not function_calls:
            return None
        fc = function_calls[0]
        if not intention_coherente(texte, fc.name):
            print(f"[INTENT] {fc.name} écartée : sans rapport avec « {texte[:60]} »")
            return None
        phrase = _phrase_canonique(fc.name, dict(fc.args or {}))
        if phrase:
            try:
                print(f"[INTENT] Fonction choisie : {fc.name}({dict(fc.args or {})}) -> '{phrase}'")
            except Exception as _exc_silencieuse:
                from core.trace_erreurs import noter   # Console sans UTF-8 : le log est cosmétique
                noter("core/intent_dispatcher.py:292", _exc_silencieuse)
        return phrase
    except Exception as e:
        print(f"[INTENT] Dispatch LLM indisponible : {e}")
        return None
