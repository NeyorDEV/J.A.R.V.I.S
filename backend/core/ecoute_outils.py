"""Outils de la boucle d'écoute : transcription (Groq Whisper / Google) et enrôlement vocal."""

import asyncio
import builtins
import io
from core import i18n
import re
import time
import wave

import numpy as np
import speech_recognition as sr

import core.shared as shared
from core.etat_parole import get_is_speaking
from core.speech import parler
from core.web_bridge import envoyer_etat_hud


# Formes que Whisper écrit à la place de « jarvis ». Liste volontairement prudente :
# seulement ce qui n'est pas du français courant.
_VARIANTES_MOT_EVEIL = re.compile(
    r"\b(?:"
    r"d?j ?ar ?vi(?:ss?e?|ce)"                  # jarvis, jar vis, djarvis, jarvisse, jarvice
    r"|(?:g|ch)ar ?vi(?:ss?e?|ce)"              # garvis, charvis
    r"|j['\u2019` -]?en r[e\u00e9]vis[e\u00e9]s?"     # « j'en révise »
    r"|j['\u2019` -]?ai un vice"                # « j'ai un vice »
    r")\b"
)


def normaliser_mot_eveil(texte):
    """Remplace par « jarvis » les formes mal transcrites du mot d'éveil (« j'en révise »,
    « j'ai un vice »…). À n'appeler qu'en veille : en conversation, le texte reste tel quel."""
    if not texte:
        return texte
    return _VARIANTES_MOT_EVEIL.sub(shared.WAKE_WORD, texte)


def _noter_stt(service, raw_audio_bytes, sample_rate, ok=True, code=None):
    """Compte l'appel (Groq / Google) dans core/usage_stt ; ne doit JAMAIS gêner la reconnaissance."""
    try:
        from core.usage_stt import compteur
        for alerte in compteur().noter(service, len(raw_audio_bytes) / 2 / float(sample_rate or 16000), ok, code):
            print(f"[STT QUOTA] {alerte}")
    except Exception as _exc_silencieuse:
        from core.trace_erreurs import noter
        noter("core/ecoute_outils.py:46", _exc_silencieuse)


def _code_erreur(e):
    code = getattr(e, "status_code", None)
    if code is None and " 429" in " " + str(e):
        code = 429   # « Error code: 429 » : trop de requêtes
    return code


