// Transport du Remote Control : le navigateur parle à JARVIS par un relais (Cloudflare Worker) auquel le PC est connecté de lui-même.
// Tout est chiffré de bout en bout (WebCrypto) : ECDH P-256 entre une clé éphémère d'ici et la clé fixe du PC (lue dans le lien d'appairage, jamais envoyée au relais),
// HKDF-SHA256 (sel = nonces des deux côtés) pour deux clés AES-256-GCM, une par sens, nonce = compteur strictement croissant.
// Même construction côté PC : backend/core/remote_crypto.py. `CanalRelais` imite la partie de WebSocket que utilise liaison.ts.

export interface InfosRelais { origine: string; salle: string; cle: string }   // cle : clé publique du PC (base64 url)

const CLE_STOCKAGE = "jarvis_relais";
const INFO = new TextEncoder().encode("jarvis-rc-v1");

export function b64(u: Uint8Array): string {
  let s = "";
  for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192));
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
export function deb64(t: string): Uint8Array {
  const s = atob(t.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (t.length % 4)) % 4));
  return Uint8Array.from(s, (c) => c.charCodeAt(0));
}
const buf = (u: Uint8Array): ArrayBuffer => u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength) as ArrayBuffer;

/** Lien d'appairage (#r=salle&k=clé du PC&c=code) : mémorise le relais (cette page vient de lui) et le renvoie. Le fragment n'est pas envoyé au serveur. */
export function lireAdresseRelais(): InfosRelais | null {
  const salle = location.hash.match(/[#&]r=([0-9a-f]{32})/)?.[1];
  const cle = location.hash.match(/[#&]k=([A-Za-z0-9_-]{80,100})/)?.[1];
  if (!salle || !cle) return null;
  const infos = { origine: location.origin, salle, cle };
  try { localStorage.setItem(CLE_STOCKAGE, JSON.stringify(infos)); } catch { /* stockage indisponible : il faudra rouvrir le lien */ }
  return infos;
}

export function lireRelais(): InfosRelais | null {
  try {
    const i = JSON.parse(localStorage.getItem(CLE_STOCKAGE) || "null");
    return i && i.origine === location.origin && i.salle && i.cle ? i : null;
  } catch { return null; }
}

type Ecouteur = (e: any) => void;

export class CanalRelais {
  readyState = 0;   // mêmes valeurs que WebSocket : 0 connexion, 1 ouvert (poignée de main faite), 3 fermé
  private ws: WebSocket;
  private ecouteurs: Record<string, Ecouteur[]> = { open: [], message: [], close: [] };
  private kEnvoi: CryptoKey | null = null;
  private kRecoit: CryptoKey | null = null;
  private nEnvoi = 0;
  private dernierRecu = -1;
  private enPoignee = false;
  private pair: CryptoKeyPair | null = null;
  private nc = new Uint8Array(16);
  private file: Promise<void> = Promise.resolve();   // envois et réceptions un par un : l'ordre des compteurs compte
  private ping: ReturnType<typeof setInterval>;

  constructor(private infos: InfosRelais) {
    this.ws = new WebSocket(`${infos.origine.replace(/^http/, "ws")}/c/${infos.salle}`);
    this.ws.addEventListener("message", (e) => { this.file = this.file.then(() => this.surTrame(String(e.data))).catch(() => this.fermer()); });
    this.ws.addEventListener("close", () => this.fermer());
    this.ping = setInterval(() => { if (this.ws.readyState === WebSocket.OPEN) this.ws.send("ping"); }, 25000);
  }

  addEventListener(type: string, fn: Ecouteur): void { this.ecouteurs[type]?.push(fn); }
  private emettre(type: string, e: any): void { this.ecouteurs[type]?.forEach((fn) => fn(e)); }

  private async surTrame(brut: string): Promise<void> {
    if (brut === "pong") return;
    const m = JSON.parse(brut);
    if (m.t === "pret") {   // le PC est là (ou vient de se reconnecter : il a perdu nos clés, on refait la poignée de main)
      this.kEnvoi = this.kRecoit = null;
      this.enPoignee = false;
      this.readyState = 0;
      await this.poigneeDeMain();
    } else if (m.t === "hote_absent") {
      this.kEnvoi = this.kRecoit = this.pair = null;
      this.enPoignee = false;
      this.readyState = 0;
      this.emettre("message", { data: JSON.stringify({ action: "relais_hote_absent" }) });
    } else if (m.t === "srv") await this.deriver(deb64(m.nh));
    else if (m.t === "m" && this.kRecoit) {
      if (!Number.isInteger(m.n) || m.n <= this.dernierRecu || m.n >= 2 ** 53) throw new Error("rejeu");
      const clair = await crypto.subtle.decrypt({ name: "AES-GCM", iv: buf(nonce(m.n)) }, this.kRecoit, buf(deb64(m.d)));
      this.dernierRecu = m.n;
      this.emettre("message", { data: new TextDecoder().decode(clair) });
    }
  }

  private async poigneeDeMain(): Promise<void> {
    if (this.enPoignee) return;
    this.enPoignee = true;
    this.pair = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, false, ["deriveBits"]);
    crypto.getRandomValues(this.nc);
    const pk = new Uint8Array(await crypto.subtle.exportKey("raw", this.pair.publicKey));
    this.ws.send(JSON.stringify({ t: "hello", pk: b64(pk), nc: b64(this.nc) }));
  }

  private async deriver(nh: Uint8Array): Promise<void> {
    if (!this.pair || nh.length !== 16) throw new Error("poignée de main inattendue");
    const hote = await crypto.subtle.importKey("raw", buf(deb64(this.infos.cle)), { name: "ECDH", namedCurve: "P-256" }, false, []);
    const secret = await crypto.subtle.deriveBits({ name: "ECDH", public: hote }, this.pair.privateKey, 256);
    const hk = await crypto.subtle.importKey("raw", secret, "HKDF", false, ["deriveBits"]);
    const sel = new Uint8Array(32);
    sel.set(this.nc, 0);
    sel.set(nh, 16);
    const okm = new Uint8Array(await crypto.subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt: buf(sel), info: buf(INFO) }, hk, 512));
    this.kEnvoi = await crypto.subtle.importKey("raw", buf(okm.slice(0, 32)), "AES-GCM", false, ["encrypt"]);
    this.kRecoit = await crypto.subtle.importKey("raw", buf(okm.slice(32)), "AES-GCM", false, ["decrypt"]);
    this.nEnvoi = 0;
    this.dernierRecu = -1;
    this.enPoignee = false;
    this.readyState = 1;
    this.emettre("open", {});
  }

  send(texte: string): void {
    this.file = this.file.then(async () => {
      if (!this.kEnvoi || this.ws.readyState !== WebSocket.OPEN) return;
      const n = this.nEnvoi++;
      const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv: buf(nonce(n)) }, this.kEnvoi, new TextEncoder().encode(texte));
      this.ws.send(JSON.stringify({ t: "m", n, d: b64(new Uint8Array(ct)) }));
    }).catch(() => this.fermer());
  }

  close(): void { this.ws.close(); this.fermer(); }

  private fermer(): void {
    if (this.readyState === 3) return;
    this.readyState = 3;
    clearInterval(this.ping);
    try { this.ws.close(); } catch { /* déjà fermé */ }
    this.emettre("close", {});
  }
}

function nonce(n: number): Uint8Array {
  const v = new Uint8Array(12);
  const dv = new DataView(v.buffer);
  dv.setUint32(4, Math.floor(n / 2 ** 32));
  dv.setUint32(8, n >>> 0);
  return v;
}
