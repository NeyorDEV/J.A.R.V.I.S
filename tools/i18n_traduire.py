"""Traduit en anglais les textes extraits par tools/i18n_extraire.py -> interfaces/frontend/src/i18n/en.json (ajoute les textes manquants, ne retraduit pas l'existant).

Usage : venv\\Scripts\\python.exe tools\\i18n_traduire.py [textes.json]   (défaut : scratch/i18n_textes.json ; relancer l'extraction avant)
Utilise la clé Gemini du .env. Vérifie que chaque marqueur {n} du français est repris dans l'anglais, sinon la ligne est retentée seule.
"""
import json
import os
import sys

RACINE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RACINE, "backend"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n_lots import traduire_manquants  # noqa: E402
SORTIE = os.path.join(RACINE, "interfaces", "frontend", "src", "i18n", "en.json")
CONSIGNE = ("You translate the user interface texts of JARVIS (a futuristic Iron-Man style voice assistant HUD) from French to natural, concise English. "
            "Input: a JSON array of French strings. Output: a JSON array of the same length, same order, with the English translation of each. "
            "Rules: keep {0}, {1}... placeholders exactly; keep ALL-CAPS strings in ALL CAPS and the same punctuation/emoji; keep brand and product names, file names, "
            "commands in code style and keyboard keys unchanged; voice-command examples (imperative sentences the user would say to JARVIS) become natural English voice commands; "
            "if a string is not really French text (a code fragment, a CSS name), return it unchanged. Output JSON only.")


def main():
    source = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RACINE, "scratch", "i18n_textes.json")
    textes = json.load(open(source, encoding="utf-8"))
    try:
        dico = json.load(open(SORTIE, encoding="utf-8"))
    except Exception:
        dico = {}
    manquants = [t for t in textes if t not in dico]
    print(len(manquants), "textes à traduire")

    traduire_manquants(RACINE, CONSIGNE, manquants, dico, SORTIE, 1)


if __name__ == "__main__":
    main()
