import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';

import { Fleet } from './fleet';
import { DomainEvent, Realtime } from './realtime';

describe('Fleet', () => {
  let fleet: Fleet;
  let backend: HttpTestingController;
  let changes: Subject<DomainEvent>;

  const vehicle = (version: number, status: string) => ({ id: 'veh-1', version, status });
  const event = (version: number, status: string) =>
    ({
      id: `evt-${version}`,
      type: 'vehiculo.estado-cambiado',
      entity: 'vehiculo',
      entity_id: 'veh-1',
      version,
      time: `2027-01-01T00:00:0${version}Z`,
      data: { to_status: status },
    }) as DomainEvent;
  const current = () => fleet.vehicles.get('veh-1');

  beforeEach(() => {
    changes = new Subject();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: Realtime,
          useValue: { live: signal(true), changes, resync: new Subject(), start: () => undefined },
        },
        Fleet,
      ],
    });
    fleet = TestBed.inject(Fleet);
    backend = TestBed.inject(HttpTestingController);
    backend.expectOne('/v1/vehiculos').flush([vehicle(1, 'AVAILABLE')]);
  });

  it('muestra el cambio aunque el servicio de vehículos esté caído', () => {
    changes.next(event(2, 'IN_SERVICE'));
    expect(current()?.status).toBe('IN_SERVICE');
    backend
      .expectOne('/v1/vehiculos/veh-1')
      .flush({}, { status: 503, statusText: 'Service Unavailable' });
    expect(current()?.status).toBe('IN_SERVICE');
  });

  it('una respuesta o un evento atrasado no hace retroceder el estado', () => {
    changes.next(event(2, 'IN_SERVICE'));
    const slow = backend.expectOne('/v1/vehiculos/veh-1');
    changes.next(event(3, 'AVAILABLE'));
    backend.expectOne('/v1/vehiculos/veh-1').flush(vehicle(3, 'AVAILABLE'));
    slow.flush(vehicle(2, 'IN_SERVICE'));
    expect(current()?.version).toBe(3);

    changes.next(event(2, 'IN_SERVICE'));
    expect(current()?.status).toBe('AVAILABLE');
    expect(fleet.activity().map((item) => item.id)).toEqual(['evt-3', 'evt-2']);
  });
});
