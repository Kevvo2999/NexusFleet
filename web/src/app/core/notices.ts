import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { auditTime, filter, merge } from 'rxjs';

import { errorMessage } from './errors';
import { Realtime } from './realtime';

export interface Notice {
  id: string;
  event_type: string;
  entity_id: string;
  title: string;
  body: string;
  read: boolean;
  created_at: string;
}

interface Page {
  notifications: Notice[];
  unread: number;
  next_before: string | null;
}

/** Notificaciones guarda el aviso poco después de que el cambio llega en vivo. */
const SETTLE_MS = 1500;
const URL = '/v1/notificaciones';

/** Avisos de la empresa. Cada usuario marca los suyos como leídos. */
@Injectable()
export class Notices {
  private readonly http = inject(HttpClient);

  /** Del más reciente al más antiguo. */
  readonly items = signal<Notice[]>([]);
  readonly unread = signal(0);
  readonly loaded = signal(false);
  readonly error = signal('');
  /** Cursor de los más antiguos, o nulo si ya no quedan. */
  readonly older = signal<string | null>(null);

  constructor() {
    const realtime = inject(Realtime);
    merge(realtime.changes.pipe(filter((event) => event.entity !== 'vehiculo')), realtime.resync)
      .pipe(auditTime(SETTLE_MS), takeUntilDestroyed())
      .subscribe(() => this.load());
    this.load();
  }

  load(): void {
    this.http.get<Page>(URL).subscribe({
      next: (page) => {
        const known = new Set(this.items().map((item) => item.id));
        const joins = page.notifications.some((item) => known.has(item.id));
        // Si llegaron tantos que hay un hueco, se empieza otra vez desde los últimos.
        if (!joins) this.older.set(page.next_before);
        this.items.update((items) => join(page.notifications, joins ? items : []));
        this.unread.set(page.unread);
        this.error.set('');
        this.loaded.set(true);
      },
      error: (error: unknown) => this.error.set(errorMessage(error)),
    });
  }

  loadOlder(): void {
    const before = this.older();
    if (!before) return;
    this.older.set(null);
    this.http.get<Page>(URL, { params: { before } }).subscribe({
      next: (page) => {
        this.items.update((items) => join(items, page.notifications));
        this.older.set(page.next_before);
      },
      error: () => this.older.set(before),
    });
  }

  markRead(notice: Notice): void {
    if (notice.read) return;
    this.http.post(`${URL}/${notice.id}/leida`, null).subscribe({
      next: () => {
        this.items.update((items) =>
          items.map((item) => (item.id === notice.id ? { ...item, read: true } : item)),
        );
        this.unread.update((unread) => Math.max(0, unread - 1));
      },
      // Queda sin leer: no vale la pena interrumpir por esto.
      error: () => undefined,
    });
  }

  markAllRead(): void {
    this.http.post(`${URL}/leidas`, null).subscribe({
      next: () => {
        this.items.update((items) => items.map((item) => ({ ...item, read: true })));
        this.load();
      },
      error: (error: unknown) => this.error.set(errorMessage(error)),
    });
  }
}

/** Une dos tramos sin repetir. Si un aviso está en los dos, vale el del primero. */
function join(first: Notice[], second: Notice[]): Notice[] {
  const ids = new Set(first.map((item) => item.id));
  return [...first, ...second.filter((item) => !ids.has(item.id))];
}
