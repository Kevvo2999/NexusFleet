import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';

import { Session } from './session';

const withToken = (request: HttpRequest<unknown>, token: string) =>
  request.clone({ setHeaders: { Authorization: `Bearer ${token}` } });

/** Añade el access token y, si caducó, lo renueva y repite la petición una vez. */
export const authInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith('/v1/') || request.url.startsWith('/v1/auth/')) return next(request);

  const session = inject(Session);
  const renewAndSend = () =>
    session.refresh().pipe(switchMap((token) => next(withToken(request, token))));

  const token = session.accessToken;
  if (!token) return renewAndSend();

  return next(withToken(request, token)).pipe(
    catchError((error: HttpErrorResponse) =>
      error.status === 401 ? renewAndSend() : throwError(() => error),
    ),
  );
};
