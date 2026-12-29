import {
  LucideCarFront,
  LucideCircleCheck,
  LucideDroplets,
  LucideDynamicIcon,
  LucideOctagonX,
  LucideWrench,
} from '@lucide/angular';
import { Component, computed, input, output } from '@angular/core';

import { VEHICLE_STATUS_LABELS, Vehicle, VehicleStatus } from '../core/models';

/** La flota como un carril: cada tramo mide lo que pesa su estado, y sirve de filtro. */
@Component({
  selector: 'app-fleet-lane',
  imports: [LucideCarFront, LucideDynamicIcon],
  templateUrl: './fleet-lane.html',
  styleUrl: './fleet-lane.css',
})
export class FleetLane {
  readonly vehicles = input.required<Vehicle[]>();
  readonly selected = input<VehicleStatus | ''>();
  readonly pick = output<VehicleStatus | ''>();

  protected readonly icons = {
    AVAILABLE: LucideCircleCheck,
    IN_SERVICE: LucideDroplets,
    IN_MAINTENANCE: LucideWrench,
    OUT_OF_SERVICE: LucideOctagonX,
  };
  protected readonly labels = VEHICLE_STATUS_LABELS;
  protected readonly statuses = Object.keys(VEHICLE_STATUS_LABELS) as VehicleStatus[];
  protected readonly counts = computed(() => {
    const counts: Record<VehicleStatus, number> = {
      AVAILABLE: 0,
      IN_SERVICE: 0,
      IN_MAINTENANCE: 0,
      OUT_OF_SERVICE: 0,
    };
    for (const vehicle of this.vehicles()) counts[vehicle.status]++;
    return counts;
  });
}
