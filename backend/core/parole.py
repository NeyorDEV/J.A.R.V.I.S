"""Point d'entrée pour faire parler JARVIS depuis les plugins et les modules : `parole.parler(texte)`.
Remplace l'ancien `builtins.parler` (dépendance cachée). Import léger : pygame et edge-tts ne sont chargés qu'à l'appel, donc ce module s'importe aussi dans les tests sans ces dépendances."""


def parler(texte, *args, **kwargs):
    from core import speech
    return speech.parler(texte, *args, **kwargs)
