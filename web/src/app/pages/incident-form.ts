import { HttpClient } from '@angular/common/http';
import { Component, computed, effect, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { LucideArrowLeft } from '@lucide/angular';
import { Router, RouterLink } from '@angular/router';

import { errorMessage } from '../core/errors';
import { Fleet } from '../core/fleet';
import { newKey } from '../core/ids';
import {
  INCIDENT_TYPE_LABELS,
  Incident,
  IncidentType,
  SEVERITY_LABELS,
  Severity,
} from '../core/models';
import { FieldError } from '../ui/field-error';

/**
 * La empresa dueña reporta sobre cualquiera de sus vehículos. El lavadero o el
 * taller, solo desde una orden que atiende.
 */
@Component({
  selector: 'app-incident-form',
  imports: [FieldError, LucideArrowLeft, ReactiveFormsModule, RouterLink],
  templateUrl: './incident-form.html',
})
export class IncidentForm {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly fleet = inject(Fleet);

  /** Vehículo u orden desde los que se abrió, en la URL. */
  readonly vehiculo = input<string>();
  readonly orden = input<string>();

  protected readonly types = INCIDENT_TYPE_LABELS;
  protected readonly typeList = Object.keys(INCIDENT_TYPE_LABELS) as IncidentType[];
  protected readonly severities = SEVERITY_LABELS;
  protected readonly severityList = Object.keys(SEVERITY_LABELS) as Severity[];

  protected readonly order = computed(() => this.fleet.orders.get(this.orden() ?? ''));
  protected readonly vehicles = computed(() =>
    this.fleet.vehicles
      .all()
      .sort((a, b) => a.plate.localeCompare(b.plate, 'es', { numeric: true })),
  );

  protected readonly form = inject(NonNullableFormBuilder).group({
    vehicle_id: ['', Validators.required],
    type: ['DAMAGE' as IncidentType],
    severity: ['MEDIUM' as Severity],
    title: ['', [Validators.required, Validators.pattern(/\S.*\S.*\S/), Validators.maxLength(120)]],
    description: ['', [Validators.required, Validators.pattern(/\S/), Validators.maxLength(2000)]],
  });
  protected readonly sending = signal(false);
  protected readonly error = signal('');

  /** Reintentar el mismo reporte no lo duplica. Si cambian los datos, es otro. */
  private key = newKey();

  constructor() {
    const { vehicle_id } = this.form.controls;
    effect(() => {
      const chosen = this.order()?.vehicle_id ?? this.vehiculo();
      const known = this.order() || this.vehicles().some((vehicle) => vehicle.id === chosen);
      if (chosen && known && !vehicle_id.value) vehicle_id.setValue(chosen);
    });
    this.form.valueChanges.subscribe(() => (this.key = newKey()));
  }

  protected submit(): void {
    if (this.form.invalid || this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    this.http
      .post<Incident>(
        '/v1/incidentes',
        { ...this.form.getRawValue(), order_id: this.order()?.id ?? null },
        { headers: { 'Idempotency-Key': this.key } },
      )
      .subscribe({
        next: (incident) => {
          this.fleet.incidents.merge([incident]);
          void this.router.navigate(['/incidentes', incident.id]);
        },
        error: (error: unknown) => {
          this.error.set(errorMessage(error));
          this.sending.set(false);
        },
      });
  }
}
