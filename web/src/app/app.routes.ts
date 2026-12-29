import { Routes } from '@angular/router';

import { requireNoSession, requireSession } from './core/guards';

export const routes: Routes = [
  {
    path: 'ingresar',
    title: 'Iniciar sesión · NEXUS FLEET',
    canActivate: [requireNoSession],
    loadComponent: () => import('./pages/login').then((m) => m.Login),
  },
  {
    path: '',
    canActivate: [requireSession],
    loadComponent: () => import('./pages/shell').then((m) => m.Shell),
    children: [
      {
        path: 'vehiculos',
        title: 'Vehículos · NEXUS FLEET',
        loadComponent: () => import('./pages/vehicles').then((m) => m.Vehicles),
      },
      { path: '', pathMatch: 'full', redirectTo: 'vehiculos' },
    ],
  },
  { path: '**', redirectTo: '' },
];
