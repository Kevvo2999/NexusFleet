import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import type { Auth } from 'firebase/auth';
import { firstValueFrom } from 'rxjs';

interface Config {
  firebase: { projectId: string; apiKey: string };
}

/** Cerrar la ventana de Google no es un error: la persona cambió de idea. */
const CANCELLED = [
  'auth/popup-closed-by-user',
  'auth/cancelled-popup-request',
  'auth/user-cancelled',
];

const MESSAGES: Record<string, string> = {
  'auth/popup-blocked':
    'El navegador bloqueó la ventana de Google. Permite las ventanas emergentes e intenta de nuevo.',
  'auth/unauthorized-domain':
    'Firebase no reconoce esta dirección. Agrégala en los dominios autorizados de Authentication.',
  'auth/operation-not-allowed': 'El ingreso con Google no está activado en Firebase.',
  'auth/configuration-not-found': 'El ingreso con Google no está activado en Firebase.',
  'auth/network-request-failed': 'No se pudo conectar con Google. Revisa tu conexión a internet.',
};

/**
 * Ingreso con Google a través de Firebase. Firebase solo dice quién es la persona:
 * su token se cambia por la sesión propia de NEXUS FLEET y no se guarda.
 */
@Injectable({ providedIn: 'root' })
export class GoogleSignIn {
  private readonly http = inject(HttpClient);
  private auth: Auth | null = null;

  /** Falso si el servidor no tiene configurado Firebase. */
  readonly available = signal(false);

  /** Se carga antes del clic: si no, el navegador puede bloquear la ventana. */
  async prepare(): Promise<void> {
    if (this.auth) return;
    try {
      const { firebase } = await firstValueFrom(this.http.get<Config>('/config.json'));
      if (!firebase.apiKey) return;
      const [{ initializeApp }, { getAuth, inMemoryPersistence, setPersistence }] =
        await Promise.all([import('firebase/app'), import('firebase/auth')]);
      const auth = getAuth(
        initializeApp({ ...firebase, authDomain: `${firebase.projectId}.firebaseapp.com` }),
      );
      auth.languageCode = 'es';
      await setPersistence(auth, inMemoryPersistence);
      this.auth = auth;
      this.available.set(true);
    } catch {
      // Sin Firebase queda el ingreso con correo y contraseña.
    }
  }

  /** El ID token de Firebase, o nulo si la persona cerró la ventana. */
  async signIn(): Promise<string | null> {
    const { GoogleAuthProvider, signInWithPopup, signOut } = await import('firebase/auth');
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: 'select_account' });
    try {
      const { user } = await signInWithPopup(this.auth!, provider);
      const token = await user.getIdToken();
      await signOut(this.auth!);
      return token;
    } catch (error) {
      const code = (error as { code?: string }).code ?? '';
      if (CANCELLED.includes(code)) return null;
      throw new Error(MESSAGES[code] ?? 'No se pudo ingresar con Google. Intenta de nuevo.');
    }
  }
}
