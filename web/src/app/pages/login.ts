import { Component, inject, input, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';

import { errorMessage } from '../core/errors';
import { Session } from '../core/session';
import { Highway } from './highway';

@Component({
  selector: 'app-login',
  imports: [Highway, ReactiveFormsModule],
  templateUrl: './login.html',
  styleUrl: './login.css',
})
export class Login {
  private readonly session = inject(Session);
  private readonly router = inject(Router);

  /** Llega en la URL cuando el servidor dejó de aceptar la sesión. */
  readonly expirada = input<string>();

  protected readonly form = inject(NonNullableFormBuilder).group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', Validators.required],
  });
  protected readonly sending = signal(false);
  protected readonly submitted = signal(false);
  protected readonly error = signal('');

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
