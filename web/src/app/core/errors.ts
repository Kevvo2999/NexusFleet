import { HttpErrorResponse } from '@angular/common/http';

/** Mensaje para el usuario. El backend ya escribe en español el campo `detail`. */
export function errorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 422) return 'Revisa los datos ingresados.';
    if (typeof error.error?.detail === 'string') return error.error.detail;
  }
  return 'No se pudo conectar con el servidor. Intenta de nuevo.';
}
