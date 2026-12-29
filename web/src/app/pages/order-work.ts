import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, input, linkedSignal, signal, viewChild } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Observable } from 'rxjs';

import { dateTime } from '../core/clock';
import { errorMessage } from '../core/errors';
import { Fleet } from '../core/fleet';
import { newKey } from '../core/ids';
import { liveResource } from '../core/live-resource';
import { Order } from '../core/models';
import { WorkStep, workSteps } from '../core/work';
import { Workspace } from '../core/workspace';
import { SignaturePad } from '../ui/signature-pad';
import { FieldError } from '../ui/field-error';

interface Correction {
  version: number;
  reason: string;
  changes: Record<string, { from: unknown; to: unknown }>;
  corrected_by: string;
  corrected_at: string;
}

const FIELDS: Record<string, string> = {
  worker_name: 'Trabajador',
  service: 'Servicio',
  vehicle_color: 'Color',
  has_baby_seat: 'Silla para bebé',
};
const TEXT = [Validators.required, Validators.pattern(/\S/)];

/** Trabajo realizado, entrega con firma y correcciones de una orden. */
@Component({
  selector: 'app-order-work',
  imports: [FieldError, ReactiveFormsModule, RouterLink, SignaturePad],
  templateUrl: './order-work.html',
  styleUrl: './order-work.css',
})
export class OrderWork {
  private readonly http = inject(HttpClient);
  private readonly forms = inject(NonNullableFormBuilder);
  private readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  readonly order = input.required<Order>();

  protected readonly fields = FIELDS;
  protected readonly dateTime = dateTime;

  protected readonly steps = computed(() => {
    const user = this.workspace.user();
    const organization = this.workspace.organization();
    return user && organization ? workSteps(this.order(), organization.id, user.role) : [];
  });
  private readonly stepKey = computed(() => `${this.order().id} ${this.steps().join()}`);
  /** Formulario abierto. Se cierra si cambia lo que se puede hacer. */
  protected readonly open = linkedSignal<string, WorkStep | null>({
    source: this.stepKey,
    computation: () => null,
  });

  /** Los activos y, si ya no lo está, quien hizo este trabajo. */
  protected readonly workers = computed(() =>
    this.workspace
      .workers()
      .filter((worker) => worker.is_active || worker.id === this.order().worker_id),
  );
  protected readonly corrections = liveResource<Correction>(
    () => `/v1/ordenes/${this.order().id}/correcciones`,
    () => this.order().version,
  );

  protected readonly workForm = this.forms.group({
    worker_id: ['', Validators.required],
    service: ['', [...TEXT, Validators.maxLength(500)]],
    vehicle_color: ['', [...TEXT, Validators.maxLength(50)]],
    has_baby_seat: [false],
    reason: [''],
  });
  protected readonly deliveryForm = this.forms.group({
    signer_name: [
      '',
      [Validators.required, Validators.pattern(/\S.*\S/), Validators.maxLength(120)],
    ],
    signer_type: ['COMPANY_EMPLOYEE' as 'COMPANY_EMPLOYEE' | 'OWNER'],
  });
  private readonly pad = viewChild(SignaturePad);

  protected readonly sending = signal(false);
  protected readonly error = signal('');
  /** Repetir la misma corrección no la duplica. Si cambian los datos, es otra. */
  private key = newKey();

  constructor() {
    this.workForm.valueChanges.subscribe(() => (this.key = newKey()));
  }

  protected start(step: WorkStep): void {
    const order = this.order();
    this.error.set('');
    this.workForm.reset({
      worker_id: order.worker_id ?? '',
      service: order.service ?? '',
      vehicle_color: order.vehicle_color ?? '',
      has_baby_seat: order.has_baby_seat ?? false,
    });
    this.open.set(step);
  }

  protected saveWork(): void {
    const { reason, ...work } = this.workForm.getRawValue();
    if (this.workForm.invalid) return;
    const url = `/v1/ordenes/${this.order().id}`;
    if (this.open() !== 'correct') return this.send(this.http.put(`${url}/trabajo`, work));
    if (reason.trim().length < 5) {
      return this.error.set('Escribe el motivo de la corrección, con al menos 5 letras.');
    }
    this.send(
      this.http.post(
        `${url}/correcciones`,
        { ...work, reason },
        { headers: { 'Idempotency-Key': this.key } },
      ),
    );
  }

  protected deliver(): void {
    const pad = this.pad();
    if (this.deliveryForm.invalid || !pad) return;
    if (pad.empty()) return this.error.set('Falta la firma de quien recibe el vehículo.');
    this.send(
      this.http.post(`/v1/ordenes/${this.order().id}/entrega`, {
        ...this.deliveryForm.getRawValue(),
        signature_png: pad.image(),
      }),
    );
  }

  protected show(value: unknown): string {
    return typeof value === 'boolean' ? (value ? 'Sí' : 'No') : String(value ?? 'Sin datos');
  }

  protected changes(correction: Correction) {
    return Object.entries(correction.changes);
  }

  protected who(correction: Correction): string {
    return (
      this.workspace.userName(correction.corrected_by) ??
      this.workspace.organizationName(this.order().provider_org_id)
    );
  }

  private send(request: Observable<unknown>): void {
    if (this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    request.subscribe({
      next: () => {
        this.sending.set(false);
        this.open.set(null);
        this.fleet.orders
          .fetch(this.order().id)
          .subscribe({ error: () => this.fleet.orders.load() });
      },
      error: (error: unknown) => {
        this.sending.set(false);
        this.error.set(errorMessage(error));
      },
    });
  }
}
