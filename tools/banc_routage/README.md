# Banc de routage

Passe les phrases de `phrases_banc.txt` dans la vraie chaîne de resolvers (`core/traitement._resoudre_localement`) dans une **copie jetable du backend**
(`racine_isolee.py`), toutes les actions réelles neutralisées. `reference.json` : pour chaque phrase, le resolver qui répond et le module du cylindre annoncé.

- Lancer à la main : `venv\Scripts\python.exe tools\banc_routage\banc_chaine.py sortie.json` (`BANC_LOCUTEUR=guest` pour le mode invité).
- Test : `set JARVIS_BANC=1` puis `venv\Scripts\python.exe -m pytest tests\test_banc_routage.py` (2 min, dépendances de l'appli requises).
- Ajouter une commande : une ligne dans `phrases_banc.txt`, relancer, vérifier la sortie, copier `sortie.json` sur `reference.json`.
- Phrases à ne pas mettre : celles qui changent un réglage de façon persistante sont isolées par la copie, mais jamais d'action sur le vrai PC.

## Palette de commandes

`phrases_palette.py` lit les phrases de `interfaces/frontend/src/hud/aide_commandes.ts` et les passe dans le banc ; `reference_palette.json` donne pour chacune le resolver local qui répond, ou `null` (la phrase passe à l'IA ou dépend du contexte : alarme en cours, macro existante…). Régénérer après un changement voulu : `venv\Scripts\python.exe tools/banc_routage/phrases_palette.py` (3 à 4 minutes).

`gardes.py` bloque et note (`GARDE:…` dans `effets` / `gardes`) tout ce qui toucherait le vrai PC : réseau hors boucle locale, processus, clavier, souris, fenêtres, suppressions hors de la copie jetable, registre, presse-papiers, corbeille, confirmations (toujours refusées), agents PC / web / studio.

`BANC_LLM=1` (avec `BANC_PHRASES=<fichier>`) envoie les phrases à Gemini pour de vrai : seul `generativelanguage.googleapis.com` est ouvert, seule `GEMINI_API_KEY` est lue dans le `.env`, et les actions choisies par l'IA sont notées dans `actions`, jamais exécutées. Coût : environ 0,002 € par phrase (deux appels : intention puis réponse) ; les réponses varient d'un essai à l'autre, donc pas de test automatique.
