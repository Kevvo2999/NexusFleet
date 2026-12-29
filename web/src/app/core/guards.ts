import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { Session } from './session';

export const requireSession: CanActivateFn = () =>
  inject(Session).active() || inject(Router).createUrlTree(['/ingresar']);

export const requireNoSession: CanActivateFn = () =>
  !inject(Session).active() || inject(Router).createUrlTree(['/']);
