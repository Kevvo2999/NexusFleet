import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';

import { Notices } from './notices';
import { Realtime } from './realtime';

describe('Notices', () => {
  let notices: Notices;
  let backend: HttpTestingController;
  const page = (ids: string[], next_before: string | null = null) => ({
    notifications: ids.map((id) => ({ id, read: false })),
    unread: ids.length,
    next_before,
  });
  const ids = () => notices.items().map((item) => item.id);

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        Notices,
        { provide: Realtime, useValue: { changes: new Subject(), resync: new Subject() } },
      ],
    });
    notices = TestBed.inject(Notices);
    backend = TestBed.inject(HttpTestingController);
    backend.expectOne('/v1/notificaciones').flush(page(['n4', 'n3'], 'n3'));
  });

  it('al llegar uno nuevo conserva los antiguos ya cargados y su cursor', () => {
    notices.loadOlder();
    backend.expectOne('/v1/notificaciones?before=n3').flush(page(['n2', 'n1'], 'n1'));
    notices.load();
    backend.expectOne('/v1/notificaciones').flush(page(['n5', 'n4'], 'n4'));
    expect(ids()).toEqual(['n5', 'n4', 'n3', 'n2', 'n1']);
    expect(notices.older()).toBe('n1');
  });

  it('empieza de nuevo si llegaron tantos que queda un hueco', () => {
    notices.load();
    backend.expectOne('/v1/notificaciones').flush(page(['n9', 'n8'], 'n8'));
    expect(ids()).toEqual(['n9', 'n8']);
    expect(notices.older()).toBe('n8');
  });

  it('descuenta del total al marcar uno como leído', () => {
    notices.markRead(notices.items()[0]);
    backend.expectOne('/v1/notificaciones/n4/leida').flush(null);
    expect(notices.unread()).toBe(1);
    expect(notices.items()[0].read).toBe(true);
  });
});
