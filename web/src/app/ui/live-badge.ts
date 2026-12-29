import { Component, inject } from '@angular/core';

import { Fleet } from '../core/fleet';

@Component({
  selector: 'app-live-badge',
  template: `
    @if (fleet.live()) {
      <span class="live" title="Los cambios aparecen solos">En vivo</span>
    } @else {
      <span role="status">Sin conexión en vivo</span>
      <button type="button" (click)="fleet.reload()">Actualizar</button>
    }
  `,
  styles: `
    :host {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px 12px;
      color: var(--muted);
      font-size: 14px;
    }
    span::before {
      content: '';
      display: inline-block;
      width: 8px;
      height: 8px;
      margin-right: 8px;
      border-radius: 50%;
      background: var(--working);
    }
    .live {
      white-space: nowrap;
    }
    .live::before {
      background: var(--ok);
    }
    @media (min-width: 721px) and (max-width: 1100px) {
      :host {
        justify-content: center;
        text-align: center;
      }
      button {
        padding: 0 8px;
      }
    }
  `,
})
export class LiveBadge {
  protected readonly fleet = inject(Fleet);
}
