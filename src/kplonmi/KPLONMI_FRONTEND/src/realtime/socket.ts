/**
 * WebSocket de messagerie : ticket à usage unique -> connexion -> écoute.
 * Reconnexion automatique avec attente croissante (1 s, 2 s, 4 s… 20 s max), et reconnexion
 * immédiate au retour du réseau ou de l'onglet. Un « ping » toutes les 25 s détecte les coupures silencieuses.
 */
import { core } from "@/api/session";
import { wsBase } from "@/config/config";
import type { Message } from "@/api/types";

export type Channel = "conv" | "group";
export type WsStatus = "connecting" | "open" | "closed";

export type WsEvent =
  | { type: "message"; channel: Channel; data: Message }
  | { type: "ack"; client_id: string | null; message_id: number; created_at: string }
  | { type: "error"; code: string; message: string }
  | { type: "notification"; event: string; data: Record<string, unknown> }
  | { type: "pong" };

export class Realtime {
  private ws: WebSocket | null = null;
  private stopped = false;
  private attempts = 0;
  private timer: number | undefined;
  private pingTimer: number | undefined;
  private lastSeen = 0;

  constructor(
    private channel: Channel,
    private onEvent: (e: WsEvent) => void,
    private onStatus: (s: WsStatus) => void
  ) {
    window.addEventListener("online", this.wake);
    document.addEventListener("visibilitychange", this.wake);
  }

  private wake = () => {
    if (this.stopped || document.visibilityState === "hidden") return;
    if (!this.ws || this.ws.readyState === WebSocket.CLOSED) this.connect();
  };

  start() {
    this.stopped = false;
    this.connect();
  }

  stop() {
    this.stopped = true;
    window.clearTimeout(this.timer);
    window.clearInterval(this.pingTimer);
    window.removeEventListener("online", this.wake);
    document.removeEventListener("visibilitychange", this.wake);
    this.ws?.close();
    this.ws = null;
  }

  get isOpen() {
    return this.ws?.readyState === WebSocket.OPEN;
  }

  /** Retourne false si la connexion n'est pas prête (le message reste alors en attente côté appelant). */
  send(payload: unknown): boolean {
    if (!this.isOpen) return false;
    try {
      this.ws!.send(JSON.stringify(payload));
      return true;
    } catch {
      return false;
    }
  }

  private async connect() {
    if (this.stopped || (this.ws && this.ws.readyState <= WebSocket.OPEN)) return;
    this.onStatus("connecting");
    try {
      const r = await core.post<{ data: { ticket: string } }>("ws_ticket");
      if (this.stopped) return;
      const ws = new WebSocket(`${wsBase()}/ws/${this.channel}?ticket=${encodeURIComponent(r.data.ticket)}`);
      this.ws = ws;
      ws.onopen = () => {
        this.attempts = 0;
        this.lastSeen = Date.now();
        this.onStatus("open");
        window.clearInterval(this.pingTimer);
        this.pingTimer = window.setInterval(() => {
          if (Date.now() - this.lastSeen > 70000) return ws.close(); // plus de nouvelles : on reconnecte
          this.send({ type: "ping" });
        }, 25000);
      };
      ws.onmessage = (m) => {
        this.lastSeen = Date.now();
        try {
          this.onEvent(JSON.parse(m.data));
        } catch {
          /* message illisible ignoré */
        }
      };
      ws.onclose = () => {
        window.clearInterval(this.pingTimer);
        this.onStatus("closed");
        this.retry();
      };
      ws.onerror = () => ws.close();
    } catch {
      this.onStatus("closed");
      this.retry();
    }
  }

  private retry() {
    if (this.stopped) return;
    window.clearTimeout(this.timer);
    const delay = Math.min(20000, 1000 * 2 ** this.attempts++) + Math.random() * 400;
    this.timer = window.setTimeout(() => this.connect(), delay);
  }
}
