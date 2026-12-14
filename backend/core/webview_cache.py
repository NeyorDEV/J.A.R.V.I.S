"""
webview_cache.py — Nettoyage du cache WebView2 (pywebview/EBWebView).

Purge automatique après changement de version et purge manuelle (bouton HUD).
Extrait de main2.py.
"""

import os

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Sous-dossiers à supprimer (cache pur, pas les données utilisateur critiques)
_DOSSIERS_CACHE = ("Cache", "Code Cache", "Service Worker", "GPUCache", "DawnGraphiteCache", "DawnWebGPUCache", "blob_storage", "Session Storage")


def _supprimer_caches():
    """Supprime les sous-dossiers de cache de %APPDATA%\\pywebview\\EBWebView\\Default\\.
    Rend None si ce dossier n'existe pas (premier démarrage), sinon la liste de (nom, erreur ou None) pour chaque cache présent."""
    import shutil
    dossier = os.path.join(os.environ.get("APPDATA", ""), "pywebview", "EBWebView", "Default")
    if not os.path.isdir(dossier):
        return None
    resultats = []
    for nom in _DOSSIERS_CACHE:
        cible = os.path.join(dossier, nom)
        if os.path.isdir(cible):
            try:
                shutil.rmtree(cible)
                resultats.append((nom, None))
            except Exception as e:
                resultats.append((nom, e))
    return resultats


# ── NETTOYAGE CACHE WEBVIEW (anti-cache après mise à jour) ─────────────────
def purger_cache_webview_si_mise_a_jour(CURRENT_VERSION):
    """
    Efface le cache WebView2 (EBWebView/Default/*) quand la version
    notée dans le fichier marqueur diffère de CURRENT_VERSION.
    L'interface est ainsi rechargée à neuf après une mise à jour.
    """
    app_dir = _BASE_DIR
    marker_file = os.path.join(app_dir, ".jarvis_cache_version")

    # Lire la version précédente
    version_en_cache = None
    try:
        if os.path.exists(marker_file):
            with open(marker_file, "r", encoding="utf-8") as f:
                version_en_cache = f.read().strip()
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/webview_cache.py:51", _exc_silencieuse)

    if version_en_cache == CURRENT_VERSION:
        # Même version → rien à faire
        return

    # Nouvelle version ou premier lancement → vider le cache WebView2
    print(f"[CACHE] Version changée ({version_en_cache} → {CURRENT_VERSION}) : cache WebView2 vidé...")
    # Libérer les verrous en fermant les processus WebView2 résiduels
    import subprocess
    try:
        subprocess.run(["taskkill", "/F", "/IM", "msedgewebview2.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/webview_cache.py:64", _exc_silencieuse)

    resultats = _supprimer_caches()
    if resultats is not None:
        for nom, erreur in resultats:
            print(f"[CACHE]   ✓ Supprimé : {nom}" if erreur is None else f"[CACHE]   ✗ Erreur sur {nom} : {erreur}")
        print("[CACHE] Cache WebView2 vidé.")
    else:
        print("[CACHE] Pas de dossier WebView2 : sans doute un premier démarrage.")

    # Mettre à jour le marqueur de version
    try:
        with open(marker_file, "w", encoding="utf-8") as f:
            f.write(CURRENT_VERSION)
    except Exception as e:
        print(f"[CACHE] Marqueur de version non écrit : {e}")


def purger_cache_webview():
    """
    Vide le cache WebView2 (appelé manuellement via le bouton frontend).
    Sans tuer les processus actifs pour éviter tout écran noir ou crash de fenêtre.
    Retourne True si succès, False sinon.
    """
    success = True
    for nom, erreur in _supprimer_caches() or []:
        if erreur is None:
            print(f"[CACHE] Manuel — Supprimé : {nom}")
        else:
            print(f"[CACHE] Manuel — Erreur : {nom} : {erreur}")
            success = False
    # Réinitialiser le marqueur pour forcer un rechargement au prochain lancement
    app_dir = _BASE_DIR
    marker_file = os.path.join(app_dir, ".jarvis_cache_version")
    try:
        if os.path.exists(marker_file):
            os.remove(marker_file)
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/webview_cache.py:102", _exc_silencieuse)
    return success

