import { Component, computed, input, linkedSignal, output } from '@angular/core';

export interface StatusAction<S extends string> {
  to: S;
  label: string;
  /** Interrumpe el proceso: no se ofrece como la acción principal. */
  stops?: boolean;
  /** Pide confirmar, con este texto sobre el comentario. */
  prompt?: string;
}

export interface ActionRequest<S extends string> {
  to: S;
  comment: string | null;
}

/** Cambios de estado que puede hacer quien mira, con su confirmación si hace falta. */
@Component({
  selector: 'app-action-bar',
  templateUrl: './action-bar.html',
  styles: `
    .confirm .actions {
      margin-top: 12px;
    }
  `,
})
export class ActionBar<S extends string> {
  readonly actions = input.required<StatusAction<S>[]>();
  readonly sending = input.required<boolean>();
  readonly run = output<ActionRequest<S>>();

  private readonly available = computed(() =>
    this.actions()
      .map((action) => action.to)
      .join(),
  );
  /** Se olvida si cambia lo que se puede hacer, no con cada refresco de datos. */
  protected readonly confirming = linkedSignal<string, StatusAction<S> | null>({
    source: this.available,
    computation: () => null,
  });

  protected pick(action: StatusAction<S>): void {
    if (action.prompt) this.confirming.set(action);
    else this.run.emit({ to: action.to, comment: null });
  }

  protected confirm(action: StatusAction<S>, comment: string): void {
    this.run.emit({ to: action.to, comment: comment.trim() || null });
  }
}
