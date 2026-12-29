import { Component, computed, inject } from '@angular/core';
import { LucidePlus } from '@lucide/angular';
import { Router, RouterLink } from '@angular/router';

import { describe } from '../core/activity';
import { Clock, justNow } from '../core/clock';
import { Fleet } from '../core/fleet';
import {
  INCIDENT_STATUS_LABELS,
  ORDER_TYPE_LABELS,
  Order,
  SEVERITY_LABELS,
  Severity,
  VehicleStatus,
  isActiveOrder,
  isOpenIncident,
} from '../core/models';
import { MAX_ANIMATED } from '../core/motion';
import { orderState } from '../core/order-state';
import { Workspace } from '../core/workspace';
import { FleetLane } from '../ui/fleet-lane';

const DAY_MS = 86_400_000;
const SEVERITY_ORDER: Severity[] = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'];

/** Lo que pasa ahora en la empresa. Las tarjetas cambian de columna solas. */
@Component({
  selector: 'app-board',
  imports: [LucidePlus, FleetLane, RouterLink],
  templateUrl: './board.html',
  styleUrl: './board.css',
})
export class Board {
  private readonly router = inject(Router);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);
  protected readonly clock = inject(Clock);

  protected readonly justNow = justNow;
  protected readonly orderState = orderState;
  protected readonly types = ORDER_TYPE_LABELS;
  protected readonly incidentStatuses = INCIDENT_STATUS_LABELS;
  protected readonly severities = SEVERITY_LABELS;

  private readonly recent = computed(() =>
    this.fleet.orders
      .all()
      .filter(
        (order) => isActiveOrder(order) || this.clock.now() - Date.parse(order.updated_at) < DAY_MS,
      )
      .sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
  );
  protected readonly columns = computed(() => {
    const orders = this.recent();
    const having = (status: Order['status']) => orders.filter((order) => order.status === status);
    return [
      { title: 'Pendientes', orders: having('PENDING') },
      { title: 'Aceptadas', orders: having('ACCEPTED') },
      { title: 'En proceso', orders: having('IN_PROGRESS') },
      { title: 'Terminadas (24 h)', orders: orders.filter((order) => !isActiveOrder(order)) },
    ];
  });

  protected readonly incidents = computed(() =>
    this.fleet.incidents
      .all()
      .filter(isOpenIncident)
      .sort(
        (a, b) =>
          SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity) ||
          b.updated_at.localeCompare(a.updated_at),
      ),
  );
  protected readonly activity = computed(() => this.fleet.activity().map(describe));

  protected readonly error = computed(
    () => this.fleet.vehicles.error() || this.fleet.orders.error() || this.fleet.incidents.error(),
  );

  protected openVehicles(status: VehicleStatus | ''): void {
    void this.router.navigate(['/vehiculos'], { queryParams: status ? { estado: status } : {} });
  }

  protected counterpart(order: Order): string {
    const own = this.workspace.organization()?.id;
    return this.workspace.organizationName(
      order.requester_org_id === own ? order.provider_org_id : order.requester_org_id,
    );
  }

  protected transitionName(order: Order): string | null {
    return this.recent().length <= MAX_ANIMATED ? order.id : null;
  }
}
