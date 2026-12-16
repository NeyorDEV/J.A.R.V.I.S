"""Actions JSON du LLM liées aux services : Google, météo, web, vision, alarmes, Deezer."""

import asyncio
import builtins
import json
import os

import core.shared as shared
from core import module_catalogue, registre_actions
from controller.actions_pc import appeler_via_whatsapp
from controller.deezer_controller import (
    deezer_basculer_lecture, deezer_demarrer, deezer_piste_precedente, deezer_chercher, deezer_arreter,
    deezer_piste_suivante, deezer_regler_volume, deezer_flow, deezer_reprendre, deezer_fermer,
)
from core.llm_chat import interroger_ia
from core.micro import _lire_config
from core.confirmation import demander_confirmation
from core.speech import parler
from module.alarm_manager import ajouter_alarme, annuler_alarme, lister_alarmes
from module.google_services import (
    ajouter_ligne_sheet, archiver_email, charger_fichier_drive, complete_google_task,
    creer_dossier_drive, creer_evenement_calendar, nouveau_google_doc, nouvelle_feuille_google,
    creer_google_task, delete_google_task, expedier_email, lire_contenu_doc, lire_detail_email,
    lire_donnees_sheet, consulter_emails, evenements_agenda, lister_google_tasks,
    modifier_evenement_calendar, editer_google_doc, ouvrir_google_drive,
    partager_fichier_drive, rechercher_google_drive, repondre_au_mail, effacer_email,
    supprimer_evenement_calendar,
)
from module.image_search import images_par_moteur
from module.meteo_domotique import alertes_meteo, meteo_du_moment
from module.recherche_web import resume_recherche_web
from module.vision_module import (
    jarvis_vision_analyse_live, vision_camera, vision_cliquer,
    vision_saisir, vision_sur_navigateur, vision_recherche_site,
)
from module.visual_web_agent import stop_visual_agent
from core.interlocuteur import nom_espace, nom_ou_utilisateur, nom_virgule


async def _google(fonction, *args, **kwargs):
    """Appel Google (bloquant : réseau, voire connexion OAuth) dans un thread, pour ne pas
    figer la boucle WebSocket et le HUD pendant l'appel."""
    return await asyncio.to_thread(fonction, *args, **kwargs)


@registre_actions.action("open_drive", reserve=True)
async def _open_drive(action, data, block, texte_utilisateur, reponse_propre):
    result = await _google(ouvrir_google_drive)
    parler(result)


@registre_actions.action("search_drive", reserve=True)
async def _search_drive(action, data, block, texte_utilisateur, reponse_propre):
    query = data.get("query") or None
    if query:
        parler(f"Je recherche les fichiers contenant '{query}' sur votre Google Drive...")
    else:
        parler("Je recherche vos fichiers récents sur votre Google Drive...")
    result = await _google(rechercher_google_drive, nom_fichier=query)
    parler(result)


@registre_actions.action("create_doc", reserve=True)
async def _create_doc(action, data, block, texte_utilisateur, reponse_propre):
    titre   = data.get("title",   "Document JARVIS")
    contenu = data.get("content", "")
    result  = await _google(nouveau_google_doc, titre, contenu)
    parler(result)


@registre_actions.action("write_doc", reserve=True)
async def _write_doc(action, data, block, texte_utilisateur, reponse_propre):
    contenu = data.get("content", "")
    result  = await _google(editer_google_doc, contenu)
    parler(result)


@registre_actions.action("create_sheet", reserve=True)
async def _create_sheet(action, data, block, texte_utilisateur, reponse_propre):
    titre  = data.get("title", "Feuille JARVIS")
    result = await _google(nouvelle_feuille_google, titre)
    parler(result)


@registre_actions.action("read_emails", reserve=True)
async def _read_emails(action, data, block, texte_utilisateur, reponse_propre):
    result = await _google(consulter_emails)
    if result.startswith("Gmail non disponible"):
        parler(f"Je n'ai pas pu accéder à votre messagerie{nom_virgule()}. Vérifiez la connexion Google, puis redemandez-moi.")
    elif "Aucun nouvel email" in result:
        parler(f"Vous n'avez aucun nouvel email non lu dans votre boîte principale{nom_virgule()}.")
    else:
        parler(f"Voici vos derniers emails non lus{nom_virgule()}. {result}")


