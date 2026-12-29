import { HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, inject, input, signal, viewChild } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { LucideEye, LucideEyeOff } from '@lucide/angular';
import { firstValueFrom } from 'rxjs';

import { errorMessage } from '../core/errors';
import { GoogleSignIn } from '../core/google-sign-in';
import { Session } from '../core/session';

/** Formulario de ingreso. Lo muestra la página de entrada. */
@Component({
  selector: 'app-login',
  imports: [LucideEye, LucideEyeOff, ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login {
  private readonly session = inject(Session);
  private readonly router = inject(Router);
  protected readonly google = inject(GoogleSignIn);

  /** El servidor dejó de aceptar la sesión anterior. */
  readonly expired = input(false);

  private readonly email = viewChild.required<ElementRef<HTMLInputElement>>('email');

  protected readonly form = inject(NonNullableFormBuilder).group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', Validators.required],
  });
  protected readonly visible = signal(false);
  protected readonly sending = signal(false);
  protected readonly submitted = signal(false);
  protected readonly error = signal('');

  constructor() {
    void this.google.prepare();
  }

  focus(): void {
    this.email().nativeElement.focus();
  }

  protected async enterWithGoogle(): Promise<void> {
    if (this.sending()) return;
    this.submitted.set(false);
    this.sending.set(true);
    this.error.set('');
    try {
      const token = await this.google.signIn();
      if (token) {
        await firstValueFrom(this.session.loginWithFirebase(token));
        void this.router.navigateByUrl('/');
        return;
      }
    } catch (error) {
      this.error.set(googleError(error));
    }
    this.sending.set(false);
  }

  protected submit(): void {
    this.submitted.set(true);
    if (this.form.invalid || this.sending()) return;

    this.sending.set(true);
    this.error.set('');
    const { email, password } = this.form.getRawValue();
    this.session.login(email, password).subscribe({
      next: () => void this.router.navigateByUrl('/'),
      error: (error: unknown) => {
        this.error.set(errorMessage(error));
        this.sending.set(false);
      },
    });
  }
}

function googleError(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) return (error as Error).message;
  if (error.status === 401) {
    return 'Esa cuenta de Google no tiene acceso. Un administrador de tu empresa debe registrarte con ese mismo correo.';
  }
  return errorMessage(error);
}