def transcribe_audio_groq(raw_audio_bytes, sample_rate=16000, recognizer=None, prompt=None):
    """
    Transcrit un segment audio brut (PCM 16-bit mono) via Groq Whisper.
    Fallback automatique sur Google STT si Groq échoue.
    
    Args:
        raw_audio_bytes: bytes PCM bruts (int16, mono)
        sample_rate: fréquence d'échantillonnage (défaut 16000)
        recognizer: instance sr.Recognizer pour le fallback Google
        prompt: texte d'amorce pour Whisper (vocabulaire attendu, ex. ordres d'arrêt)

    Returns:
        str: texte transcrit en minuscules, ou None si échec total
    """
    # --- TENTATIVE 0 : Whisper local sur le GPU (core/stt_local.py) : sans quota, sans réseau ---
    from core import stt_local
    from core.hallucinations import est_hallucination
    t0 = time.time()
    texte_local = stt_local.transcrire(raw_audio_bytes, sample_rate, prompt)
    if texte_local == "":
        return None   # le modèle local a entendu du silence : pas de repli vers Groq / Google (quota, voix envoyée à un tiers) pour chaque faux déclenchement du VAD
    if texte_local is not None:
        if est_hallucination(texte_local):
            return None   # même règle que pour Groq : bruit pris pour de la parole, pas de repli
        if len(texte_local) > 1:
            if shared.jarvis_actif or (shared.WAKE_WORD in texte_local):
                print(f"[STT] Whisper local OK ({time.time() - t0:.2f}s) : {texte_local}")
            return texte_local

    # --- TENTATIVE 1 : Groq Whisper (ultra-rapide, ~150ms) ---
    if shared.groq_client:
        try:
            t0 = time.time()
            # Utilisation d'un buffer mémoire (io.BytesIO) au lieu du disque
            audio_buffer = io.BytesIO()
            with wave.open(audio_buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit = 2 bytes
                wf.setframerate(sample_rate)
                wf.writeframes(raw_audio_bytes)
            
            audio_buffer.seek(0)
            # Appel API Groq Whisper
            transcription = shared.groq_client.with_options(timeout=8).audio.transcriptions.create(
                file=("audio.wav", audio_buffer.read()),
                model="whisper-large-v3-turbo",
                language=i18n.stt_whisper(),
                response_format="text",
                **({"prompt": prompt} if prompt else {}),
            )

            elapsed = time.time() - t0
            _noter_stt("groq", raw_audio_bytes, sample_rate)
            texte = transcription.strip().lower() if isinstance(transcription, str) else str(transcription).strip().lower()
            
            # Filtrer les hallucinations Whisper courantes sur le silence/bruit
            from core.hallucinations import est_hallucination
            if est_hallucination(texte):
                if shared.jarvis_actif or (shared.WAKE_WORD in texte):
                    print(f"[STT] Groq Whisper : Hallucination potentielle détectée ('{texte}'), repli sur Google.")
                return None

            if texte and len(texte) > 1:
                if shared.jarvis_actif or (shared.WAKE_WORD in texte):
                    print(f"[STT] Groq Whisper OK ({elapsed:.2f}s) : {texte}")
                return texte
            else:
                if shared.jarvis_actif:
                    print(f"[STT] Groq Whisper : réponse vide, fallback Google.")
        except Exception as e:
            _noter_stt("groq", raw_audio_bytes, sample_rate, False, _code_erreur(e))
            if shared.jarvis_actif:
                print(f"[STT] Groq Whisper erreur : {e} — fallback Google.")
    
    # --- TENTATIVE 2 : Google STT (fallback fiable) ---
    from core.hallucinations import est_hallucination
    if recognizer:
        try:
            audio_data = sr.AudioData(raw_audio_bytes, sample_rate, 2)
            _noter_stt("google", raw_audio_bytes, sample_rate)
            recognizer.operation_timeout = 8   # sans délai, un réseau à moitié mort bloquait la boucle d'écoute (JARVIS sourd)
            texte = recognizer.recognize_google(audio_data, language=i18n.stt_google()).lower().strip()
            if texte and not est_hallucination(texte):   # même filtre que pour Whisper
                if shared.jarvis_actif or (shared.WAKE_WORD in texte):
                    print(f"[STT] Google STT (fallback) : {texte}")
                return texte
        except sr.UnknownValueError:
            pass  # Silence ou parole non reconnue
        except Exception as e:
            print(f"[STT] Google STT erreur : {e}")
    
    return None


def _protocole_enrolement_vocal(commande, queue_ecoute, RATE, CHUNK, SILENCE_LIMIT, ENERGY_THRESHOLD):
    """Protocole d'enrôlement biométrique : 5 phrases répétées, une empreinte vocale par phrase."""
    import queue
    import unicodedata
    from core.interlocuteur import CREATEUR

    locuteur = (getattr(shared, "ACTIVE_SPEAKER", "guest") or "guest").lower()
    profils = shared.VOICE_BIOMETRICS.load_voiceprints() if shared.VOICE_BIOMETRICS else {}

    prenom = ""
    if "enregistre la voix de" in commande:
        prenom = commande.split("enregistre la voix de")[-1].strip()
    elif "apprends la voix de" in commande:
        prenom = commande.split("apprends la voix de")[-1].strip()
    # Accents translittérés (« Éloïse » → « eloise ») au lieu d'être supprimés (« loise »)
    prenom = "".join(c for c in unicodedata.normalize("NFD", prenom) if unicodedata.category(c) != "Mn")
    prenom = re.sub(r'[^a-zA-Z0-9_-]', '', prenom).lower()
    if not prenom:
        # « Enregistre ma voix » : le profil de la personne qui parle (le créateur au tout
        # premier enrôlement). Avant, c'était toujours le profil du créateur.
        prenom = locuteur if locuteur != "guest" else (CREATEUR if not profils else "")

    # Autorisation. Sans elle, une voix inconnue pouvait dire « enregistre ma voix »
    # (ou « enregistre la voix de neyor »), s'ajouter au profil du créateur et en
    # obtenir aussitôt tous les droits.
    premier_enrolement = not profils
    if not premier_enrolement and locuteur != CREATEUR and prenom != locuteur:
        print(f"🔒 [BIOMETRICS] Enrôlement de « {prenom or '?'} » refusé au locuteur « {locuteur} ».")
        if locuteur == "guest":
            parler("Je ne reconnais pas votre voix : seul mon créateur peut enregistrer une nouvelle voix.")
        else:
            parler("Vous pouvez réenregistrer votre propre voix, mais seul mon créateur peut enregistrer celle de quelqu'un d'autre.")
        return

    if not prenom:
        parler("Je n'ai pas compris de quelle personne je dois enregistrer la voix.")
        return

    # Liste des phrases à répéter proposées et validées par l'utilisateur
    phrases = [
        "Il fait un temps magnifique aujourd'hui pour aller se promener.",
        "J'utilise cet assistant vocal pour contrôler mes applications au quotidien.",
        "La reconnaissance vocale s'adapte parfaitement à ma façon de parler.",
        "Chaque voix possède une empreinte unique, comme une signature acoustique.",
        "Merci de m'avoir aidé à mieux reconnaître votre voix aujourd'hui."
    ]

    parler(f"Très bien. Pour créer un profil robuste pour {prenom.capitalize()}, je vais enregistrer votre voix cinq fois avec des phrases différentes. Répétez distinctement chaque phrase après mon signal.")

    idx_phrase = 0
    enrolement_annule = False
    while idx_phrase < len(phrases):
        # Un appui sur STOP (HUD) doit annuler tout le protocole,
        # pas seulement couper la phrase en cours : avant ce correctif,
        # la boucle continuait à capturer sans plus rien annoncer, et
        # enregistrait n'importe quel bruit ambiant comme échantillon
        # vocal valide, écrasant au passage de bons échantillons.
        if shared.STOP_PARLER:
            print("🛑 [BIOMETRICS] Enrôlement annulé : signal STOP reçu.")
            enrolement_annule = True
            break

        phrase = phrases[idx_phrase]

        # Attendre la fin de la parole précédente de JARVIS
        while get_is_speaking():
            if shared.STOP_PARLER:
                break
            time.sleep(0.1)
        time.sleep(0.5)

        # Annoncer la phrase à répéter
        parler(f"Phrase numéro {idx_phrase + 1} : Répétez : {phrase}")

        # Attendre la fin du TTS
        while get_is_speaking():
            time.sleep(0.1)
        time.sleep(0.5)

        # Indiquer visuellement l'écoute sur le HUD
        try:
            asyncio.run(envoyer_etat_hud("listening"))
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("core/ecoute_outils.py:233", _exc_silencieuse)

        # Vider la file d'écoute audio pour enlever les bruits accumulés pendant le TTS
        while not queue_ecoute.empty():
            try:
                queue_ecoute.get_nowait()
            except Exception:
                break

        # Boucle de capture VAD pour enregistrer la phrase de l'utilisateur
        enroll_buffer = []
        is_recording_local = False
        silence_start_local = None
        phrase_start_time = time.time()
        speech_detected_local = False
        timeout_local = 15.0  # Limite de temps par phrase (15s)
        # Silence toléré plus long qu'en écoute normale : les phrases
        # d'enrôlement sont volontairement longues (plusieurs mots),
        # et une simple respiration/hésitation en cours de phrase avec
        # le SILENCE_LIMIT normal (0.7-1.0s) coupait l'enregistrement
        # en cours de route, ne capturant que les 2-3 premiers mots —
        # une empreinte vocale bien trop courte pour être fiable.
        silence_limit_local = max(SILENCE_LIMIT, 1.5)
        # Durée minimale d'audio acceptée : 1.5s (24 chunks de 1024
        # échantillons à 16kHz). L'ancien seuil (5 chunks = 0.32s)
        # acceptait des empreintes bien trop courtes pour être stables.
        min_chunks_local = int(1.5 * RATE / CHUNK)

        while time.time() - phrase_start_time < timeout_local:
            if shared.STOP_PARLER:
                print("🛑 [BIOMETRICS] Enrôlement annulé pendant la capture : signal STOP reçu.")
                enrolement_annule = True
                break
            try:
                chunk_data = queue_ecoute.get(timeout=0.1)
                chunk_int16 = np.frombuffer(chunk_data, dtype=np.int16)
            except queue.Empty:
                continue

            # Appliquer le Silero VAD ou fallback sur l'énergie
            is_speech_local = False
            if shared.VAD_MODEL is not None:
                try:
                    speech_prob = shared.VAD_MODEL(chunk_int16, RATE)
                    is_speech_local = speech_prob > 0.45
                except Exception:
                    energy = np.sqrt(np.mean(chunk_int16.astype(np.float64)**2))
                    is_speech_local = energy > ENERGY_THRESHOLD
            else:
                energy = np.sqrt(np.mean(chunk_int16.astype(np.float64)**2))
                is_speech_local = energy > ENERGY_THRESHOLD

            if is_speech_local:
                if not is_recording_local:
                    is_recording_local = True
                    speech_detected_local = True
                    enroll_buffer = [chunk_data]
                else:
                    enroll_buffer.append(chunk_data)
                silence_start_local = None
            elif is_recording_local:
                enroll_buffer.append(chunk_data)
                if silence_start_local is None:
                    silence_start_local = time.time()

                # Si l'utilisateur a fini de parler (silence > silence_limit_local)
                if time.time() - silence_start_local > silence_limit_local:
                    break

        try:
            asyncio.run(envoyer_etat_hud("idle"))
        except Exception as _exc_silencieuse:
            from core.trace_erreurs import noter
            noter("core/ecoute_outils.py:305", _exc_silencieuse)

        if enrolement_annule:
            break

        # Validation de l'audio de l'utilisateur
        if not speech_detected_local or len(enroll_buffer) < min_chunks_local:
            parler("Je n'ai pas entendu la phrase en entier, ou elle était trop courte. Recommençons, en parlant bien jusqu'au bout sans vous arrêter.")
            continue

        raw_enroll_audio = b"".join(enroll_buffer)
        if shared.VOICE_BIOMETRICS:
            try:
                emb = shared.VOICE_BIOMETRICS.get_embedding(raw_enroll_audio, RATE)
                if emb is not None:
                    shared.VOICE_BIOMETRICS.save_voiceprint(prenom, emb, raw_enroll_audio, RATE)
                    print(f"✔  [BIOMETRICS] Échantillon {idx_phrase + 1} enregistré pour : {prenom}")
                    parler(f"Très bien, échantillon {idx_phrase + 1} validé.")
                    idx_phrase += 1
                else:
                    parler("Désolé, je n'ai pas réussi à extraire une empreinte nette. Veuillez répéter cette phrase bien distinctement.")
            except Exception as eb:
                print(f"❌  [BIOMETRICS] Erreur : {eb}")
                parler("Une erreur technique est survenue lors de l'analyse. Recommençons cette phrase.")
        else:
            parler("Le système de biométrie vocale n'est pas initialisé.")
            break

    # Fin du protocole complet
    if enrolement_annule:
        print(f"🛑 [BIOMETRICS] Enrôlement de {prenom} interrompu par l'utilisateur ({idx_phrase}/{len(phrases)} échantillons capturés avant l'annulation).")
    elif idx_phrase == len(phrases):
        # Le locuteur ne change que s'il vient d'enregistrer sa propre voix : quand le
        # créateur enregistre celle de Clara, c'est toujours lui qui parle.
        if premier_enrolement or prenom == locuteur:
            shared.ACTIVE_SPEAKER = prenom
            builtins.ACTIVE_SPEAKER = shared.ACTIVE_SPEAKER
        parler(f"C'est parfait {prenom.capitalize()}, le protocole d'enregistrement est terminé. Votre profil vocal multi-empreintes est maintenant actif et sécurisé.")