@registre_actions.action("read_calendar", reserve=True)
async def _read_calendar(action, data, block, texte_utilisateur, reponse_propre):
    result = await _google(evenements_agenda)
    parler(f"Voici vos prochains evenements{nom_espace()}. {result}")


@registre_actions.action("create_task", reserve=True)
async def _create_task(action, data, block, texte_utilisateur, reponse_propre):
    titre = data.get("title") or data.get("titre") or ""
    notes = data.get("notes") or ""
    result = await _google(creer_google_task, titre, notes)
    parler(result)


@registre_actions.action("list_tasks", reserve=True)
async def _list_tasks(action, data, block, texte_utilisateur, reponse_propre):
    result = await _google(lister_google_tasks)
    parler(f"Voici vos tâches à faire dans Google Tasks{nom_virgule()}. {result}")


@registre_actions.action("complete_task", reserve=True)
async def _complete_task(action, data, block, texte_utilisateur, reponse_propre):
    titre = data.get("title") or data.get("titre") or ""
    result = await _google(complete_google_task, titre)
    parler(result)


@registre_actions.action("delete_task", reserve=True)
async def _delete_task(action, data, block, texte_utilisateur, reponse_propre):
    titre = data.get("title") or data.get("titre") or ""
    if not await demander_confirmation(None, f"Supprimer la tâche « {titre} » ?"):
        parler(f"Suppression annulée{nom_virgule()}.")
    else:
        result = await _google(delete_google_task, titre)
        parler(result)


@registre_actions.action("send_email", reserve=True)
async def _send_email(action, data, block, texte_utilisateur, reponse_propre):
    destinataire = data.get("to") or data.get("destinataire") or ""
    sujet = data.get("subject") or data.get("sujet") or "Message de JARVIS"
    corps = data.get("body") or data.get("corps") or ""
    if not await demander_confirmation(None, f"Envoyer un e-mail à {destinataire or 'un destinataire inconnu'}, sujet : {sujet} ?"):
        parler(f"Envoi annulé{nom_virgule()}.")
    else:
        result = await _google(expedier_email, destinataire, sujet, corps)
        parler(result)


@registre_actions.action("reply_email", reserve=True)
async def _reply_email(action, data, block, texte_utilisateur, reponse_propre):
    corps = data.get("body") or data.get("corps") or ""
    msg_id = data.get("original_msg_id") or None
    if not await demander_confirmation(None, "Envoyer cette réponse par e-mail ?"):
        parler(f"Réponse annulée{nom_virgule()}.")
    else:
        result = await _google(repondre_au_mail, corps, msg_id)
        parler(result)


@registre_actions.action("read_full_email", reserve=True)
async def _read_full_email(action, data, block, texte_utilisateur, reponse_propre):
    msg_id = data.get("msg_id") or None
    result = await _google(lire_detail_email, msg_id)
    parler(f"Voici le contenu de l'e-mail : {result}")


@registre_actions.action("archive_email", reserve=True)
async def _archive_email(action, data, block, texte_utilisateur, reponse_propre):
    msg_id = data.get("msg_id") or None
    result = await _google(archiver_email, msg_id)
    parler(result)


@registre_actions.action("delete_email", reserve=True)
async def _delete_email(action, data, block, texte_utilisateur, reponse_propre):
    msg_id = data.get("msg_id") or None
    if not await demander_confirmation(None, "Mettre cet e-mail à la corbeille ?"):
        parler(f"Suppression annulée{nom_virgule()}.")
    else:
        result = await _google(effacer_email, msg_id)
        parler(result)


@registre_actions.action("create_event", reserve=True)
async def _create_event(action, data, block, texte_utilisateur, reponse_propre):
    summary = data.get("summary") or data.get("titre") or "Événement"
    start_time = data.get("start") or data.get("debut") or ""
    end_time = data.get("end") or data.get("fin") or ""
    description = data.get("description") or None
    result = await _google(creer_evenement_calendar, summary, start_time, end_time, description)
    parler(result)


