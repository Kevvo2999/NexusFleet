import { Directive, DoCheck, ElementRef, inject, input } from '@angular/core';
import { FormGroupDirective, NgControl } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

let count = 0;

/**
 * Muestra bajo el campo cómo corregirlo, una vez que se intentó enviar el
 * formulario, y lleva el foco al primero que falla.
 */
@Directive({ selector: '[fieldError]' })
export class FieldError implements DoCheck {
  readonly fieldError = input.required<string>();

  private readonly field = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly control = inject(NgControl);
  private readonly form = inject(FormGroupDirective);
  private message: HTMLElement | null = null;

  constructor() {
    this.form.ngSubmit.pipe(takeUntilDestroyed()).subscribe(() => {
      const first = this.field
        .closest('form')
        ?.querySelector('input.ng-invalid, select.ng-invalid, textarea.ng-invalid');
      if (first === this.field) this.field.focus();
    });
  }

  ngDoCheck(): void {
    const show = this.form.submitted && !!this.control.invalid;
    if (show === !!this.message) return;
    if (show) {
      this.message = document.createElement('p');
      this.message.id = `campo-${++count}`;
      this.message.className = 'hint bad';
      this.message.textContent = this.fieldError();
      this.field.after(this.message);
      this.field.setAttribute('aria-invalid', 'true');
      this.field.setAttribute('aria-describedby', this.message.id);
    } else {
      this.message?.remove();
      this.message = null;
      this.field.removeAttribute('aria-invalid');
      this.field.removeAttribute('aria-describedby');
    }
  }
}
