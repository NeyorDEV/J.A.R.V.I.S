"""Notifications Windows (Discord, mails, WhatsApp…) : lecture seule par l'API Windows, à la demande ou pour un guet."""
import asyncio

from core.trace_erreurs import noter


async def _lire() -> list:
    from winsdk.windows.ui.notifications import KnownNotificationBindings, NotificationKinds
    from winsdk.windows.ui.notifications.management import UserNotificationListener
    ecouteur = UserNotificationListener.current
    if int(await ecouteur.request_access_async()) != 1:
        return []
    sortie = []
    for n in await ecouteur.get_notifications_async(NotificationKinds.TOAST):
        try:
            liaison = n.notification.visual.get_binding(KnownNotificationBindings.toast_generic)
            textes = [t.text for t in liaison.get_text_elements()] if liaison else []
            sortie.append({"id": n.id, "appli": n.app_info.display_info.display_name, "titre": textes[0] if textes else "",
                           "texte": " ".join(textes[1:])})
        except Exception as e:  # noqa: BLE001 — une notification illisible n'arrête pas la liste
            noter("module/notifications_windows.py:_lire", e)
    return sortie


def lire() -> list:
    """[{id, appli, titre, texte}], la plus ancienne d'abord ; [] si Windows refuse ou ne sait pas. Appel bloquant (dans un thread)."""
    try:
        return asyncio.run(_lire())
    except Exception as e:  # noqa: BLE001
        noter("module/notifications_windows.py:lire", e)
        return []


def concerne(n: dict, qui: str) -> bool:
    return qui.lower() in f"{n['appli']} {n['titre']} {n['texte']}".lower()


def resumer(notifs: list, qui: str = "") -> str:
    if qui:
        notifs = [n for n in notifs if concerne(n, qui)]
    if not notifs:
        return f"Aucune notification de {qui}." if qui else "Aucune notification."
    lignes = [f"{n['appli']}, {n['titre']} : {n['texte']}".rstrip(" :")[:160] for n in notifs[-4:]]
    reste = len(notifs) - len(lignes)
    return " ; ".join(lignes) + (f" ; et {reste} de plus." if reste else ".")
