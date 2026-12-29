import { HttpClient, httpResource } from '@angular/common/http';
import { Injectable, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { catchError, forkJoin, of } from 'rxjs';

import { Branch, Link, Organization, User, Worker } from './models';

/** Quién usa la web, su empresa y los nombres de lo que la rodea. */
@Injectable()
export class Workspace {
  private readonly http = inject(HttpClient);

  readonly userResource = httpResource<User>(() => '/v1/usuarios/yo');
  readonly organizationResource = httpResource<Organization>(() => '/v1/organizaciones/mia');
  readonly branchesResource = httpResource<Branch[]>(() => '/v1/sucursales', { defaultValue: [] });
  readonly linksResource = httpResource<Link[]>(() => '/v1/vinculos', { defaultValue: [] });

  readonly user = computed(() => value(this.userResource));
  readonly organization = computed(() => value(this.organizationResource));
  readonly branches = computed(() => value(this.branchesResource) ?? []);
  readonly links = computed(() => value(this.linksResource) ?? []);

  readonly isAdmin = computed(() => this.user()?.role === 'ADMIN');
  readonly isManager = computed(() => this.isAdmin() || this.user()?.role === 'SUPERVISOR');
  /** Empresa con flota propia. Los lavaderos y talleres atienden vehículos ajenos. */
  readonly ownsFleet = computed(() => {
    const type = this.organization()?.type;
    return type === 'RENTAL' || type === 'FLEET_OPERATOR';
  });

  /** Empresas vinculadas, en los dos sentidos. */
  readonly partnersResource = rxResource({
    params: () => {
      const own = this.organization()?.id;
      if (!own || this.links().length === 0) return undefined;
      return this.links().map((link) =>
        link.requester_org_id === own ? link.provider_org_id : link.requester_org_id,
      );
    },
    stream: ({ params }) =>
      forkJoin(
        [...new Set(params)].map((id) =>
          this.http.get<Organization>(`/v1/organizaciones/${id}`).pipe(catchError(() => of(null))),
        ),
      ),
  });
  readonly partners = computed(() =>
    (value(this.partnersResource) ?? []).filter((partner) => partner !== null),
  );
  /** A quiénes puede pedirles servicios esta empresa. */
  readonly providers = computed(() => {
    const own = this.organization()?.id;
    const ids = new Set(
      this.links()
        .filter((link) => link.status === 'ACTIVE' && link.requester_org_id === own)
        .map((link) => link.provider_org_id),
    );
    return this.partners().filter((partner) => ids.has(partner.id));
  });

  // El backend solo deja listar los usuarios a administradores y supervisores.
  readonly usersResource = httpResource<User[]>(() =>
    this.isManager() ? '/v1/usuarios' : undefined,
  );
  readonly users = computed(() => value(this.usersResource) ?? []);

  readonly workersResource = httpResource<Worker[]>(() =>
    this.organization() && !this.ownsFleet() ? '/v1/trabajadores' : undefined,
  );
  readonly workers = computed(() => value(this.workersResource) ?? []);

  private readonly organizationNames = computed(() => {
    const own = this.organization();
    return names([...(own ? [own] : []), ...this.partners()], (item) => item.name);
  });
  private readonly branchNames = computed(() => names(this.branches(), (item) => item.name));
  private readonly userNames = computed(() => {
    const own = this.user();
    return names([...this.users(), ...(own ? [own] : [])], (item) => item.full_name);
  });

  organizationName(id: string): string {
    return this.organizationNames().get(id) ?? 'Otra empresa';
  }

  branchName(id: string | null): string {
    return (id && this.branchNames().get(id)) || 'Sin datos';
  }

  /** Nulo si es de otra empresa o si quien mira no puede ver los usuarios. */
  userName(id: string): string | null {
    return this.userNames().get(id) ?? null;
  }
}

function value<T>(resource: { hasValue(): boolean; value(): T }): T | undefined {
  return resource.hasValue() ? resource.value() : undefined;
}

function names<T extends { id: string }>(items: T[], name: (item: T) => string) {
  return new Map(items.map((item) => [item.id, name(item)]));
}
