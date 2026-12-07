"""Traduction par lots avec Gemini, commune à tools/i18n_traduire.py (textes du HUD) et tools/i18n_console.py (messages de la console).

Chaque lot de 60 textes est traduit d'un coup ; s'il échoue, ligne par ligne. Une traduction qui perd un marqueur {n} du français est ignorée.
"""
import json
import os
import re

MARQUEUR = re.compile(r"\{\d+\}")


def traduire_manquants(racine: str, consigne: str, manquants: list, dico: dict, sortie: str, indent: int) -> None:
    """Traduit `manquants` (français -> anglais), complète `dico` et réécrit le fichier `sortie` après chaque lot. Clé Gemini : .env de la racine."""
    from dotenv import load_dotenv
    load_dotenv(os.path.join(racine, ".env"))
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    def traduire(lot):
        r = client.models.generate_content(model="gemini-3.8-flash", contents=json.dumps(lot, ensure_ascii=False),
                                           config=types.GenerateContentConfig(system_instruction=consigne, temperature=0.2, response_mime_type="application/json"))
        resultat = json.loads(r.text)
        if not isinstance(resultat, list) or len(resultat) != len(lot):
            raise ValueError(f"{len(resultat)} réponses pour {len(lot)} textes")
        return resultat

    for i in range(0, len(manquants), 60):
        lot = manquants[i:i + 60]
        try:
            resultat = traduire(lot)
        except Exception as e:
            print("lot en échec, ligne par ligne :", e)
            resultat = []
            for t in lot:
                try:
                    resultat.append(traduire([t])[0])
                except Exception:
                    resultat.append(t)
        for fr, en in zip(lot, resultat):
            if sorted(MARQUEUR.findall(fr)) != sorted(MARQUEUR.findall(en)):
                print("marqueurs perdus, ligne ignorée :", fr, "->", en)
                continue
            dico[fr] = en
        os.makedirs(os.path.dirname(sortie), exist_ok=True)
        json.dump(dico, open(sortie, "w", encoding="utf-8"), ensure_ascii=False, indent=indent, sort_keys=True)
        print(i + len(lot), "/", len(manquants))
