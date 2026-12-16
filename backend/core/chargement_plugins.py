"""Chargement en arrière-plan des plugins de résolution (gain de temps au démarrage)."""

import importlib

import core.shared as shared

# Ordre d'import d'origine conservé.
_PLUGINS = [
    "plugins.repetition_resolver",
    "plugins.audio_cibles_resolver",
    "plugins.perso_resolver",
    "plugins.protection_resolver",
    "plugins.alimentation_resolver",
    "plugins.maison_resolver",
    "plugins.quota_stt_resolver",
    "plugins.cout_llm_resolver",
    "plugins.briefing_resolver",
    "plugins.macros_resolver",
    "plugins.journal_resolver",
    "plugins.sauvegarde_resolver",
    "plugins.presse_papiers_resolver",
    "plugins.conversation_resolver",
    "plugins.habitudes_resolver",
    "plugins.ecran_resolver",
    "plugins.guide_resolver",
    "plugins.recherche_documents_resolver",
    "plugins.services_resolver",
    "plugins.voix_roles_resolver",
    "plugins.reunion_resolver",
    "plugins.suivi_resolver",
    "plugins.memoire_vivante_resolver",
    "plugins.appareils_resolver",
    "plugins.agent_web_resolver",
    "plugins.agent_pc_resolver",
    "plugins.atelier_resolver",
    "plugins.video_resolver",
    "plugins.quotidien_resolver",
    "plugins.reglages_voix_resolver",
    "plugins.sources_resolver",
    "plugins.annulation_resolver",
    "plugins.proactif_resolver",
    "plugins.studio_resolver",
    "plugins.langue_resolver",
    "plugins.musique_resolver",
    "plugins.tv_resolver",
    "plugins.steam_resolver",
    "plugins.navigateur_resolver",
    "plugins.discord_resolver",
    "plugins.skills_resolver",
    "plugins.local_resolver",
    "plugins.system_resolver",
    "plugins.extras",
    "plugins.memory_resolver",
    "plugins.list_manager",
    "plugins.time_resolver",
    "plugins.app_launcher_resolver",
    "plugins.dom_controller_resolver",
    "plugins.developer_resolver",
    "plugins.recipe_resolver",
    "plugins.os_autopilot_resolver",
    "plugins.local_mode_resolver",
    "plugins.network_resolver",
    "plugins.vue_de_dieu_resolver",
    "plugins.dev_swarm_resolver",
    "plugins.image_search_resolver",
    "plugins.uninstaller_resolver",
    "plugins.website_resolver",
    "plugins.image_edit_resolver",
    "plugins.document_generator_resolver",
    "plugins.plugin_creator_resolver",   # n'était importé nulle part (« crée un plugin » ne faisait rien)
]


def _charger_plugins():
    # Chaque plugin est importé séparément : avant, une seule erreur d'import (par
    # exemple un client Gemini créé sans clé) arrêtait le thread et tous les plugins
    # suivants manquaient, sans le moindre message.
    try:
        for nom in _PLUGINS:
            try:
                importlib.import_module(nom)
            except Exception as e:
                print(f"[PLUGINS] ⚠ {nom} non chargé : {type(e).__name__} : {e}")
    finally:
        shared._plugins_prets.set()
