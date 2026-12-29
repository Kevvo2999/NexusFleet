import { HttpClient } from '@angular/common/http';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { LucideArrowLeft } from '@lucide/angular';
import { Router, RouterLink } from '@angular/router';

import { errorMessage } from '../core/errors';
import { Fleet } from '../core/fleet';
import { Vehicle } from '../core/models';
import { Workspace } from '../core/workspace';
import { FieldError } from '../ui/field-error';

/** Registra un vehículo o, si la ruta trae su identificador, edita sus datos. */
@Component({
  selector: 'app-vehicle-form',
  imports: [FieldError, LucideArrowLeft, ReactiveFormsModule, RouterLink],
  templateUrl: './vehicle-form.html',
})
export class VehicleForm {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  readonly id = input<string>();
  protected readonly vehicle = computed(() => {
    const id = this.id();
    return id ? this.fleet.vehicles.get(id) : undefined;
  });
  protected readonly back = computed(() =>
    this.id() ? ['/vehiculos', this.id()] : ['/vehiculos'],
  );

  /** Una sucursal de baja solo aparece si el vehículo ya estaba en ella. */
  protected readonly branches = computed(() =>
    this.workspace
      .branches()
      .filter((branch) => branch.is_active || branch.id === this.vehicle()?.branch_id),
  );

  protected readonly form = inject(NonNullableFormBuilder).group({
    plate: ['', [Validators.required, Validators.maxLength(32)]],
    brand: ['', [Validators.required, Validators.maxLength(80)]],
    model: ['', [Validators.required, Validators.maxLength(80)]],
    year: [
      new Date().getFullYear(),
      [Validators.required, Validators.min(1886), Validators.max(2100)],
    ],
    branch_id: ['', Validators.required],
  });
  protected readonly sending = signal(false);
  protected readonly error = signal('');

  constructor() {
    // Se copia una sola vez: un cambio en vivo no debe borrar lo que se está escribiendo.
    let filled = false;
    effect(() => {
      const vehicle = this.vehicle();
      if (!vehicle || filled) return;
      filled = true;
      const { plate, brand, model, year, branch_id } = vehicle;
      untracked(() =>
        this.form.setValue({ plate, brand, model, year, branch_id: branch_id ?? '' }),
      );
    });
  }

  protected submit(): void {
    if (this.form.invalid || this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    const id = this.id();
    const body = this.form.getRawValue();
    const request = id
      ? this.http.patch<Vehicle>(`/v1/vehiculos/${id}`, body)
      : this.http.post<Vehicle>('/v1/vehiculos', body);
    request.subscribe({
      next: (vehicle) => {
        this.fleet.vehicles.merge([vehicle]);
        void this.router.navigate(['/vehiculos', vehicle.id]);
      },
      error: (error: unknown) => {
        this.error.set(errorMessage(error));
        this.sending.set(false);
      },
    });
  }
}