@registre_actions.action("update_event", reserve=True)
async def _update_event(action, data, block, texte_utilisateur, reponse_propre):
    old_title = data.get("old_title") or data.get("ancien_titre") or ""
    new_title = data.get("new_title") or data.get("nouveau_titre") or None
    new_start = data.get("new_start") or data.get("nouvelle_heure") or None
    new_end = data.get("new_end") or data.get("fin_heure") or None
    result = await _google(modifier_evenement_calendar, old_title, new_title, new_start, new_end)
    parler(result)


@registre_actions.action("delete_event", reserve=True)
async def _delete_event(action, data, block, texte_utilisateur, reponse_propre):
    title = data.get("title") or data.get("titre") or ""
    if not await demander_confirmation(None, f"Supprimer l'événement « {title} » de votre agenda ?"):
        parler(f"Suppression annulée{nom_virgule()}.")
    else:
        result = await _google(supprimer_evenement_calendar, title)
        parler(result)


@registre_actions.action("append_sheet", reserve=True)
async def _append_sheet(action, data, block, texte_utilisateur, reponse_propre):
    valeurs = data.get("values") or data.get("valeurs") or []
    sheet_id = data.get("spreadsheet_id") or None
    onglet = data.get("onglet") or "Feuille 1"
    result = await _google(ajouter_ligne_sheet, valeurs, sheet_id, onglet)
    parler(result)


@registre_actions.action("read_sheet", reserve=True)
async def _read_sheet(action, data, block, texte_utilisateur, reponse_propre):
    cell_range = data.get("range") or data.get("plage") or "A1:Z10"
    sheet_id = data.get("spreadsheet_id") or None
    result = await _google(lire_donnees_sheet, cell_range, sheet_id)
    parler(f"Voici les données lues de la feuille : {result}")


@registre_actions.action("read_doc", reserve=True)
async def _read_doc(action, data, block, texte_utilisateur, reponse_propre):
    doc_id = data.get("doc_id") or None
    result = await _google(lire_contenu_doc, doc_id)
    parler(f"Voici le contenu du document : {result}")


@registre_actions.action("upload_file", reserve=True)
async def _upload_file(action, data, block, texte_utilisateur, reponse_propre):
    local_path = data.get("local_path") or data.get("chemin") or ""
    folder_id = data.get("folder_id") or data.get("dossier_id") or None
    result = await _google(charger_fichier_drive, local_path, folder_id)
    parler(result)


@registre_actions.action("share_file", reserve=True)
async def _share_file(action, data, block, texte_utilisateur, reponse_propre):
    email = data.get("email") or data.get("destinataire") or ""
    role = data.get("role") or "reader"
    file_id = data.get("file_id") or None
    if not await demander_confirmation(None, f"Partager ce fichier avec {email or 'cette personne'} ?"):
        parler(f"Partage annulé{nom_virgule()}.")
    else:
        result = await _google(partager_fichier_drive, email, role, file_id)
        parler(result)


@registre_actions.action("create_folder", reserve=True)
async def _create_folder(action, data, block, texte_utilisateur, reponse_propre):
    folder_name = data.get("folder_name") or data.get("nom_dossier") or "Nouveau Dossier"
    parent_folder_id = data.get("parent_folder_id") or data.get("dossier_parent_id") or None
    result = await _google(creer_dossier_drive, folder_name, parent_folder_id)
    parler(result)


@registre_actions.action("meteo")
async def _meteo(action, data, block, texte_utilisateur, reponse_propre):
    ville = data.get("ville") or None
    parler(f"Je consulte la meteo, un instant{nom_espace()}.")
    result = meteo_du_moment(ville)
    parler(result)


@registre_actions.action("alerte_meteo")
async def _alerte_meteo(action, data, block, texte_utilisateur, reponse_propre):
    ville = data.get("ville") or None
    result = alertes_meteo(ville)
    parler(result)


@registre_actions.action("recherche_web")
async def _recherche_web(action, data, block, texte_utilisateur, reponse_propre):
    query = data.get("query", "")
    parler(f"Je cherche sur internet : {query}.")
    result = resume_recherche_web(query)
    from core import injection
    injection.marquer("recherche web", result)
    parler(result)


