import { Component, DestroyRef, inject, input, viewChild } from '@angular/core';
import {
  LucideCircleCheck,
  LucideDroplets,
  LucideDynamicIcon,
  LucideOctagonX,
  LucideWrench,
} from '@lucide/angular';

import { CarProfile } from '../ui/car-profile';
import { Highway } from './highway';
import { Login } from './login';

/** Entrada pública: qué hace NEXUS FLEET y el inicio de sesión a la vista. */
@Component({
  selector: 'app-landing',
  imports: [CarProfile, Highway, Login, LucideDynamicIcon],
  templateUrl: './landing.html',
  styleUrls: ['./landing.css', './landing-motion.css'],
})
export class Landing {
  /** Llega en la URL cuando el servidor dejó de aceptar la sesión. */
  readonly expirada = input<string>();

  private readonly login = viewChild.required(Login);

  protected readonly statuses = [
    {
      id: 'AVAILABLE',
      icon: LucideCircleCheck,
      name: 'Disponible',
      text: 'Listo para rentar.',
    },
    {
      id: 'IN_SERVICE',
      icon: LucideDroplets,
      name: 'En lavado',
      text: 'El lavadero ya empezó a trabajar en él.',
    },
    {
      id: 'IN_MAINTENANCE',
      icon: LucideWrench,
      name: 'En taller',
      text: 'Está en mantenimiento.',
    },
    {
      id: 'OUT_OF_SERVICE',
      icon: LucideOctagonX,
      name: 'Fuera de servicio',
      text: 'Un incidente grave lo retira hasta cerrarlo.',
    },
  ];
  protected readonly steps = [
    { name: 'Solicitada', text: 'La empresa de renta elige el vehículo y quién lo atiende.' },
    { name: 'Aceptada', text: 'El lavadero o el taller confirma que lo recibe.' },
    { name: 'En proceso', text: 'El estado del vehículo cambia para todos.' },
    { name: 'Completada', text: 'Queda registrado quién hizo el trabajo.' },
    { name: 'Entregada', text: 'Quien recibe el vehículo firma en pantalla.' },
  ];
  protected readonly companies = [
    {
      name: 'Empresa de renta',
      tasks: [
        'Registra sus vehículos por sucursal.',
        'Pide lavados y mantenimientos.',
        'Reporta incidentes con fotos y videos, y los deriva a un taller.',
      ],
    },
    {
      name: 'Lavadero',
      tasks: [
        'Acepta las órdenes que le llegan.',
        'Anota qué trabajador atendió cada vehículo.',
        'Descarga el reporte de sus trabajos en Excel.',
      ],
    },
    {
      name: 'Taller',
      tasks: [
        'Recibe mantenimientos e incidentes derivados.',
        'Registra el diagnóstico de cada incidente.',
        'Marca el incidente como resuelto al terminar.',
      ],
    },
  ];

  constructor() {
    // Al entrar y al salir se empieza arriba, sin heredar el desplazamiento.
    window.scrollTo(0, 0);
    inject(DestroyRef).onDestroy(() => window.scrollTo(0, 0));
  }

  protected go(event: Event, section: HTMLElement): void {
    event.preventDefault();
    section.scrollIntoView();
    section.focus({ preventScroll: true });
  }

  protected enter(): void {
    window.scrollTo(0, 0);
    this.login().focus();
  }
}
