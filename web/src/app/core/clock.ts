import { DestroyRef, Injectable, inject, signal } from '@angular/core';

const relative = new Intl.RelativeTimeFormat('es', { numeric: 'auto' });
const absolute = new Intl.DateTimeFormat('es-EC', { dateStyle: 'medium', timeStyle: 'short' });

const STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ['day', 86_400],
  ['hour', 3_600],
  ['minute', 60],
];

export const dateTime = (iso: string) => absolute.format(new Date(iso));

/** Recién ocurrido: se resalta al llegar, no cada vez que se abre la página. */
export const justNow = (iso: string) => Date.now() - Date.parse(iso) < 10_000;

/** Hora actual que se renueva sola, para que «hace 5 minutos» no envejezca en pantalla. */
@Injectable({ providedIn: 'root' })
export class Clock {
  readonly now = signal(Date.now());

  constructor() {
    const timer = setInterval(() => this.now.set(Date.now()), 20_000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  ago(iso: string): string {
    const seconds = Math.max(0, (this.now() - Date.parse(iso)) / 1000);
    for (const [unit, size] of STEPS) {
      if (seconds >= size) return relative.format(-Math.floor(seconds / size), unit);
    }
    return 'ahora mismo';
  }
}
