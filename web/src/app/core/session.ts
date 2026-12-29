import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, tap, throwError } from 'rxjs';

interface Tokens {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
}

const STORAGE_KEY = 'nexus.refresh';
/** Margen para no usar un token que caduca en el camino. */
const EXPIRY_MARGIN_MS = 30_000;

/**
 * Sesión del usuario. El access token vive solo en memoria. El refresh token se
 * guarda en sessionStorage: sobrevive a recargar la página, no a cerrar la pestaña.
 */
@Injectable({ providedIn: 'root' })
export class Session {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);

  private readonly refreshToken = signal(sessionStorage.getItem(STORAGE_KEY));
  private access: string | null = null;
  private expiresAt = 0;
  private refreshing: Observable<string> | null = null;

  readonly active = computed(() => this.refreshToken() !== null);

  get accessToken(): string | null {
    return this.access;
  }

  login(email: string, password: string): Observable<void> {
    return this.start('login', { email, password });
  }

  /** Cambia el ID token de Firebase por una sesión propia. */
  loginWithFirebase(idToken: string): Observable<void> {
    return this.start('firebase', { id_token: idToken });
  }

  private start(method: string, credentials: object): Observable<void> {
    return this.http.post<Tokens>(`/v1/auth/${method}`, credentials).pipe(
      tap((tokens) => {
        this.setAccess(tokens);
        this.store(tokens.refresh_token ?? null);
      }),
      map(() => undefined),
    );
  }

  /** Renueva el access token. Las peticiones simultáneas comparten la misma renovación. */
  refresh(): Observable<string> {
    this.refreshing ??= this.http
      .post<Tokens>('/v1/auth/refresh', { refresh_token: this.refreshToken() })
      .pipe(
        map((tokens) => this.setAccess(tokens)),
        catchError((error: HttpErrorResponse) => {
          // Solo se cierra la sesión si el servidor la rechaza, no si está caído.
          if (error.status === 401 || error.status === 422) this.logout(true);
          return throwError(() => error);
        }),
        finalize(() => (this.refreshing = null)),
        shareReplay(1),
      );
    return this.refreshing;
  }

  /** Un access token vigente. El WebSocket no puede repetir la conexión como una petición. */
  freshToken(): Observable<string> {
    return this.access && Date.now() < this.expiresAt ? of(this.access) : this.refresh();
  }

  logout(expired = false): void {
    this.access = null;
    this.store(null);
    void this.router.navigate(['/ingresar'], { queryParams: expired ? { expirada: 1 } : {} });
  }

  private setAccess(tokens: Tokens): string {
    this.access = tokens.access_token;
    this.expiresAt = Date.now() + tokens.expires_in * 1000 - EXPIRY_MARGIN_MS;
    return this.access;
  }

  private store(refreshToken: string | null): void {
    if (refreshToken) sessionStorage.setItem(STORAGE_KEY, refreshToken);
    else sessionStorage.removeItem(STORAGE_KEY);
    this.refreshToken.set(refreshToken);
  }
}
