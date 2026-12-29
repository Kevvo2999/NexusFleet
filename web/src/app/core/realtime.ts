import { Injectable, OnDestroy, inject, signal } from '@angular/core';
import { Subject } from 'rxjs';

import { Session } from './session';

export interface DomainEvent {
  id: string;
  type: string;
  entity: 'orden' | 'vehiculo' | 'incidente';
  entity_id: string;
  version: number;
  time: string;
  data: Record<string, unknown>;
}

export interface Change {
  type: 'change';
  seq: number;
  event: DomainEvent;
}

type Message = { type: 'hello'; last_seq: number } | { type: 'resync' } | Change;

const PING_MS = 25_000;
const MAX_RETRY_MS = 15_000;

/**
 * Canal `/ws/v1/estados`. Al reconectar envía el último `seq` visto y recibe lo que
 * pasó mientras tanto. Los reintentos se espacian cada vez más, con una parte al azar
 * para que todos los clientes no vuelvan a la vez.
 */
@Injectable()
export class Realtime implements OnDestroy {
  private readonly session = inject(Session);

  readonly live = signal(false);
  readonly changes = new Subject<DomainEvent>();
  /** Hay que volver a leer todo: primera conexión, o demasiados cambios perdidos. */
  readonly resync = new Subject<number>();

  private socket: WebSocket | null = null;
  private lastSeq: number | null = null;
  private retries = 0;
  private retryTimer?: ReturnType<typeof setTimeout>;
  private pingTimer?: ReturnType<typeof setInterval>;
  private answered = true;
  private stopped = false;

  start(): void {
    this.session.freshToken().subscribe({
      next: (token) => !this.stopped && this.open(token),
      error: () => this.retry(),
    });
  }

  ngOnDestroy(): void {
    this.stopped = true;
    clearTimeout(this.retryTimer);
    clearInterval(this.pingTimer);
    this.socket?.close();
  }

  private open(token: string): void {
    const query = new URLSearchParams({ token });
    if (this.lastSeq !== null) query.set('since', String(this.lastSeq));
    const origin = location.origin.replace(/^http/, 'ws');
    const socket = new WebSocket(`${origin}/ws/v1/estados?${query}`);
    this.socket = socket;

    socket.onmessage = ({ data }: MessageEvent<string>) => {
      this.answered = true;
      if (data !== 'pong') this.receive(JSON.parse(data) as Message);
    };
    socket.onclose = () => {
      clearInterval(this.pingTimer);
      this.live.set(false);
      this.retry();
    };
    this.answered = true;
    this.pingTimer = setInterval(() => {
      // Una red caída no siempre avisa: sin respuesta al ping anterior, se reconecta.
      if (!this.answered) return socket.close();
      this.answered = false;
      if (socket.readyState === WebSocket.OPEN) socket.send('ping');
    }, PING_MS);
  }

  private receive(message: Message): void {
    if (message.type === 'hello') {
      this.retries = 0;
      this.live.set(true);
      if (this.lastSeq === null) {
        this.lastSeq = message.last_seq;
        this.resync.next(message.last_seq);
      }
    } else if (message.type === 'resync') {
      this.resync.next(this.lastSeq ?? 0);
    } else if (this.lastSeq === null || message.seq > this.lastSeq) {
      this.lastSeq = message.seq;
      this.changes.next(message.event);
    }
  }

  private retry(): void {
    if (this.stopped || !this.session.active()) return;
    const limit = Math.min(MAX_RETRY_MS, 500 * 2 ** this.retries++);
    this.retryTimer = setTimeout(() => this.start(), limit * (0.5 + Math.random() / 2));
  }
}
