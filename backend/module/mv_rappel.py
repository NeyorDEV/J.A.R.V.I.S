"""Mémoire vivante : bloc de souvenirs par voisinage d'entité, injecté dans le prompt à la suite du rappel Chroma."""

from module.mv_base import Base, normaliser

_ENTETE = "\n[CE QUE JE SAIS (MÉMOIRE VIVANTE)]\n"
MAX_CARACTERES = 1200


def composer(base: Base, texte: str, max_entites: int = 3) -> tuple:
    """(bloc, noms des entités utilisées) ; ("", []) si la phrase ne cite aucune entité connue. Note l'usage des entités."""
    from module import mv_graphe
    ids = mv_graphe.entites_citees(base, texte, avec_locuteur=True)[:max_entites]   # « mes préférences » : la personne qui parle
    bloc, noms, utilises, textes = _ENTETE, [], [], []
    for i in ids:
        v = base.voisinage(i, 6)
        e = v["entite"]
        if not e:
            continue
        lignes = [f"- {e['nom']} ({e['type']})" + (f" : {e['resume']}" if e["resume"] else "")]
        lignes += [f"  · {f[:160]}" for f in v["faits"]]
        deja = {normaliser(f) for f in v["faits"]}
        for type_, autre, sortante in v["relations"][:4]:
            phrase = f"{e['nom']} {type_} {autre}" if sortante else f"{autre} {type_} {e['nom']}"
            if normaliser(phrase) not in deja:   # une relation déjà dite par un fait n'est pas répétée
                lignes.append(f"  · {phrase}")
        ajoute = False
        for ligne in lignes:
            if len(bloc) + len(ligne) + 1 > MAX_CARACTERES:
                break
            bloc += ligne + "\n"
            ajoute = True
        if ajoute:
            noms.append(e["nom"])
            utilises.append(i)
            textes += v["faits"]
    if not noms:
        return "", []
    base.noter_usage(utilises)
    from module import mv_graphe
    mv_graphe.noter_rappel(texte, utilises, textes)   # pour « pourquoi tu as dit ça »
    return bloc, noms