@registre_actions.action("recherche_images")
async def _recherche_images(action, data, block, texte_utilisateur, reponse_propre):
    query = data.get("query", "")
    nb = int(data.get("nb", 6))
    parler(f"Je recherche des images de {query} sur internet, un instant{nom_espace()}.")
    cfg = _lire_config()
    engine = cfg.get("image_search_engine", "serpapi")
    urls = images_par_moteur(query, nb_images=nb, engine=engine)
    if urls:
        msg_json = json.dumps({
            "type": "show_images",
            "query": query,
            "images": urls,
        })
        if shared.CONNECTED_CLIENTS:
            try:
                await asyncio.gather(*[ws.send(msg_json) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)
            except Exception as e:
                print(f"[ERREUR WS] Broadcast images: {e}")
        parler(f"Voilà, j'affiche {len(urls)} image{'s' if len(urls) > 1 else ''} de {query} sur votre interface{nom_virgule()}.")
    else:
        parler(f"Désolé{nom_espace()}, je n'ai pas trouvé d'images pour {query}.")


@registre_actions.action("recherche_approfondie")
async def _recherche_approfondie(action, data, block, texte_utilisateur, reponse_propre):
    query = data.get("query", "")
    parler(f"Je lance une recherche approfondie sur {query}{nom_virgule()}. Cela peut prendre quelques secondes pendant que j'analyse les sources.")
    # Appel de l'agent autonome
    research_data = await shared.browser_agent.search_and_browse(query)
    if not research_data or "error" in research_data[0]:
        parler(f"Je suis désolé{nom_espace()}, mais je n'ai pas pu accéder aux sites web pour le moment.")
    else:
        # On prépare un prompt pour que l'IA synthétise les résultats
        from core import injection
        for d in research_data:
            if injection.niveau_max(injection.marquer(f"web {d['url']}", d["content"])) >= injection.ELEVE:
                d["content"] = "[contenu écarté : formules d'injection détectées]"
        from core import citations
        context, urls_sources = citations.sources_numerotees(research_data, injection.entourer)
        prompt_synthese = (
            f"Voici les résultats de ma recherche approfondie sur '{query}' :\n\n"
            f"{context}\n\n"
            f"En tant que JARVIS, fais une synthèse élégante, précise et complète de ces informations pour {nom_ou_utilisateur()}. "
            + citations.consigne_citation(len(urls_sources))
        )
        synthese = await interroger_ia(prompt_synthese, update_hist=False, skip_local=True)
        if synthese:
            synthese, verifies, cites = citations.verifier(synthese, [d["content"] for d in research_data])
            print(f"[SOURCES] {verifies} extrait(s) vérifié(s) sur {cites} : les phrases à extrait introuvable sont retirées.")
            try:
                from core.web_bridge import envoyer_carte_contextuelle
                await envoyer_carte_contextuelle("Sources", citations.liste_sources(urls_sources, citations.numeros_utilises(synthese, len(urls_sources))), duree=20000)
            except Exception as e:
                print(f"[SOURCES] Carte non envoyée : {e}")
            if data.get("rapport"):
                from module.rapport import ecrire
                chemin = ecrire(query, synthese, urls_sources)
                synthese = synthese.split("\n\n")[0]
                parler(f"Rapport enregistré dans {os.path.basename(chemin)}, dossier Rapports JARVIS.")
            synthese = citations.pour_la_voix(synthese)
            print("\n[BROWSER] --- SOURCES CONSULTÉES ---")
            for d in research_data:
                print(f" > {d['url']}")
            print("[BROWSER] ---------------------------\n")
            parler(synthese)


@registre_actions.action("web_agent_task", reserve=True)
async def _web_agent_task(action, data, block, texte_utilisateur, reponse_propre):
    task_desc = data.get("task", "")
    if not task_desc:
        parler(f"Désolé{nom_espace()}, je n'ai pas compris la tâche à effectuer.")
    else:
        from module import agent_web
        parler(await agent_web.tache_complete(task_desc))


@registre_actions.action("pc_agent_task", reserve=True)
async def _pc_agent_task(action, data, block, texte_utilisateur, reponse_propre):
    task_desc = data.get("task", "")
    if not task_desc:
        parler(f"Désolé{nom_espace()}, je n'ai pas compris la tâche à effectuer.")
    else:
        from plugins import agent_pc_resolver
        parler(await agent_pc_resolver.resoudre_agent_pc(f"agent pc : {task_desc}"))


@registre_actions.action("studio_task", reserve=True)
async def _studio_task(action, data, block, texte_utilisateur, reponse_propre):
    demande = data.get("task", "")
    if not demande:
        parler(f"Désolé{nom_espace()}, je n'ai pas compris la demande.")
    else:
        from plugins import studio_resolver
        parler(await studio_resolver.resoudre_studio(f"studio : {demande}"))


@registre_actions.action("atelier_task", reserve=True)
async def _atelier_task(action, data, block, texte_utilisateur, reponse_propre):
    demande = data.get("task", "")
    if not demande:
        parler(f"Désolé{nom_espace()}, je n'ai pas compris la demande.")
    else:
        from plugins import atelier_resolver
        parler(await atelier_resolver.resoudre_atelier(f"atelier : {demande}") or f"Désolé{nom_espace()}, je n'ai pas pu lancer l'atelier.")


@registre_actions.action("video_task", reserve=True)
async def _video_task(action, data, block, texte_utilisateur, reponse_propre):
    demande = (data.get("task") or "").strip()
    from plugins import video_resolver
    phrase = demande if demande.lower().startswith("modifie la vid") else f"vidéo : {demande}"
    parler(await video_resolver.resoudre_video(phrase) or f"Désolé{nom_espace()}, je n'ai pas compris la vidéo voulue.")


@registre_actions.action("fermer_navigateur_agent")
async def _fermer_navigateur_agent(action, data, block, texte_utilisateur, reponse_propre):
    result = await stop_visual_agent()
    parler(result)


@registre_actions.action("voir_ecran", reserve=True)
async def _voir_ecran(action, data, block, texte_utilisateur, reponse_propre):
    inst = data.get("instruction", "")
    res = await vision_cliquer(inst)
    parler(res)


@registre_actions.action("whatsapp_appel", reserve=True)
async def _whatsapp_appel(action, data, block, texte_utilisateur, reponse_propre):
    contact = data.get("contact")
    if contact:
        await appeler_via_whatsapp(contact)
        parler(f"Appel WhatsApp vers {contact} lancé.")
    else:
        parler(f"Désolé{nom_espace()}, je n'ai pas trouvé le nom du contact à appeler.")


@registre_actions.action("vision_ecrire", reserve=True)
async def _vision_ecrire(action, data, block, texte_utilisateur, reponse_propre):
    inst = data.get("instruction", "")
    txt  = data.get("texte", "")
    res  = await vision_saisir(inst, txt)
    parler(res)


@registre_actions.action("vision_chercher_sur_site", reserve=True)
async def _vision_chercher_sur_site(action, data, block, texte_utilisateur, reponse_propre):
    txt = data.get("texte", "")
    parler(f"Je cherche la barre de recherche sur ce site{nom_virgule()}.")
    res = await vision_recherche_site(txt)
    parler(res)


@registre_actions.action("lance_camera")
async def _lance_camera(action, data, block, texte_utilisateur, reponse_propre):
    res = await vision_camera(texte_utilisateur)
    parler(res)


@registre_actions.action("vision_navigateur", reserve=True)
async def _vision_navigateur(action, data, block, texte_utilisateur, reponse_propre):
    res = await vision_sur_navigateur(texte_utilisateur)
    parler(res)


@registre_actions.action("analyse_live", reserve=True)
async def _analyse_live(action, data, block, texte_utilisateur, reponse_propre):
    question = data.get("question", "Analyse mon écran et aide-moi.")
    parler(f"Je jette un œil à votre écran, un instant{nom_espace()}.")
    res = await jarvis_vision_analyse_live(question)
    parler(res)


@registre_actions.action("dictee", reserve=True)
async def _dictee(action, data, block, texte_utilisateur, reponse_propre):
        texte = data.get("texte", "")
        if texte:
            import pyautogui
            import pyperclip
            pyperclip.copy(texte)
            await asyncio.sleep(0.1)
            pyautogui.hotkey('ctrl', 'v')
            parler(f"C'est tapé{nom_virgule()}.")

    # --- ACTIONS ALARMES ---


@registre_actions.action("alarme_set")
async def _alarme_set(action, data, block, texte_utilisateur, reponse_propre):
    heure = data.get("heure", "")
    label = data.get("label", "Alarme")
    ok, msg = ajouter_alarme(heure, label)
    parler(msg)


@registre_actions.action("alarme_list")
async def _alarme_list(action, data, block, texte_utilisateur, reponse_propre):
    msg = lister_alarmes()
    # Si l'intro de l'IA annonce déjà les alarmes, on retire le préfixe redondant
    intro_lower = reponse_propre.lower()
    if "voici vos alarmes" in intro_lower or "voici tes alarmes" in intro_lower:
        if msg.startswith("Voici vos alarmes :"):
            msg = msg[len("Voici vos alarmes :"):].strip()
    parler(msg)


@registre_actions.action("alarme_cancel")
async def _alarme_cancel(action, data, block, texte_utilisateur, reponse_propre):
    heure = data.get("heure", "")
    label = data.get("label", "")
    ok, msg = annuler_alarme(heure, label)
    parler(msg)


@registre_actions.action("antivirus_scan", reserve=True)
async def _antivirus_scan(action, data, block, texte_utilisateur, reponse_propre):
    if shared.CONNECTED_CLIENTS:
        msg = json.dumps({"type": "antivirus_ouvrir"})
        await asyncio.gather(*[ws.send(msg) for ws in shared.CONNECTED_CLIENTS], return_exceptions=True)
    parler(f"J'initialise le protocole d'analyse de sécurité de votre système{nom_virgule()}. Scan en cours.")


@registre_actions.action("spotify_ouvrir", "deezer_demarrer")
async def _spotify_ouvrir(action, data, block, texte_utilisateur, reponse_propre):
    parler(f"J'ouvre Deezer{nom_virgule()}.")
    res = await deezer_demarrer()
    parler(res)


@registre_actions.action("spotify_rechercher", "deezer_chercher")
async def _spotify_rechercher(action, data, block, texte_utilisateur, reponse_propre):
    recherche = data.get("recherche", "")
    parler(f"Je recherche '{recherche}' sur Deezer{nom_virgule()}.")
    res = await deezer_chercher(recherche)
    parler(res)


@registre_actions.action("spotify_lecture_pause", "deezer_basculer_lecture")
async def _spotify_lecture_pause(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_basculer_lecture()
    parler(res)


@registre_actions.action("deezer_flow")
async def _deezer_flow(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_flow()
    parler(res)


@registre_actions.action("deezer_reprendre")
async def _deezer_reprendre(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_reprendre()
    parler(res)


@registre_actions.action("deezer_fermer")
async def _deezer_fermer(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_fermer()
    parler(res)


@registre_actions.action("spotify_stop", "deezer_arreter")
async def _spotify_stop(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_arreter()
    parler(res)


@registre_actions.action("spotify_suivant", "deezer_piste_suivante")
async def _spotify_suivant(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_piste_suivante()
    parler(res)


@registre_actions.action("spotify_precedent", "deezer_piste_precedente")
async def _spotify_precedent(action, data, block, texte_utilisateur, reponse_propre):
    res = await deezer_piste_precedente()
    parler(res)


@registre_actions.action("spotify_volume", "deezer_regler_volume")
async def _spotify_volume(action, data, block, texte_utilisateur, reponse_propre):
    direction = data.get("direction", "monter")
    paliers   = data.get("volume", data.get("paliers", 4)) if direction == "regler" else data.get("paliers", 4)
    res = await deezer_regler_volume(direction, paliers)
    parler(res)


@registre_actions.action("commande_jarvis", reserve=True)
async def _commande_jarvis(action, data, block, texte_utilisateur, reponse_propre):
    """Phrase libre reformulée par le modèle vers une commande locale. Liste fermée : ni réglages ni autorisations."""
    phrase = str(data.get("phrase", "")).strip()
    for nom in ("resoudre_sources", "resoudre_quotidien", "resoudre_proactif", "resoudre_annulation", "resoudre_journal", "resoudre_briefing"):
        fn = getattr(builtins, nom, None)
        if fn is None:
            continue
        reponse = await fn(phrase) if asyncio.iscoroutinefunction(fn) else fn(phrase)
        if reponse:
            module_catalogue.annoncer_pour_resolveur(nom)
            parler(reponse)
            return
    parler(f"Je n'ai pas compris cette commande{nom_virgule()}.")
