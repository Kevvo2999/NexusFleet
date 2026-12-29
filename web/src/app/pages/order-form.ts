import { HttpClient } from '@angular/common/http';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { LucideArrowLeft } from '@lucide/angular';
import { Router, RouterLink } from '@angular/router';

import { errorMessage } from '../core/errors';
import { Fleet } from '../core/fleet';
import {
  Order,
  OrderType,
  OrganizationType,
  VEHICLE_STATUS_LABELS,
  isActiveOrder,
} from '../core/models';
import { Workspace } from '../core/workspace';
import { FieldError } from '../ui/field-error';

const PROVIDER_TYPE: Record<OrderType, OrganizationType> = {
  WASH: 'WASH_CENTER',
  MAINTENANCE: 'WORKSHOP',
};

@Component({
  selector: 'app-order-form',
  imports: [FieldError, LucideArrowLeft, ReactiveFormsModule, RouterLink],
  templateUrl: './order-form.html',
})
export class OrderForm {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  /** Vehículo elegido desde su ficha, en la URL. */
  readonly vehiculo = input<string>();

  protected readonly statuses = VEHICLE_STATUS_LABELS;
  protected readonly form = inject(NonNullableFormBuilder).group({
    vehicle_id: ['', Validators.required],
    type: ['WASH' as OrderType, Validators.required],
    provider_org_id: ['', Validators.required],
    notes: ['', Validators.maxLength(2000)],
  });
  private readonly type = toSignal(this.form.controls.type.valueChanges, {
    initialValue: this.form.controls.type.value,
  });

  /** Un vehículo solo admite una orden en curso. */
  protected readonly vehicles = computed(() => {
    const busy = new Set(
      this.fleet.orders
        .all()
        .filter(isActiveOrder)
        .map((order) => order.vehicle_id),
    );
    return this.fleet.vehicles
      .all()
      .filter((vehicle) => !busy.has(vehicle.id))
      .sort((a, b) => a.plate.localeCompare(b.plate, 'es', { numeric: true }));
  });
  protected readonly providers = computed(() =>
    this.workspace.providers().filter((provider) => provider.type === PROVIDER_TYPE[this.type()]),
  );
  protected readonly kind = computed(() =>
    this.type() === 'WASH' ? 'centro de lavado' : 'taller',
  );

  protected readonly sending = signal(false);
  protected readonly error = signal('');

  constructor() {
    const { vehicle_id, provider_org_id } = this.form.controls;
    effect(() => {
      const chosen = this.vehiculo();
      const available = this.vehicles().some((vehicle) => vehicle.id === chosen);
      if (chosen && available && !vehicle_id.value) vehicle_id.setValue(chosen);
    });
    effect(() => {
      const providers = this.providers();
      if (providers.some((provider) => provider.id === provider_org_id.value)) return;
      provider_org_id.setValue(providers.length === 1 ? providers[0].id : '');
    });
  }

  protected submit(): void {
    if (this.form.invalid || this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    const { notes, ...order } = this.form.getRawValue();
    this.http.post<Order>('/v1/ordenes', { ...order, notes: notes.trim() || null }).subscribe({
      next: (created) => {
        this.fleet.orders.merge([created]);
        void this.router.navigate(['/ordenes', created.id]);
      },
      error: (error: unknown) => {
        this.error.set(errorMessage(error));
        this.sending.set(false);
      },
    });
  }
}
