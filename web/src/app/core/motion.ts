import { ApplicationRef, Injectable, inject } from '@angular/core';

/** Con más elementos, mover cada uno por separado haría lento el cambio. */
export const MAX_ANIMATED = 60;

/** Aplica un cambio y desliza a su nuevo lugar lo que tenga `view-transition-name`. */
@Injectable({ providedIn: 'root' })
export class Motion {
  private readonly app = inject(ApplicationRef);

  run(change: () => void): void {
    const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (!document.startViewTransition || still || document.hidden) return change();
    const transition = document.startViewTransition(() => {
      change();
      this.app.tick();
    });
    // Si llega otro cambio, el navegador corta esta animación. El dato ya quedó aplicado.
    transition.ready.catch(() => undefined);
  }
}
