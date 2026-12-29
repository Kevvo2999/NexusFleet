import { Component, ElementRef, signal, viewChild } from '@angular/core';

/** Recuadro para firmar con el dedo, un lápiz o el ratón. */
@Component({
  selector: 'app-signature-pad',
  template: `
    <canvas
      #canvas
      width="720"
      height="240"
      role="img"
      [attr.aria-label]="empty() ? 'Recuadro para firmar, vacío' : 'Recuadro para firmar, firmado'"
      (pointerdown)="start($event)"
      (pointermove)="draw($event)"
    ></canvas>
    <button type="button" [disabled]="empty()" (click)="clear()">Borrar firma</button>
  `,
  styles: `
    canvas {
      display: block;
      width: 100%;
      margin-bottom: 10px;
      border-radius: 6px;
      background: #fff;
      cursor: crosshair;
      touch-action: none;
    }
  `,
})
export class SignaturePad {
  private readonly canvas = viewChild.required<ElementRef<HTMLCanvasElement>>('canvas');
  readonly empty = signal(true);

  /** PNG en base64, sin el prefijo `data:`. */
  image(): string {
    return this.canvas().nativeElement.toDataURL('image/png').split(',')[1];
  }

  protected start(event: PointerEvent): void {
    if (event.button !== 0) return;
    event.preventDefault();
    const canvas = this.canvas().nativeElement;
    canvas.setPointerCapture(event.pointerId);
    const context = canvas.getContext('2d')!;
    context.lineWidth = 4;
    context.lineCap = context.lineJoin = 'round';
    context.strokeStyle = '#14181b';
    context.beginPath();
    context.moveTo(...this.point(event));
  }

  protected draw(event: PointerEvent): void {
    const canvas = this.canvas().nativeElement;
    if (!canvas.hasPointerCapture(event.pointerId)) return;
    const context = canvas.getContext('2d')!;
    // El navegador agrupa movimientos rápidos: con todos, el trazo sale curvo.
    for (const step of event.getCoalescedEvents?.() ?? [event]) context.lineTo(...this.point(step));
    context.stroke();
    this.empty.set(false);
  }

  protected clear(): void {
    const canvas = this.canvas().nativeElement;
    canvas.getContext('2d')!.clearRect(0, 0, canvas.width, canvas.height);
    this.empty.set(true);
  }

  private point(event: PointerEvent): [number, number] {
    const canvas = this.canvas().nativeElement;
    const box = canvas.getBoundingClientRect();
    return [
      ((event.clientX - box.left) * canvas.width) / box.width,
      ((event.clientY - box.top) * canvas.height) / box.height,
    ];
  }
}
