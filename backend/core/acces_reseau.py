"""Adresses par lesquelles un téléphone peut joindre ce PC (wifi de la maison, Tailscale) et QR code d'appairage."""
import json
import os
import shutil
import socket
import subprocess

PORT_HUD = 5173
PORT_WS = 8765
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def ip_locale():
    """Adresse du PC sur le réseau local (aucun paquet n'est envoyé : l'OS choisit seulement l'interface de sortie)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None
    finally:
        s.close()


def _exe_tailscale():
    exe = shutil.which("tailscale")
    if exe:
        return exe
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        chemin = os.path.join(base, "Tailscale", "tailscale.exe")
        if os.path.exists(chemin):
            return chemin
    return None


def _json_tailscale(*args):
    exe = _exe_tailscale()
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=6, creationflags=_SANS_FENETRE)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def tailscale():
    """{'nom': 'pc.reseau.ts.net', 'ip': '100.x.y.z'} si Tailscale est installé et connecté, sinon None."""
    d = _json_tailscale("status", "--json")
    if not isinstance(d, dict) or d.get("BackendState") != "Running":
        return None
    moi = d.get("Self") or {}
    ips = moi.get("TailscaleIPs") or []
    ip4 = next((i for i in ips if "." in i), None)
    return {"nom": str(moi.get("DNSName", "")).rstrip("."), "ip": ip4}


def https_actif(nom: str) -> bool:
    """True si `tailscale serve` publie déjà le HUD en HTTPS sur ce nom (nécessaire au micro du navigateur du téléphone)."""
    d = _json_tailscale("serve", "status", "--json")
    return bool(nom and isinstance(d, dict) and any(str(k).startswith(f"{nom}:") for k in (d.get("Web") or {})))


def activer_https_tailscale():
    """Publie le HUD (443) et le WebSocket (8765) de ce PC en HTTPS sur le réseau Tailscale. Renvoie (ok, message)."""
    exe = _exe_tailscale()
    if not exe:
        return False, "Tailscale n'est pas installé."
    try:
        for port in (443, PORT_WS):
            cible = PORT_HUD if port == 443 else PORT_WS
            r = subprocess.run([exe, "serve", "--bg", f"--https={port}", f"http://127.0.0.1:{cible}"], capture_output=True, text=True, timeout=30, creationflags=_SANS_FENETRE)
            if r.returncode != 0:
                return False, (r.stderr or r.stdout or "échec").strip()[:200]
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)[:200]
    return True, "ok"


def adresses():
    """[(libellé, adresse de base)] des plus sûres aux moins pratiques : HTTPS Tailscale, Tailscale, wifi local."""
    sortie = []
    ts = tailscale()
    if ts and ts["nom"] and https_actif(ts["nom"]):
        sortie.append(("Tailscale (HTTPS)", f"https://{ts['nom']}"))
    if ts and ts["ip"]:
        sortie.append(("Tailscale", f"http://{ts['ip']}:{PORT_HUD}"))
    ip = ip_locale()
    if ip:
        sortie.append(("Wifi de la maison", f"http://{ip}:{PORT_HUD}"))
    return sortie


def url_appairage(base: str, code: str) -> str:
    """Le code est dans le fragment (#) : il n'est jamais envoyé au serveur ni gardé dans ses journaux."""
    return f"{base}/telephone.html#code={code}"


def qr_uri(texte: str) -> str:
    """QR code (SVG, data:image/svg+xml) du texte donné."""
    import segno
    return segno.make(texte, error="m").svg_data_uri(scale=6, border=2, dark="#000000", light="#ffffff")
