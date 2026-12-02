"""Mémoire vivante, lot 2 : sources qui alimentent la file d'extraction.

Chaque source a un interrupteur (clé `memoire_sources` de jarvis_config.json, tout actif par défaut). Ce module fabrique les textes à analyser
(réunion, agenda, mail, journal, habitudes) et les met en file ; l'analyse elle-même reste celle de mv_extraction (filtre des données sensibles inclus).
"""

import json
import os
import re
import time

MAX_CARACTERES = 1500

SOURCES = {
    "conversation": "Conversations et faits que tu me dis",
    "reunion": "Comptes rendus de réunion",
    "journal": "Journal de ce que j'ai fait",
    "habitudes": "Habitudes repérées",
    "colis": "Colis et factures",
    "agenda": "Agenda",
    "mails": "Mails (expéditeur, sujet, début seulement)",
    "ecran": "Analyses d'écran que tu demandes",
    "agent_web": "Résultats de l'agent web",
    "agent_pc": "Résultats de l'agent PC",
    "studio": "Résultats du studio de création",
}
_ALIAS = {"fait": "conversation"}   # la file note « fait » pour un fait dit : même interrupteur que les conversations
_cache: dict = {}


def _config_path() -> str:
    from core import i18n
    return i18n._CONFIG


def _lire() -> dict:
    try:
        with open(_config_path(), encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


def actives() -> dict:
    """{source: bool} ; tout actif tant que rien n'a été coupé."""
    reglage = _lire().get("memoire_sources")
    reglage = reglage if isinstance(reglage, dict) else {}
    return {s: bool(reglage.get(s, True)) for s in SOURCES}


def active(source: str) -> bool:
    """Une source hors liste (« reprise » de l'existant) n'est pas coupable."""
    source = _ALIAS.get(source, source)
    return actives().get(source, True) if source in SOURCES else True


def regler(source: str, valeur: bool) -> None:
    if source not in SOURCES:
        raise ValueError(f"source inconnue : {source}")
    cfg = _lire()
    reglage = cfg.get("memoire_sources") if isinstance(cfg.get("memoire_sources"), dict) else {}
    reglage[source] = bool(valeur)
    cfg["memoire_sources"] = reglage
    with open(_config_path(), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def alimenter(source: str, texte: str) -> bool:
    """Met un texte en file pour la source donnée. False si la source est coupée, le texte vide ou la mémoire pas démarrée. Ne lève jamais."""
    try:
        from module import mv_extraction
        texte = (texte or "").strip()[:MAX_CARACTERES]
        if not texte or mv_extraction.travailleur is None or not active(source):
            return False
        mv_extraction.travailleur.enfiler(texte, source)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"[MÉMOIRE VIVANTE] Source {source} ignorée ({type(e).__name__})")
        return False


# ── textes à analyser ──

_NEWSLETTER = re.compile(r"no-?reply|newsletter|marketing|promo|notifications?@|mailing", re.I)
_CODE = re.compile(r"(code|otp|v[ée]rification|mot de passe|password|s[ée]curit[ée]).{0,80}\b\d{4,8}\b|\b\d{4,8}\b.{0,80}(code|otp|v[ée]rification|mot de passe|password)", re.I | re.S)


def _nom_expediteur(de: str) -> str:
    return (re.sub(r"<.*?>", "", de or "").strip().strip('"') or (de or "").strip())[:60]


def mail_utile(de: str, sujet: str, extrait: str, entetes=None, recu=None):
    """Texte court d'un mail (qui, quoi, quand : jamais le corps), ou None pour une newsletter ou un code de sécurité."""
    if _NEWSLETTER.search(de or "") or (entetes and "list-unsubscribe" in {k.lower() for k in entetes}):
        return None
    if _CODE.search(f"{sujet} {extrait}"):
        return None
    quand = f" le {recu:%d/%m/%Y}" if recu else ""
    return f"Mail de {_nom_expediteur(de)}{quand} : {(sujet or '').strip()[:120]}. {(extrait or '').strip()[:200]}"


def _heure(d) -> str:
    return f"{d.hour} h" + (f" {d.minute:02d}" if d.minute else "")


def texte_agenda(titre: str, debut, lieu: str = "") -> str:
    quand = f"le {debut:%d/%m/%Y}" + ("" if (debut.hour, debut.minute) == (0, 0) else f" à {_heure(debut)}")
    return f"Rendez-vous « {titre} » {quand}" + (f", lieu : {lieu}" if lieu else "") + "."


def texte_reunion(titre: str, cr: dict) -> str:
    lignes = [f"Réunion « {titre or 'sans titre'} » : {cr.get('resume', '')}"]
    lignes += [f"Décision : {d}" for d in cr.get("decisions", [])]
    for a in cr.get("actions", []):
        lignes.append("Action : " + (f"{a['qui']} : " if a.get("qui") else "") + a["quoi"] + (f" ({a['echeance']})" if a.get("echeance") else ""))
    return "\n".join(lignes)


def texte_journal(evenements: list, jour: str) -> str:
    """Les commandes données ce jour-là ; les autres événements du journal sont techniques et ne disent rien de la personne."""
    cmds = [e["texte"] for e in evenements if e.get("event") == "commande" and e.get("texte")]
    return f"Journée du {jour}. Commandes données à JARVIS : " + " ; ".join(cmds[:40]) + "." if cmds else ""


def texte_habitudes(habitudes: list) -> str:
    if not habitudes:
        return ""
    lignes = []
    for h in habitudes:
        heure, minute = h["heure"].split(":")
        lignes.append(f"« {h['commande']} » vers {int(heure)} h{'' if minute == '00' else ' ' + minute} ({h['vus']} jours sur {h['total']})")
    return "Habitudes de l'utilisateur : " + " ; ".join(lignes) + "."


_CARTE = ("J'apprends de : tes conversations, réunions, agenda, mails (expéditeur, sujet et début seulement), colis et factures, journal et habitudes, "
          "et de l'écran quand tu me demandes de l'analyser. Tout reste sur ton PC ; seul le texte à analyser passe par Gemini. "
          "Jamais de mot de passe, de banque, de coffre-fort ni d'empreinte vocale. "
          "Dis « arrête d'apprendre depuis les mails » pour couper une source, « sur quoi tu apprends » pour la liste.")


def annoncer_une_fois(base, envoyer, hud_connecte) -> bool:
    """Carte du HUD au premier lancement : ce que JARVIS apprend et comment le couper. N'est marquée vue que si un HUD était connecté."""
    if base.meta("carte_info_vue") or not hud_connecte():
        return False
    envoyer({"action": "ctx_card", "title": "Mémoire vivante", "text": _CARTE, "type": "info", "icon": "◈", "duration": 30000})
    base.definir_meta("carte_info_vue", True)
    return True


# ── lectures périodiques (appelées par la boucle de main.py, dans un thread) ──

def _vus(base) -> list:
    return base.meta("sources_vues") or []


def apprendre_google(base) -> int:
    """Agenda des 7 prochains jours et mails récents (principale, hors newsletters et codes), une seule fois chacun. Rien si Google n'est pas connecté sans interaction."""
    from datetime import datetime, timedelta

    from module.briefing import _google_pret
    if not _google_pret() or not (active("agenda") or active("mails")):
        return 0
    vus, n = _vus(base), 0
    from module import google_services as g
    if active("agenda"):
        service = g.service_agenda()
        if service:
            maintenant = datetime.now().astimezone()
            items = service.events().list(calendarId="primary", timeMin=maintenant.isoformat(), timeMax=(maintenant + timedelta(days=7)).isoformat(),
                                          singleEvents=True, orderBy="startTime", maxResults=25).execute().get("items", [])
            for e in items:
                cle = "ag:" + e.get("id", "") + ":" + (e["start"].get("dateTime") or e["start"].get("date", ""))
                debut = e["start"].get("dateTime") or e["start"].get("date")
                if cle in vus or not debut:
                    continue
                if alimenter("agenda", texte_agenda(e.get("summary", "sans titre"), datetime.fromisoformat(debut), e.get("location", ""))):
                    vus.append(cle)
                    n += 1
    if active("mails"):
        service = g.service_gmail()
        if service:
            liste = service.users().messages().list(userId="me", labelIds=["INBOX"], q="category:primary newer_than:3d", maxResults=15).execute().get("messages", [])
            for m in liste:
                cle = "ml:" + m["id"]
                if cle in vus:
                    continue
                msg = service.users().messages().get(userId="me", id=m["id"], format="metadata", metadataHeaders=["From", "Subject", "List-Unsubscribe"]).execute()
                h = {x["name"].lower(): x["value"] for x in msg.get("payload", {}).get("headers", [])}
                recu = datetime.fromtimestamp(int(msg["internalDate"]) / 1000) if msg.get("internalDate") else None
                vus.append(cle)   # même ignoré (newsletter, code) : inutile de le réexaminer
                texte = mail_utile(h.get("from", ""), h.get("subject", ""), msg.get("snippet", ""), h, recu)
                if texte and alimenter("mails", texte):
                    n += 1
    base.definir_meta("sources_vues", vus[-600:])
    return n


def apprendre_journal_et_habitudes(base, maintenant=None) -> int:
    """Une fois par jour : commandes de la veille (journal d'audit) et habitudes repérées."""
    from datetime import datetime, timedelta
    maintenant = maintenant or datetime.now()
    aujourdhui = maintenant.date().isoformat()
    if base.meta("journal_du") == aujourdhui:
        return 0
    base.definir_meta("journal_du", aujourdhui)
    n = 0
    if active("journal"):
        from core import audit_log
        hier = (maintenant - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        ev = audit_log.evenements_entre(hier, hier + timedelta(days=1))
        n += alimenter("journal", texte_journal(ev, f"{hier:%d/%m/%Y}"))
    if active("habitudes"):
        from module import habitudes
        n += alimenter("habitudes", texte_habitudes(habitudes.detecter(maintenant)))
    return n
