// Relais du Remote Control de JARVIS. Une « salle » (Durable Object) par PC : un hôte (le PC) et au plus 8 navigateurs.
// Le relais ne lit jamais le contenu : il fait suivre des trames JSON dont la charge utile est chiffrée de bout en bout (AES-GCM, clé issue d'un ECDH entre le navigateur et le PC).
//   /h/<salle>  WebSocket du PC, protégé par l'en-tête x-hote-secret (son empreinte est fixée par la première connexion)
//   /c/<salle>  WebSocket d'un navigateur (la salle est un identifiant de 128 bits qu'on ne devine pas ; rien n'est obtenu sans la clé du PC)
// Trames : navigateur -> PC : {"t":"hello"|"m", ...} reçues par le PC avec "c" (identifiant du navigateur) ajouté ;
//          PC -> navigateur : {"c": <id>|"*", "t":..., ...} (le champ "c" est retiré), ou {"c": <id>, "t":"fermer"} pour couper un navigateur.
import { DurableObject } from "cloudflare:workers";

const SALLE = /^\/(h|c)\/([0-9a-f]{32})$/;
const MAX_NAVIGATEURS = 8;
const MAX_TAILLE = 65536;   // shortcut : pas de limite de débit par navigateur, la taille et le nombre de connexions suffisent pour un usage perso ; en ajouter si le relais est partagé

export default {
  async fetch(request, env) {
    const m = new URL(request.url).pathname.match(SALLE);
    if (!m) return new Response("Not found", { status: 404 });
    if (request.headers.get("Upgrade") !== "websocket") return new Response("WebSocket attendu", { status: 426 });
    return env.SALLE.get(env.SALLE.idFromName(m[2])).fetch(request);
  },
};

async function empreinte(texte) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(texte));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function egal(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

export class Salle extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    // « ping » / « pong » répondus sans réveiller la salle (garde la connexion ouverte à moindre coût)
    this.ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair("ping", "pong"));
  }

  async fetch(request) {
    const role = new URL(request.url).pathname.split("/")[1];
    if (role === "h") {
      const secret = request.headers.get("x-hote-secret") || "";
      if (secret.length < 32) return new Response("Secret manquant", { status: 401 });
      const vue = await empreinte(secret);
      const connue = await this.ctx.storage.get("hote");
      if (connue === undefined) await this.ctx.storage.put("hote", vue);
      else if (!egal(connue, vue)) return new Response("Refusé", { status: 403 });
      for (const ancien of this.ctx.getWebSockets("h")) { try { ancien.close(1000, "remplacé"); } catch { /* déjà fermé */ } }
    } else if (this.ctx.getWebSockets("c").length >= MAX_NAVIGATEURS) {
      return new Response("Trop de navigateurs", { status: 429 });
    }
    const [client, serveur] = Object.values(new WebSocketPair());
    const id = role === "h" ? "hote" : crypto.randomUUID().replaceAll("-", "").slice(0, 16);
    this.ctx.acceptWebSocket(serveur, role === "h" ? ["h"] : ["c", id]);
    if (role === "h") {
      serveur.send(JSON.stringify({ t: "ok" }));
      for (const nav of this.ctx.getWebSockets("c")) nav.send(JSON.stringify({ t: "pret" }));
    } else {
      const hote = this.ctx.getWebSockets("h")[0];
      if (hote) hote.send(JSON.stringify({ t: "ouvert", c: id }));
      serveur.send(JSON.stringify({ t: hote ? "pret" : "hote_absent" }));
    }
    return new Response(null, { status: 101, webSocket: client });
  }

  webSocketMessage(ws, message) {
    if (typeof message !== "string") { ws.close(1003, "texte seulement"); return; }
    if (message.length > MAX_TAILLE) { if (this.ctx.getTags(ws)[0] !== "h") ws.close(1009, "taille"); return; }
    let m;
    try { m = JSON.parse(message); } catch { return; }
    if (typeof m !== "object" || m === null) return;
    const etiquettes = this.ctx.getTags(ws);
    if (etiquettes[0] === "h") {
      const cible = m.c;
      delete m.c;
      const texte = JSON.stringify(m);
      for (const nav of this.ctx.getWebSockets("c")) {
        if (cible !== "*" && !this.ctx.getTags(nav).includes(cible)) continue;
        if (m.t === "fermer") nav.close(1000, "fin"); else nav.send(texte);
      }
    } else {
      const hote = this.ctx.getWebSockets("h")[0];
      if (!hote) { ws.send(JSON.stringify({ t: "hote_absent" })); return; }
      m.c = etiquettes[1];
      hote.send(JSON.stringify(m));
    }
  }

  webSocketClose(ws) { this.#fin(ws); }
  webSocketError(ws) { this.#fin(ws); }

  #fin(ws) {
    const etiquettes = this.ctx.getTags(ws);
    if (etiquettes[0] === "c") {
      const hote = this.ctx.getWebSockets("h")[0];
      if (hote) { try { hote.send(JSON.stringify({ t: "ferme", c: etiquettes[1] })); } catch { /* hôte déjà parti */ } }
    } else if (etiquettes[0] === "h" && !this.ctx.getWebSockets("h").some((w) => w !== ws)) {   // pas d'annonce si un nouvel hôte a déjà remplacé celui-ci
      for (const nav of this.ctx.getWebSockets("c")) { try { nav.send(JSON.stringify({ t: "hote_absent" })); } catch { /* navigateur déjà parti */ } }
    }
  }
}
