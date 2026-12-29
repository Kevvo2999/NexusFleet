import { HttpClient, httpResource } from '@angular/common/http';
import {
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { LucideArrowLeft } from '@lucide/angular';
import { RouterLink } from '@angular/router';

import { dateTime } from '../core/clock';
import { errorMessage } from '../core/errors';
import { Fleet } from '../core/fleet';
import { liveResource } from '../core/live-resource';
import {
  INCIDENT_STATUS_LABELS,
  ORDER_STATUS_LABELS,
  ORDER_TYPE_LABELS,
  Order,
  OrderStatus,
  StatusChange,
} from '../core/models';
import { orderActions } from '../core/order-actions';
import { orderState } from '../core/order-state';
import { Workspace } from '../core/workspace';
import { ActionBar, ActionRequest } from '../ui/action-bar';
import { Timeline, TimelineEntry } from '../ui/timeline';
import { OrderWork } from './order-work';

@Component({
  selector: 'app-order-detail',
  imports: [LucideArrowLeft, ActionBar, OrderWork, RouterLink, Timeline],
  templateUrl: './order-detail.html',
  styleUrls: ['./order-detail.css', './rows.css'],
})
export class OrderDetail {
  private readonly http = inject(HttpClient);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  readonly id = input.required<string>();

  protected readonly types = ORDER_TYPE_LABELS;
  protected readonly dateTime = dateTime;
  protected readonly orderState = orderState;
  protected readonly stages = ['Aceptada', 'En proceso', 'Completada', 'Entregada'];

  protected readonly order = computed(() => this.fleet.orders.get(this.id()));
  protected readonly step = computed(() => {
    const order = this.order();
    if (order?.delivered_at) return 3;
    return ['ACCEPTED', 'IN_PROGRESS', 'COMPLETED'].indexOf(order?.status ?? '');
  });
  /** El vehículo solo se puede abrir si es de esta empresa. */
  protected readonly ownVehicle = computed(() =>
    this.fleet.vehicles.get(this.order()?.vehicle_id ?? ''),
  );

  protected readonly actions = computed(() => {
    const order = this.order();
    const user = this.workspace.user();
    const organization = this.workspace.organization();
    return order && user && organization ? orderActions(order, organization.id, user.role) : [];
  });
  protected readonly incidentStatuses = INCIDENT_STATUS_LABELS;
  protected readonly incidents = computed(() =>
    this.fleet.incidents.all().filter((incident) => incident.order_id === this.id()),
  );
  /** El lavadero o taller ya no tiene el vehículo si la orden no llegó a aceptarse. */
  protected readonly canReport = computed(() => {
    const status = this.order()?.status;
    return status === 'ACCEPTED' || status === 'IN_PROGRESS' || status === 'COMPLETED';
  });

  protected readonly sending = signal(false);
  protected readonly error = signal('');

  protected readonly history = liveResource<StatusChange<OrderStatus>>(
    () => `/v1/ordenes/${this.id()}/historial`,
    () => this.order()?.version,
  );
  protected readonly timeline = computed<TimelineEntry[]>(() => {
    const order = this.order();
    if (!order || !this.history.hasValue()) return [];
    const entries: TimelineEntry[] = this.history.value().map((change) => ({
      status: change.to_status,
      label: ORDER_STATUS_LABELS[change.to_status],
      who: this.who(order, change),
      when: change.changed_at,
      comment: change.comment,
    }));
    entries.unshift({
      status: 'PENDING',
      label: 'Solicitada',
      who: this.workspace.organizationName(order.requester_org_id),
      when: order.created_at,
    });
    if (order.delivered_at) {
      entries.push({
        status: 'COMPLETED',
        label: 'Entregada con firma',
        who: this.workspace.organizationName(order.provider_org_id),
        when: order.delivered_at,
      });
    }
    return entries.reverse();
  });

  private readonly signature = httpResource.blob(() =>
    this.order()?.delivered_at ? `/v1/ordenes/${this.id()}/firma` : undefined,
  );
  protected readonly signatureUrl = signal('');

  constructor() {
    effect(() => {
      const blob = this.signature.hasValue() ? this.signature.value() : null;
      untracked(() => {
        this.releaseSignature();
        if (blob) this.signatureUrl.set(URL.createObjectURL(blob));
      });
    });
    inject(DestroyRef).onDestroy(() => this.releaseSignature());
  }

  protected send({ to, comment }: ActionRequest<OrderStatus>): void {
    if (this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    this.http
      .post<Order>(`/v1/ordenes/${this.id()}/transicion`, { to_status: to, comment })
      .subscribe({
        next: (order) => {
          this.fleet.orders.put(order);
          this.sending.set(false);
        },
        error: (error: unknown) => {
          this.error.set(errorMessage(error));
          this.sending.set(false);
          // Quizá otra persona la cambió antes: se muestra cómo está ahora.
          this.fleet.orders.load();
        },
      });
  }

  /** El backend dice quién hizo el cambio, pero no de qué empresa: cada estado lo indica. */
  private who(order: Order, change: StatusChange<OrderStatus>): string {
    const organization =
      change.to_status === 'CANCELLED' ? order.requester_org_id : order.provider_org_id;
    return (
      this.workspace.userName(change.changed_by) ?? this.workspace.organizationName(organization)
    );
  }

  private releaseSignature(): void {
    if (this.signatureUrl()) URL.revokeObjectURL(this.signatureUrl());
    this.signatureUrl.set('');
  }
}
