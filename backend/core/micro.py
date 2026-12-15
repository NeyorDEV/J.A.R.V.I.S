"""Configuration jarvis_config.json, détection du microphone et détection des applaudissements."""

import json
import queue
import re
import time

import speech_recognition as sr

import core.claps as claps
import core.shared as shared
import core.speech as speech
from core.audio_stream import AudioStreamManager, pyaudio
from core.etat_parole import get_is_speaking, set_stop_parler
from core.speech import parler
from core.web_bridge import _safe_ws_send
from core.interlocuteur import nom_espace
from core.reglages import lire as _lire_config, ecrire as _ecrire_config


def choisir_microphone() -> int | None:
    """
    Choisit le microphone à utiliser.

    Méthode :
      1. L'index mémorisé dans jarvis_config.json
      2. Le micro par défaut de Windows (index None)
      3. Tous les périphériques d'entrée, un par un
      4. L'index choisi est gardé pour le prochain démarrage

    Renvoie l'index du micro choisi, ou None si aucun ne marche
    (sr.Microphone() prendra alors le défaut du système).
    """

    # ── Lister tous les périphériques PyAudio ────────────────
    if pyaudio:
        try:
            p = pyaudio.PyAudio()
            nb = p.get_device_count()
            inputs = []
            raw_devices = []
            for i in range(nb):
                try:
                    info = p.get_device_info_by_index(i)
                    if info.get("maxInputChannels", 0) > 0:
                        nom = info.get("name", f"Périphérique {i}")
                        inputs.append((i, nom))
                        
                        # Normaliser et filtrer les périphériques système/virtuels indésirables
                        nom_normalise = nom.lower().strip()
                        exclus = ["mappeur de sons", "capture audio principal", "mixage", "stereo mix", "ivcam", "entrée ligne", "line input", "realtek hd audio mic input"]
                        if any(x in nom_normalise for x in exclus):
                            continue
                            
                        # Nettoyage cosmétique du nom pour fusionner les doublons physiques
                        nom_propre = re.sub(r'\d+-\s*', '', nom) # Retirer les préfixes comme "3- " ou "6- "
                        nom_propre = re.sub(r'sur casque', '', nom_propre, flags=re.IGNORECASE)
                        nom_propre = nom_propre.replace("Headset Microphone", "Microphone")
                        # Supprimer les parenthèses vides ou ne contenant que des espaces
                        nom_propre = re.sub(r'\(\s*\)', '', nom_propre)
                        nom_propre = re.sub(r'\s+', ' ', nom_propre).strip() # Normaliser les espaces doubles
                        
                        # Ignorer si le nom est trop générique ou vide
                        if nom_propre.lower() in ["microphone", ""]:
                            continue
                            
                        raw_devices.append({"index": i, "clean_name": nom_propre})
                except Exception as _exc_silencieuse:
                    from core.trace_erreurs import noter
                    noter("core/micro.py:99", _exc_silencieuse)
            p.terminate()

            # Déduplication intelligente par longueur décroissante (priorité aux noms complets non tronqués)
            raw_devices.sort(key=lambda d: len(d["clean_name"]), reverse=True)
            seen_clean_names = set()
            filtered_devices = []
            
            for dev in raw_devices:
                name_lower = dev["clean_name"].lower()
                # Ignorer si c'est un préfixe ou une sous-chaîne d'un nom plus complet déjà enregistré
                is_truncated_duplicate = any(name_lower in seen or seen.startswith(name_lower) for seen in seen_clean_names)
                if not is_truncated_duplicate:
                    seen_clean_names.add(name_lower)
                    filtered_devices.append(dev)
            
            # Réordonner par index croissant pour l'affichage console final
            filtered_devices.sort(key=lambda d: d["index"])
            
            # print("[MIC] Périphériques audio détectés (filtrés et nettoyés) :")
            # for dev in filtered_devices:
            #     print(f"      [{dev['index']}] {dev['clean_name']}")

            if not inputs:
                print("[MIC] ⚠ PyAudio ne voit aucune entrée audio.")
        except Exception as _exc_silencieuse:
            # print(f"[MIC] Impossible de lister les périphériques : {e}")
            from core.trace_erreurs import noter
            noter("core/micro.py:125", _exc_silencieuse)
    else:
        inputs = []
        # print("[MIC] PyAudio absent — mode fallback speech_recognition uniquement.")
        pass

    # ── Récupérer l'index mémorisé ───────────────────────────
    cfg = _lire_config()
    index_memo = cfg.get("mic_device_index", None)

    # ── Fonction de test d'un index ──────────────────────────
    def _essayer_index(idx):
        """Vrai si sr.Microphone(device_index=idx) s'ouvre sans erreur."""
        try:
            kwargs = {} if idx is None else {"device_index": idx}
            mic_test = sr.Microphone(**kwargs)
            r_test = sr.Recognizer()
            with mic_test as src:
                r_test.adjust_for_ambient_noise(src, duration=0.3)
            return True
        except Exception:
            # label = "défaut" if idx is None else str(idx)
            # print(f"[MIC]   Index {label} → KO ({e})")
            return False

    # ── Priorité 1 : index mémorisé ──────────────────────────
    if index_memo is not None:
        nom_memo = next((n for i, n in inputs if i == index_memo), None)
        if nom_memo is not None:
            print(f"[MIC] [OK] Micro retenu (mémorisé et présent) : [{index_memo}] {nom_memo}")
            return index_memo
        else:
            # print(f"[MIC] Micro mémorisé [{index_memo}] introuvable, recherche d'un remplaçant…")
            pass

    # ── Priorité 2 : micro par défaut OS ─────────────────────
    # print("[MIC] Test du micro par défaut système…")
    if _essayer_index(None):
        # Identifier son index réel si possible
        idx_reel = None
        if pyaudio:
            try:
                p = pyaudio.PyAudio()
                idx_reel = p.get_default_input_device_info().get("index", None)
                p.terminate()
            except Exception as _exc_silencieuse:
                from core.trace_erreurs import noter
                noter("core/micro.py:172", _exc_silencieuse)
        nom_defaut = next((n for i, n in inputs if i == idx_reel), "Défaut système")
        print(f"[MIC] [OK] Micro retenu (défaut) : [{idx_reel}] {nom_defaut}")
        _ecrire_config({"mic_device_index": idx_reel})
        return idx_reel

    # ── Priorité 3 : parcourir tous les périphériques ────────
    # print("[MIC] Recherche sur tous les périphériques disponibles…")
    for idx, nom in inputs:
        # print(f"[MIC]   Test [{idx}] {nom}…")
        if _essayer_index(idx):
            print(f"[MIC] [OK] Micro retenu (fallback) : [{idx}] {nom}")
            _ecrire_config({"mic_device_index": idx})
            return idx

    # ── Aucun micro fonctionnel ───────────────────────────────
    print("[MIC] ⚠ Pas de microphone utilisable.")
    print("[MIC]   Vérifiez qu'il est branché et autorisé dans")
    print("[MIC]   Réglages Windows > Confidentialité et sécurité > Microphone.")
    _ecrire_config({"mic_device_index": None})
    return None


