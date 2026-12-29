import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { EMPTY, catchError, map } from 'rxjs';

import { Collection } from './collection';
import { Incident, Order, Vehicle } from './models';
import { Motion } from './motion';
import { Change, DomainEvent, Realtime } from './realtime';

const RECENT_EVENTS = 40;
/** El `seq` se comparte entre empresas: se mira más atrás para reunir los de esta. */
const RECENT_RANGE = 500;

interface IncidentPage {
  incidents: Incident[];
  next_before: string | null;
}

/**
 * Estado de la empresa que comparten todas las páginas: vehículos, órdenes e
 * incidentes. Se lee una vez por REST y se mantiene al día con los eventos.
 */
@Injectable()
export class Fleet {
  private readonly http = inject(HttpClient);
  private readonly motion = inject(Motion);
  private readonly realtime = inject(Realtime);

  private readonly apply = (change: () => void) => this.motion.run(change);

  readonly vehicles = new Collection<Vehicle>(
    this.http,
    '/v1/vehiculos',
    this.http.get<Vehicle[]>('/v1/vehiculos'),
    this.apply,
  );
  readonly orders = new Collection<Order>(
    this.http,
    '/v1/ordenes',
    this.http.get<Order[]>('/v1/ordenes'),
    this.apply,
  );
  readonly incidents = new Collection<Incident>(
    this.http,
    '/v1/incidentes',
    this.http
      .get<IncidentPage>('/v1/incidentes', { params: { limit: 100 } })
      .pipe(map((page) => this.readPage(page))),
    this.apply,
  );

  readonly live = this.realtime.live;
  /** Del más reciente al más antiguo. */
  readonly activity = signal<DomainEvent[]>([]);
  /** Cursor de los incidentes más antiguos, o nulo si ya no quedan. */
  readonly olderIncidents = signal<string | null>(null);

  constructor() {
    this.realtime.changes.pipe(takeUntilDestroyed()).subscribe((event) => this.receive(event));
    this.realtime.resync.pipe(takeUntilDestroyed()).subscribe((seq) => {
      this.reload();
      this.loadActivity(seq);
    });
    // También sin el canal en vivo: si Monitoreo está caído, la web sigue sirviendo.
    this.reload();
    this.realtime.start();
  }

  reload(): void {
    this.vehicles.load();
    this.orders.load();
    this.incidents.load();
  }

  loadOlderIncidents(): void {
    const before = this.olderIncidents();
    if (!before) return;
    this.olderIncidents.set(null);
    this.http.get<IncidentPage>('/v1/incidentes', { params: { limit: 100, before } }).subscribe({
      next: (page) => {
        this.incidents.merge(page.incidents);
        this.olderIncidents.set(page.next_before);
      },
      error: () => this.olderIncidents.set(before),
    });
  }

  private readPage(page: IncidentPage): Incident[] {
    // Al releer la primera página no se pierde el lugar de las que ya se pidieron.
    if (!this.incidents.loaded()) this.olderIncidents.set(page.next_before);
    return page.incidents;
  }

  private receive(event: DomainEvent): void {
    this.remember([event]);
    const { entity_id: id, version } = event;
    const status = event.data['to_status'] ?? event.data['status'];
    if (event.entity === 'vehiculo') {
      this.vehicles.patch(id, { version, status: status as Vehicle['status'] });
      this.complete(this.vehicles, id);
    } else if (event.entity === 'orden') {
      this.orders.patch(id, { version, status: status as Order['status'] });
      this.complete(this.orders, id);
    } else if (event.entity === 'incidente') {
      this.incidents.patch(id, { version, status: status as Incident['status'] });
      this.complete(this.incidents, id);
    }
  }

  private complete(
    collection: { fetch: Collection<Vehicle | Order | Incident>['fetch'] },
    id: string,
  ): void {
    // Si falla, queda lo que trajo el evento hasta la próxima lectura.
    collection
      .fetch(id)
      .pipe(catchError(() => EMPTY))
      .subscribe();
  }

  private loadActivity(lastSeq: number): void {
    const since = Math.max(0, lastSeq - RECENT_RANGE);
    this.http
      .get<{ changes: Change[] }>('/v1/monitoreo/cambios', {
        params: { since, limit: RECENT_RANGE },
      })
      .pipe(catchError(() => EMPTY))
      .subscribe(({ changes }) => this.remember(changes.map((change) => change.event)));
  }

  private remember(events: DomainEvent[]): void {
    this.activity.update((current) => {
      const byId = new Map([...current, ...events].map((event) => [event.id, event]));
      return [...byId.values()]
        .sort((a, b) => b.time.localeCompare(a.time))
        .slice(0, RECENT_EVENTS);
    });
  }
}
