import { httpResource } from '@angular/common/http';
import { ApplicationRef, Component, computed, inject, signal } from '@angular/core';

import { errorMessage } from '../core/errors';
import { Branch, VEHICLE_STATUS_LABELS, Vehicle, VehicleStatus } from '../core/models';

/** Con más filas, mover cada una por separado haría lento el cambio de filtro. */
const MAX_ANIMATED_ROWS = 60;

const fold = (text: string) =>
  text
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();

@Component({
  selector: 'app-vehicles',
  templateUrl: './vehicles.html',
  styleUrl: './vehicles.css',
})
export class Vehicles {
  private readonly app = inject(ApplicationRef);

  protected readonly labels = VEHICLE_STATUS_LABELS;
  protected readonly statuses = Object.keys(VEHICLE_STATUS_LABELS) as VehicleStatus[];

  protected readonly vehicles = httpResource<Vehicle[]>(() => '/v1/vehiculos');
  protected readonly branches = httpResource<Branch[]>(() => '/v1/sucursales');

  protected readonly status = signal<VehicleStatus | ''>('');
  protected readonly branch = signal('');
  protected readonly search = signal('');
  protected readonly filtered = computed(
    () => this.status() !== '' || this.branch() !== '' || this.search().trim() !== '',
  );

  private readonly branchNames = computed(
    () => new Map(this.branchList().map((branch) => [branch.id, branch.name])),
  );
  protected readonly branchList = computed(() =>
    this.branches.hasValue() ? this.branches.value() : [],
  );

  /** Vehículos que cumplen la búsqueda y la sucursal, sin mirar todavía el estado. */
  private readonly matching = computed(() => {
    if (!this.vehicles.hasValue()) return [];
    const words = fold(this.search()).split(/\s+/).filter(Boolean);
    return this.vehicles.value().filter((vehicle) => {
      if (this.branch() && vehicle.branch_id !== this.branch()) return false;
      const text = fold(`${vehicle.plate} ${vehicle.brand} ${vehicle.model} ${vehicle.year}`);
      return words.every((word) => text.includes(word));
    });
  });

  protected readonly counts = computed(() => {
    const counts: Record<VehicleStatus, number> = {
      AVAILABLE: 0,
      IN_SERVICE: 0,
      IN_MAINTENANCE: 0,
      OUT_OF_SERVICE: 0,
    };
    for (const vehicle of this.matching()) counts[vehicle.status]++;
    return counts;
  });
  protected readonly total = computed(() => this.matching().length);

  protected readonly rows = computed(() =>
    this.matching()
      .filter((vehicle) => !this.status() || vehicle.status === this.status())
      .sort((a, b) => a.plate.localeCompare(b.plate, 'es', { numeric: true })),
  );

  protected readonly error = computed(() => {
    const error = this.vehicles.error();
    return error ? errorMessage(error) : '';
  });

  protected branchName(vehicle: Vehicle): string {
    return (vehicle.branch_id && this.branchNames().get(vehicle.branch_id)) || 'Sin datos';
  }

  /** Volver a pulsar el estado elegido muestra otra vez todos. */
  protected pickStatus(status: VehicleStatus | ''): void {
    this.animate(() => this.status.set(this.status() === status ? '' : status));
  }

  protected pickBranch(id: string): void {
    this.animate(() => this.branch.set(id));
  }

  protected clear(): void {
    this.animate(() => {
      this.status.set('');
      this.branch.set('');
      this.search.set('');
    });
  }

  protected reload(): void {
    this.vehicles.reload();
    this.branches.reload();
  }

  protected transitionName(vehicle: Vehicle): string | null {
    const count = this.vehicles.hasValue() ? this.vehicles.value().length : 0;
    return count <= MAX_ANIMATED_ROWS ? vehicle.id : null;
  }

  /** Las filas se deslizan a su nuevo lugar en vez de saltar. */
  private animate(change: () => void): void {
    const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (!document.startViewTransition || still) return change();
    document.startViewTransition(() => {
      change();
      this.app.tick();
    });
  }
}
