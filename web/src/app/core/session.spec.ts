import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';

import { authInterceptor } from './auth.interceptor';
import { Session } from './session';

describe('Session y authInterceptor', () => {
  const navigate = vi.fn();
  let http: HttpClient;
  let backend: HttpTestingController;
  let session: Session;

  function start(refreshToken?: string): void {
    sessionStorage.clear();
    navigate.mockReset();
    if (refreshToken) sessionStorage.setItem('nexus.refresh', refreshToken);
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
        { provide: Router, useValue: { navigate } },
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
    session = TestBed.inject(Session);
  }

  function login(): void {
    session.login('a@b.ec', 'clave').subscribe();
    backend
      .expectOne('/v1/auth/login')
      .flush({ access_token: 'acceso-1', refresh_token: 'renovar-1', expires_in: 900 });
  }

  const unauthorized = { status: 401, statusText: 'Unauthorized' };

  afterEach(() => backend.verify());

  it('guarda la sesión y envía el token', () => {
    start();
    expect(session.active()).toBe(false);
    login();
    expect(session.active()).toBe(true);

    http.get('/v1/vehiculos').subscribe();
    const request = backend.expectOne('/v1/vehiculos');
    expect(request.request.headers.get('Authorization')).toBe('Bearer acceso-1');
    request.flush([]);
  });

  it('al recargar la página renueva una sola vez para varias peticiones', () => {
    start('renovar-1');
    http.get('/v1/vehiculos').subscribe();
    http.get('/v1/sucursales').subscribe();

    const refresh = backend.expectOne('/v1/auth/refresh');
    expect(refresh.request.body).toEqual({ refresh_token: 'renovar-1' });
    refresh.flush({ access_token: 'acceso-2', expires_in: 900 });

    for (const url of ['/v1/vehiculos', '/v1/sucursales']) {
      const request = backend.expectOne(url);
      expect(request.request.headers.get('Authorization')).toBe('Bearer acceso-2');
      request.flush([]);
    }
  });

  it('si el token caducó lo renueva y repite la petición', () => {
    start();
    login();
    let result: unknown;
    http.get('/v1/vehiculos').subscribe((value) => (result = value));
    backend.expectOne('/v1/vehiculos').flush({}, unauthorized);
    backend.expectOne('/v1/auth/refresh').flush({ access_token: 'acceso-2', expires_in: 900 });
    backend.expectOne('/v1/vehiculos').flush(['ok']);
    expect(result).toEqual(['ok']);
  });

  it('cierra la sesión si el servidor rechaza la renovación', () => {
    start('vencido');
    http.get('/v1/vehiculos').subscribe({ error: () => undefined });
    backend.expectOne('/v1/auth/refresh').flush({}, unauthorized);
    expect(session.active()).toBe(false);
    expect(navigate).toHaveBeenCalledWith(['/ingresar'], { queryParams: { expirada: 1 } });
  });

  it('conserva la sesión si el servidor está caído', () => {
    start('renovar-1');
    http.get('/v1/vehiculos').subscribe({ error: () => undefined });
    backend
      .expectOne('/v1/auth/refresh')
      .flush({}, { status: 503, statusText: 'Service Unavailable' });
    expect(session.active()).toBe(true);
    expect(navigate).not.toHaveBeenCalled();
  });

  it('para el canal en vivo renueva el token solo si está por caducar', () => {
    vi.useFakeTimers();
    start();
    login();
    const tokens: string[] = [];
    session.freshToken().subscribe((token) => tokens.push(token));
    vi.advanceTimersByTime(890_000);
    session.freshToken().subscribe((token) => tokens.push(token));
    backend.expectOne('/v1/auth/refresh').flush({ access_token: 'acceso-2', expires_in: 900 });
    expect(tokens).toEqual(['acceso-1', 'acceso-2']);
    vi.useRealTimers();
  });
});
