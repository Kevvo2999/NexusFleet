import { Component } from '@angular/core';

interface Trail {
  lane: number;
  length: number;
  width: number;
  seconds: number;
  /** Punto del recorrido en el que empieza, de 0 a 1. */
  start: number;
}

/**
 * Autopista de noche vista desde arriba: luces rojas que se alejan y blancas que
 * vienen de frente. Los trazos y la inclinación son los de la marca NEXUS.
 */
@Component({
  selector: 'app-highway',
  templateUrl: './highway.html',
  styleUrl: './highway.css',
  host: { 'aria-hidden': 'true' },
})
export class Highway {
  protected readonly dividers = [-420, -300, -180, 180, 300, 420];

  protected readonly leaving: Trail[] = [
    { lane: 120, length: 300, width: 16, seconds: 9, start: 0.42 },
    { lane: 120, length: 130, width: 16, seconds: 9, start: 0.84 },
    { lane: 240, length: 420, width: 24, seconds: 6.5, start: 0.55 },
    { lane: 360, length: 220, width: 16, seconds: 7.5, start: 0.3 },
    { lane: 360, length: 160, width: 16, seconds: 7.5, start: 0.72 },
    { lane: 480, length: 340, width: 20, seconds: 5.5, start: 0.6 },
  ];
  protected readonly arriving: Trail[] = [
    { lane: 120, length: 240, width: 16, seconds: 10, start: 0.5 },
    { lane: 240, length: 150, width: 12, seconds: 8, start: 0.25 },
    { lane: 240, length: 320, width: 20, seconds: 8, start: 0.68 },
    { lane: 360, length: 380, width: 16, seconds: 7, start: 0.46 },
    { lane: 480, length: 200, width: 20, seconds: 6, start: 0.6 },
  ];
}
