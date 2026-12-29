import { TestBed } from '@angular/core/testing';

import { ActionBar } from './action-bar';

describe('ActionBar', () => {
  it('conserva el comentario si los datos se refrescan sin cambiar las acciones', async () => {
    const bar = TestBed.createComponent(ActionBar);
    const actions = (to: string) => [{ to, label: 'Resolver', prompt: 'Qué se hizo' }];
    const element = bar.nativeElement as HTMLElement;
    bar.componentRef.setInput('sending', false);
    bar.componentRef.setInput('actions', actions('RESOLVED'));
    await bar.whenStable();
    element.querySelector('button')!.click();
    await bar.whenStable();
    element.querySelector('textarea')!.value = 'Puerta pintada';

    bar.componentRef.setInput('actions', actions('RESOLVED'));
    await bar.whenStable();
    expect(element.querySelector('textarea')?.value).toBe('Puerta pintada');

    bar.componentRef.setInput('actions', actions('CLOSED'));
    await bar.whenStable();
    expect(element.querySelector('textarea')).toBeNull();
  });
});
