import { NgTemplateOutlet } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Observable } from 'rxjs';

import { errorMessage } from '../core/errors';
import {
  Branch,
  ORGANIZATION_TYPE_LABELS,
  ROLE_LABELS,
  User,
  UserRole,
  Worker,
} from '../core/models';
import { Workspace } from '../core/workspace';
import { FieldError } from '../ui/field-error';

type Section = 'users' | 'workers' | 'branches' | 'links';

const ORGANIZATION_ID = /^\s*org-[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\s*$/;

/** Usuarios, sucursales y vínculos. Un supervisor consulta y un administrador cambia. */
@Component({
  selector: 'app-admin',
  imports: [FieldError, NgTemplateOutlet, ReactiveFormsModule],
  templateUrl: './admin.html',
  styleUrl: './admin.css',
})
export class Admin {
  private readonly http = inject(HttpClient);
  private readonly forms = inject(NonNullableFormBuilder);
  protected readonly workspace = inject(Workspace);

  protected readonly roles = ROLE_LABELS;
  protected readonly roleList = Object.keys(ROLE_LABELS) as UserRole[];
  protected readonly organizationTypes = ORGANIZATION_TYPE_LABELS;

  protected readonly busy = signal(false);
  /** Resultado de la última acción, junto a la sección que la hizo. */
  protected readonly notice = signal<{ section: Section; text: string; failed: boolean } | null>(
    null,
  );
  protected readonly copied = signal(false);

  protected readonly userForm = this.forms.group({
    full_name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(160)]],
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8), Validators.maxLength(128)]],
    role: ['OPERATOR' as UserRole],
  });
  protected readonly workerForm = this.forms.group({
    full_name: ['', [Validators.required, Validators.pattern(/\S.*\S/), Validators.maxLength(120)]],
  });
  protected readonly branchForm = this.forms.group({
    name: ['', [Validators.required, Validators.pattern(/\S/), Validators.maxLength(120)]],
  });
  protected readonly linkForm = this.forms.group({
    provider_org_id: ['', [Validators.required, Validators.pattern(ORGANIZATION_ID)]],
  });

  protected readonly partners = computed(() => {
    const own = this.workspace.organization()?.id;
    return this.workspace.links().map((link) => {
      const asked = link.requester_org_id === own;
      const id = asked ? link.provider_org_id : link.requester_org_id;
      const partner = this.workspace.partners().find((item) => item.id === id);
      return {
        id: link.id,
        name: partner?.name ?? 'Empresa no disponible',
        type: partner ? ORGANIZATION_TYPE_LABELS[partner.type] : '',
        relation: asked ? 'Le pides servicios' : 'Te pide servicios',
      };
    });
  });

  protected addUser(): void {
    if (this.userForm.invalid) return;
    const user = this.userForm.getRawValue();
    this.run(
      'users',
      this.http.post('/v1/usuarios', user),
      `${user.full_name} ya puede ingresar.`,
      () => {
        this.userForm.reset();
        this.workspace.usersResource.reload();
      },
    );
  }

  protected changeUser(user: User, changes: Partial<Pick<User, 'role' | 'is_active'>>): void {
    this.run(
      'users',
      this.http.patch(`/v1/usuarios/${user.id}`, changes),
      `${user.full_name}: cambio guardado.`,
      () => this.workspace.usersResource.reload(),
      // El selector vuelve a mostrar el rol que de verdad tiene.
      () => this.workspace.usersResource.reload(),
    );
  }

  protected addWorker(): void {
    if (this.workerForm.invalid) return;
    this.run(
      'workers',
      this.http.post('/v1/trabajadores', this.workerForm.getRawValue()),
      'Trabajador agregado.',
      () => {
        this.workerForm.reset();
        this.workspace.workersResource.reload();
      },
    );
  }

  protected changeWorker(
    worker: Worker,
    changes: Partial<Pick<Worker, 'full_name' | 'is_active'>>,
  ): void {
    this.run(
      'workers',
      this.http.patch(`/v1/trabajadores/${worker.id}`, changes),
      'Trabajador actualizado.',
      () => {
        this.renaming.set('');
        this.workspace.workersResource.reload();
      },
    );
  }

  protected addBranch(): void {
    if (this.branchForm.invalid) return;
    const { name } = this.branchForm.getRawValue();
    this.run('branches', this.http.post('/v1/sucursales', { name }), 'Sucursal creada.', () => {
      this.branchForm.reset();
      this.workspace.branchesResource.reload();
    });
  }

  protected changeBranch(
    branch: Branch,
    changes: Partial<Pick<Branch, 'name' | 'is_active'>>,
  ): void {
    this.run(
      'branches',
      this.http.patch(`/v1/sucursales/${branch.id}`, changes),
      'Sucursal actualizada.',
      () => {
        this.renaming.set('');
        this.workspace.branchesResource.reload();
      },
    );
  }
  /** Sucursal o trabajador cuyo nombre se está editando. */
  protected readonly renaming = signal('');

  protected addLink(): void {
    if (this.linkForm.invalid) return;
    const body = { provider_org_id: this.linkForm.getRawValue().provider_org_id.trim() };
    this.run('links', this.http.post('/v1/vinculos', body), 'Empresa vinculada.', () => {
      this.linkForm.reset();
      this.workspace.linksResource.reload();
    });
  }

  protected async copyId(id: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(id);
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 2000);
    } catch {
      this.fail('links', 'No se pudo copiar. Selecciona el identificador y cópialo a mano.');
    }
  }

  private fail(section: Section, text: string): void {
    this.notice.set({ section, text, failed: true });
  }

  private run(
    section: Section,
    request: Observable<unknown>,
    success: string,
    done: () => void,
    undo?: () => void,
  ): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.notice.set(null);
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.notice.set({ section, text: success, failed: false });
        done();
      },
      error: (error: unknown) => {
        this.busy.set(false);
        this.fail(section, errorMessage(error));
        undo?.();
      },
    });
  }
}
