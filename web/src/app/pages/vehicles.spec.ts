import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Subject } from 'rxjs';

import { Fleet } from '../core/fleet';
import { Realtime } from '../core/realtime';
import { Workspace } from '../core/workspace';
import { Vehicles } from './vehicles';

const vehicle = (plate: string, model: string, branch_id: string | null, status: string) => ({
  id: `veh-${plate}`,
  plate,
  brand: 'Kia',
  model,
  year: 2023,
  branch_id,
  status,
  version: 1,
});

describe('Vehicles', () => {
  let fixture: ComponentFixture<Vehicles>;
  let backend: HttpTestingController;
  let page: HTMLElement;

  const plates = () => [...page.querySelectorAll('tbody th')].map((cell) => cell.textContent);
  const button = (text: string) =>
    [...page.querySelectorAll('button')].find((item) => item.textContent?.includes(text))!;

  beforeEach(() => {
    const realtime = {
      live: signal(true),
      changes: new Subject(),
      resync: new Subject(),
      start: () => undefined,
    };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([]),
        { provide: Realtime, useValue: realtime },
        Fleet,
        Workspace,
      ],
    });
    fixture = TestBed.createComponent(Vehicles);
    backend = TestBed.inject(HttpTestingController);
    page = fixture.nativeElement;
    fixture.detectChanges();
  });

  async function load(): Promise<void> {
    backend
      .expectOne('/v1/vehiculos')
      .flush([
        vehicle('PCD-20', 'Río', 'suc-1', 'AVAILABLE'),
        vehicle('ABC-10', 'Sportage', 'suc-2', 'IN_SERVICE'),
        vehicle('PCD-3', 'Sportage', null, 'AVAILABLE'),
      ]);
    await fixture.whenStable();
  }

  async function loadBranches(): Promise<void> {
    backend.expectOne('/v1/sucursales').flush([
      { id: 'suc-1', name: 'Quito Norte', is_active: true },
      { id: 'suc-2', name: 'Cuenca', is_active: false },
    ]);
    // whenStable espera a todas las lecturas, también las que esta prueba no usa.
    backend.expectOne('/v1/usuarios/yo').flush({ id: 'usr-1', role: 'OPERATOR' });
    backend.expectOne('/v1/organizaciones/mia').flush({ id: 'org-1', type: 'RENTAL' });
    backend.expectOne('/v1/vinculos').flush([]);
    await fixture.whenStable();
  }

  it('ordena por placa y muestra el nombre de la sucursal', async () => {
    await loadBranches();
    await load();
    expect(plates()).toEqual(['ABC-10', 'PCD-3', 'PCD-20']);
    const rows = [...page.querySelectorAll('tbody tr')].map((row) => row.textContent);
    expect(rows[0]).toContain('Cuenca');
    expect(rows[0]).toContain('En lavado');
    expect(rows[1]).toContain('Sin datos');
  });

  it('combina estado, sucursal y búsqueda sin tildes', async () => {
    await loadBranches();
    await load();
    button('Disponible').click();
    await fixture.whenStable();
    expect(plates()).toEqual(['PCD-3', 'PCD-20']);

    const search = page.querySelector<HTMLInputElement>('#search')!;
    search.value = 'kia rio';
    search.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(plates()).toEqual(['PCD-20']);

    const branch = page.querySelector<HTMLSelectElement>('#branch')!;
    branch.value = 'suc-2';
    branch.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    expect(page.textContent).toContain('Ningún vehículo coincide');

    button('Quitar filtros').click();
    await fixture.whenStable();
    expect(plates()).toHaveLength(3);
    expect(search.value).toBe('');
    expect(branch.value).toBe('');
  });

  it('explica el fallo y permite reintentar', async () => {
    await loadBranches();
    backend
      .expectOne('/v1/vehiculos')
      .flush(
        { detail: 'El servicio de vehículos no está disponible.' },
        { status: 503, statusText: 'Service Unavailable' },
      );
    await fixture.whenStable();
    expect(page.querySelector('[role=alert]')?.textContent).toContain(
      'El servicio de vehículos no está disponible.',
    );

    button('Reintentar').click();
    await load();
    expect(plates()).toHaveLength(3);
    expect(page.querySelector('[role=alert]')).toBeNull();
  });
});
