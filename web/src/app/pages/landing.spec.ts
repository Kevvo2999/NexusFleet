import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { Landing } from './landing';

describe('Landing', () => {
  let fixture: ComponentFixture<Landing>;
  let page: HTMLElement;

  beforeEach(async () => {
    window.scrollTo = () => undefined;
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    fixture = TestBed.createComponent(Landing);
    page = fixture.nativeElement;
    document.body.append(page);
    await fixture.whenStable();
  });
  afterEach(() => page.remove());

  it('lleva al correo desde el botón de la cabecera', () => {
    page.querySelector<HTMLButtonElement>('header button')!.click();
    expect(document.activeElement?.id).toBe('email');
  });

  it('avisa que la sesión terminó', async () => {
    expect(page.textContent).not.toContain('Tu sesión terminó');
    fixture.componentRef.setInput('expirada', '1');
    await fixture.whenStable();
    expect(page.textContent).toContain('Tu sesión terminó');
  });

  it('no envía el formulario vacío', async () => {
    page.querySelector<HTMLButtonElement>('button[type=submit]')!.click();
    await fixture.whenStable();
    expect(page.textContent).toContain('Escribe un correo válido.');
    TestBed.inject(HttpTestingController).expectNone('/v1/auth/login');
  });
});
