import { HttpResourceRef, httpResource } from '@angular/common/http';
import { effect, untracked } from '@angular/core';

/** Lista ligada a un elemento en vivo: se vuelve a leer cuando cambia su versión. */
export function liveResource<T>(
  url: () => string,
  version: () => number | undefined,
): HttpResourceRef<T[]> {
  const resource = httpResource<T[]>(url, { defaultValue: [] });
  let seen: number | undefined;
  effect(() => {
    const current = version();
    if (seen !== undefined && current !== seen) untracked(() => resource.reload());
    seen = current;
  });
  return resource;
}
