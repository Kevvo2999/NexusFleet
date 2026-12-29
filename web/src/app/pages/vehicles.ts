import { Component, computed, inject, input, linkedSignal, signal } from '@angular/core';
import { LucideSearch, LucidePlus } from '@lucide/angular';
import { RouterLink } from '@angular/router';

import { Fleet } from '../core/fleet';
import { VEHICLE_STATUS_LABELS, Vehicle, VehicleStatus } from '../core/models';
import { MAX_ANIMATED, Motion } from '../core/motion';
import { matches } from '../core/text';
import { Workspace } from '../core/workspace';
import { FleetLane } from '../ui/fleet-lane';

@Component({
  selector: 'app-vehicles',
  imports: [LucideSearch, LucidePlus, FleetLane, RouterLink],
  templateUrl: './vehicles.html',
  styleUrl: './vehicles.css',
})
export class Vehicles {
  private readonly motion = inject(Motion);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  /** Estado elegido desde el tablero, en la URL. */
  readonly estado = input<string>();

  protected readonly labels = VEHICLE_STATUS_LABELS;
  protected readonly vehicles = this.fleet.vehicles;

  protected readonly status = linkedSignal<VehicleStatus | ''>(() => {
    const status = this.estado() ?? '';
    return status in VEHICLE_STATUS_LABELS ? (status as VehicleStatus) : '';
  });
  protected readonly branch = signal('');
  protected readonly search = signal('');

  /** Vehículos que cumplen la búsqueda y la sucursal, sin mirar todavía el estado. */
  protected readonly matching = computed(() =>
    this.vehicles
      .all()
      .filter(
        (vehicle) =>
          (!this.branch() || vehicle.branch_id === this.branch()) &&
          matches(
            `${vehicle.plate} ${vehicle.brand} ${vehicle.model} ${vehicle.year}`,
            this.search(),
          ),
      ),
  );
  protected readonly rows = computed(() =>
    this.matching()
      .filter((vehicle) => !this.status() || vehicle.status === this.status())
      .sort((a, b) => a.plate.localeCompare(b.plate, 'es', { numeric: true })),
  );

  /** Volver a pulsar el estado elegido muestra otra vez todos. */
  protected pickStatus(status: VehicleStatus | ''): void {
    this.motion.run(() => this.status.set(this.status() === status ? '' : status));
  }

  protected pickBranch(id: string): void {
    this.motion.run(() => this.branch.set(id));
  }

  protected clear(): void {
    this.motion.run(() => {
      this.status.set('');
      this.branch.set('');
      this.search.set('');
    });
  }

  protected transitionName(vehicle: Vehicle): string | null {
    return this.vehicles.all().length <= MAX_ANIMATED ? vehicle.id : null;
  }

  protected working(vehicle: Vehicle): boolean {
    return vehicle.status === 'IN_SERVICE' || vehicle.status === 'IN_MAINTENANCE';
  }
}
