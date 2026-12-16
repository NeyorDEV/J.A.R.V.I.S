"""Registre des actions JSON du modèle : un nom, un gestionnaire, et s'il est interdit en mode invité.

Un gestionnaire reçoit (action, data, block, texte_utilisateur, reponse_propre) ; rendre False signifie « pas pris en charge ».
"""

ACTIONS: dict = {}
RESERVEES: set = set()


def action(*noms: str, reserve: bool = False):
    def inscrire(gestionnaire):
        for nom in noms:
            if nom in ACTIONS and ACTIONS[nom].__qualname__ != gestionnaire.__qualname__:   # rechargement à chaud : la même fonction peut revenir
                raise ValueError(f"action déjà déclarée : {nom}")
            ACTIONS[nom] = gestionnaire
            if reserve:
                RESERVEES.add(nom)
        return gestionnaire
    return inscrire


async def executer(nom: str, data: dict, block: str, texte_utilisateur: str, reponse_propre: str) -> bool:
    gestionnaire = ACTIONS.get(nom)
    return gestionnaire is not None and await gestionnaire(nom, data, block, texte_utilisateur, reponse_propre) is not False