def surveiller_claps():
    """Un clap coupe la parole, deux claps réveillent (core/claps.py). Réglages `enable_claps`, `clap_threshold` (crête minimale)."""
    if not pyaudio:
        print("[CLAP] PyAudio manquant : applaudissements non détectés.")
        return
    try:
        config = _lire_config()
        if not config.get("enable_claps", True):
            print("[CLAP] Détection des applaudissements désactivée par configuration.")
            return
        seuil = config.get("clap_threshold", shared.CLAP_THRESHOLD)
        micro = config.get("mic_device_index")
        if micro is None:
            micro = choisir_microphone()
        flux = AudioStreamManager()
        flux.start(micro)
        file = flux.subscribe()
        print(f"[CLAP] Détection des applaudissements activée (seuil {seuil} ; double clap = réveiller, un clap = couper la parole).")
        detecteur = claps.Detecteur(seuil)
        try:
            while True:
                try:
                    evenements = detecteur.alimenter(file.get(timeout=1.0))
                except queue.Empty:
                    continue
                if shared.is_thinking:
                    continue
                if "clap" in evenements and get_is_speaking():
                    shared.STOP_PARLER = True
                    set_stop_parler(True)
                    speech.vider_files()
                    print("[CLAP] Parole interrompue via simple clap.")
                if "double" in evenements and not shared.jarvis_actif:
                    print("[CLAP] Double clap détecté : réveil de Jarvis")
                    shared.jarvis_actif = True
                    shared.dernier_message = time.time()
                    _safe_ws_send(json.dumps({"action": "set_state", "state": "listening"}))
                    _safe_ws_send(json.dumps({"action": "jarvis_text", "text": f"Oui{nom_espace()}, je vous écoute."}))
                    parler(f"Oui{nom_espace()}, je vous écoute.")
        finally:
            flux.unsubscribe(file)
    except Exception as e:
        print(f"[CLAP] La détection s'est arrêtée sur une erreur : {e}")
