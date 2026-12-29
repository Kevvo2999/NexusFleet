import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, shareReplay, tap, throwError } from 'rxjs';

interface Tokens {
  access_token: string;
  refresh_token?: string;
}

const STORAGE_KEY = 'nexus.refresh';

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
  private refreshing: Observable<string> | null = null;

  readonly active = computed(() => this.refreshToken() !== null);

  get accessToken(): string | null {
    return this.access;
  }

  login(email: string, password: string): Observable<void> {
    return this.http.post<Tokens>('/v1/auth/login', { email, password }).pipe(
      tap((tokens) => {
        this.access = tokens.access_token;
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
        map((tokens) => (this.access = tokens.access_token)),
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

  logout(expired = false): void {
    this.access = null;
    this.store(null);
    void this.router.navigate(['/ingresar'], { queryParams: expired ? { expirada: 1 } : {} });
  }

  private store(refreshToken: string | null): void {
    if (refreshToken) sessionStorage.setItem(STORAGE_KEY, refreshToken);
    else sessionStorage.removeItem(STORAGE_KEY);
    this.refreshToken.set(refreshToken);
  }
}
