# Banc de routage

Passe les phrases de `phrases_banc.txt` dans la vraie chaîne de resolvers (`core/traitement._resoudre_localement`) dans une **copie jetable du backend**
(`racine_isolee.py`), toutes les actions réelles neutralisées. `reference.json` : pour chaque phrase, le resolver qui répond et le module du cylindre annoncé.

- Lancer à la main : `venv\Scripts\python.exe tools\banc_routage\banc_chaine.py sortie.json` (`BANC_LOCUTEUR=guest` pour le mode invité).
- Test : `set JARVIS_BANC=1` puis `venv\Scripts\python.exe -m pytest tests\test_banc_routage.py` (2 min, dépendances de l'appli requises).
- Ajouter une commande : une ligne dans `phrases_banc.txt`, relancer, vérifier la sortie, copier `sortie.json` sur `reference.json`.
- Phrases à ne pas mettre : celles qui changent un réglage de façon persistante sont isolées par la copie, mais jamais d'action sur le vrai PC.
