import { Routes } from '@angular/router';

import { requireNoSession, requireSession } from './core/guards';

export const routes: Routes = [
  {
    path: 'ingresar',
    title: 'NEXUS FLEET · Flota, lavadero y taller',
    canActivate: [requireNoSession],
    loadComponent: () => import('./pages/landing').then((m) => m.Landing),
  },
  {
    path: '',
    canActivate: [requireSession],
    loadComponent: () => import('./pages/shell').then((m) => m.Shell),
    children: [
      {
        path: 'tablero',
        title: 'Tablero · NEXUS FLEET',
        loadComponent: () => import('./pages/board').then((m) => m.Board),
      },
      {
        path: 'vehiculos',
        title: 'Vehículos · NEXUS FLEET',
        loadComponent: () => import('./pages/vehicles').then((m) => m.Vehicles),
      },
      {
        path: 'vehiculos/nuevo',
        title: 'Registrar vehículo · NEXUS FLEET',
        loadComponent: () => import('./pages/vehicle-form').then((m) => m.VehicleForm),
      },
      {
        path: 'vehiculos/:id',
        title: 'Vehículo · NEXUS FLEET',
        loadComponent: () => import('./pages/vehicle-detail').then((m) => m.VehicleDetail),
      },
      {
        path: 'vehiculos/:id/editar',
        title: 'Editar vehículo · NEXUS FLEET',
        loadComponent: () => import('./pages/vehicle-form').then((m) => m.VehicleForm),
      },
      {
        path: 'ordenes',
        title: 'Órdenes · NEXUS FLEET',
        loadComponent: () => import('./pages/orders').then((m) => m.Orders),
      },
      {
        path: 'ordenes/nueva',
        title: 'Pedir servicio · NEXUS FLEET',
        loadComponent: () => import('./pages/order-form').then((m) => m.OrderForm),
      },
      {
        path: 'ordenes/:id',
        title: 'Orden · NEXUS FLEET',
        loadComponent: () => import('./pages/order-detail').then((m) => m.OrderDetail),
      },
      {
        path: 'incidentes',
        title: 'Incidentes · NEXUS FLEET',
        loadComponent: () => import('./pages/incidents').then((m) => m.Incidents),
      },
      {
        path: 'incidentes/nuevo',
        title: 'Reportar incidente · NEXUS FLEET',
        loadComponent: () => import('./pages/incident-form').then((m) => m.IncidentForm),
      },
      {
        path: 'incidentes/:id',
        title: 'Incidente · NEXUS FLEET',
        loadComponent: () => import('./pages/incident-detail').then((m) => m.IncidentDetail),
      },
      {
        path: 'avisos',
        title: 'Avisos · NEXUS FLEET',
        loadComponent: () => import('./pages/notices').then((m) => m.NoticesPage),
      },
      {
        path: 'administracion',
        title: 'Administración · NEXUS FLEET',
        loadComponent: () => import('./pages/admin').then((m) => m.Admin),
      },
      { path: '', pathMatch: 'full', redirectTo: 'tablero' },
    ],
  },
  { path: '**', redirectTo: '' },
];
