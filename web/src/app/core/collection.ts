import { HttpClient } from '@angular/common/http';
import { computed, signal } from '@angular/core';
import { Observable, finalize, tap } from 'rxjs';

import { errorMessage } from './errors';
import { Versioned } from './models';

/** Copia local de una lista del servidor. Un dato viejo nunca reemplaza a uno nuevo. */
export class Collection<T extends Versioned> {
  private readonly items = signal<ReadonlyMap<string, T>>(new Map());
  private readonly pending = signal(0);

  readonly all = computed(() => [...this.items().values()]);
  readonly loaded = signal(false);
  readonly error = signal('');
  readonly loading = computed(() => this.pending() > 0);

  constructor(
    private readonly http: HttpClient,
    private readonly url: string,
    /** Cómo se obtiene la lista: no todos los servicios la devuelven igual. */
    private readonly list: Observable<T[]>,
    private readonly apply: (change: () => void) => void,
  ) {}

  get(id: string): T | undefined {
    return this.items().get(id);
  }

  load(): void {
    this.pending.update((count) => count + 1);
    this.list.pipe(finalize(() => this.pending.update((count) => count - 1))).subscribe({
      next: (items) => {
        this.merge(items);
        this.loaded.set(true);
        this.error.set('');
      },
      error: (error: unknown) => this.error.set(errorMessage(error)),
    });
  }

  fetch(id: string): Observable<T> {
    return this.http.get<T>(`${this.url}/${id}`).pipe(tap((item) => this.put(item)));
  }

  /** Muestra ya el cambio que trae un evento. Después `fetch` completa el resto. */
  patch(id: string, changes: Partial<T> & { version: number }): void {
    const current = this.get(id);
    if (current && changes.version > current.version) this.put({ ...current, ...changes });
  }

  put(item: T): void {
    const current = this.get(item.id);
    if (current && current.version > item.version) return;
    if (current?.version === item.version) this.merge([item]);
    else this.apply(() => this.merge([item]));
  }

  merge(items: T[]): void {
    this.items.update((current) => {
      const next = new Map(current);
      for (const item of items) {
        const previous = next.get(item.id);
        if (!previous || item.version >= previous.version) next.set(item.id, item);
      }
      return next;
    });
  }
}
