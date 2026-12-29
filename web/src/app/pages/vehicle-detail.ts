import { Component, computed, inject, input } from '@angular/core';
import { LucideArrowLeft } from '@lucide/angular';
import { RouterLink } from '@angular/router';

import { dateTime } from '../core/clock';
import { Fleet } from '../core/fleet';
import { liveResource } from '../core/live-resource';
import {
  INCIDENT_STATUS_LABELS,
  ORDER_TYPE_LABELS,
  SEVERITY_LABELS,
  StatusChange,
  VEHICLE_STATUS_LABELS,
  VehicleStatus,
  isActiveOrder,
} from '../core/models';
import { orderState } from '../core/order-state';
import { Workspace } from '../core/workspace';
import { CarProfile } from '../ui/car-profile';
import { Timeline, TimelineEntry } from '../ui/timeline';

const newest = (a: { created_at: string }, b: { created_at: string }) =>
  b.created_at.localeCompare(a.created_at);

@Component({
  selector: 'app-vehicle-detail',
  imports: [CarProfile, LucideArrowLeft, RouterLink, Timeline],
  templateUrl: './vehicle-detail.html',
  styleUrls: ['./rows.css', './vehicle-detail.css'],
})
export class VehicleDetail {
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  readonly id = input.required<string>();

  protected readonly labels = VEHICLE_STATUS_LABELS;
  protected readonly orderTypes = ORDER_TYPE_LABELS;
  protected readonly orderState = orderState;
  protected readonly incidentStatuses = INCIDENT_STATUS_LABELS;
  protected readonly severities = SEVERITY_LABELS;
  protected readonly dateTime = dateTime;

  protected readonly vehicle = computed(() => this.fleet.vehicles.get(this.id()));
  protected readonly orders = computed(() =>
    this.fleet.orders
      .all()
      .filter((order) => order.vehicle_id === this.id())
      .sort(newest),
  );
  protected readonly busy = computed(() => this.orders().some(isActiveOrder));
  protected readonly incidents = computed(() =>
    this.fleet.incidents
      .all()
      .filter((incident) => incident.vehicle_id === this.id())
      .sort(newest),
  );

  protected readonly history = liveResource<StatusChange<VehicleStatus>>(
    () => `/v1/vehiculos/${this.id()}/historial`,
    () => this.vehicle()?.version,
  );
  protected readonly timeline = computed<TimelineEntry[]>(() => {
    const vehicle = this.vehicle();
    if (!vehicle || !this.history.hasValue()) return [];
    const changes = this.history.value().map((change) => ({
      status: change.to_status,
      label: VEHICLE_STATUS_LABELS[change.to_status],
      who: this.workspace.userName(change.changed_by) ?? '',
      when: change.changed_at,
    }));
    return [
      ...changes.reverse(),
      { status: '', label: 'Registrado', who: '', when: vehicle.created_at },
    ];
  });
}
