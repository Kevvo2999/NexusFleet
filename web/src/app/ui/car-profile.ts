import { Component, input } from '@angular/core';

/** Auto de perfil en un estudio oscuro: solo se ve lo que recorta la luz. Dibujo propio. */
@Component({
  selector: 'app-car-profile',
  host: { '[class.arriving]': 'arriving()' },
  template: `
    <svg viewBox="0 0 640 210" aria-hidden="true">
      <defs>
        <linearGradient id="car-body" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#3a434d" />
          <stop offset="0.45" stop-color="#1d2329" />
          <stop offset="1" stop-color="#0b0d10" />
        </linearGradient>
        <linearGradient id="car-rim" x1="0" x2="1">
          <stop offset="0" stop-color="#8b96a1" stop-opacity="0.35" />
          <stop offset="0.45" stop-color="#ffffff" />
          <stop offset="1" stop-color="#8b96a1" stop-opacity="0.5" />
        </linearGradient>
        <linearGradient id="car-glass" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stop-color="#4c5863" />
          <stop offset="0.5" stop-color="#151a1f" />
          <stop offset="1" stop-color="#2b333b" />
        </linearGradient>
        <radialGradient id="car-floor">
          <stop offset="0" stop-color="#000" stop-opacity="0.75" />
          <stop offset="1" stop-color="#000" stop-opacity="0" />
        </radialGradient>
        <radialGradient id="car-beam">
          <stop offset="0" stop-color="#fff" stop-opacity="0.42" />
          <stop offset="1" stop-color="#fff" stop-opacity="0" />
        </radialGradient>
        <radialGradient id="car-tail">
          <stop offset="0" stop-color="#ff3b55" stop-opacity="0.45" />
          <stop offset="1" stop-color="#ff3b55" stop-opacity="0" />
        </radialGradient>
      </defs>
      @if (arriving()) {
        <g class="light">
          <ellipse cx="596" cy="116" rx="84" ry="48" fill="url(#car-beam)" />
          <ellipse cx="730" cy="188" rx="190" ry="15" fill="url(#car-beam)" />
          <ellipse cx="38" cy="106" rx="76" ry="44" fill="url(#car-tail)" />
        </g>
      }
      <ellipse cx="320" cy="186" rx="310" ry="14" fill="url(#car-floor)" />
      <path
        fill="url(#car-body)"
        d="M34 150C28 132 28 112 38 101C52 92 80 88 112 84C156 54 204 34 280 32C346 31 392 46 440 80C506 85 566 94 594 112C606 122 609 138 605 154C604 161 598 164 590 164H536A46 46 0 0 0 444 164H196A46 46 0 0 0 104 164H46C40 163 36 157 34 150Z"
      />
      <path
        fill="url(#car-glass)"
        d="M140 83C176 58 218 45 270 43V81ZM280 43C336 43 372 54 412 81L280 81Z"
      />
      <g fill="none" stroke-linecap="round">
        <path
          stroke="url(#car-rim)"
          stroke-width="2.5"
          d="M38 101C52 92 80 88 112 84C156 54 204 34 280 32C346 31 392 46 440 80C506 85 566 94 594 112"
        />
        <path
          stroke="#8b96a1"
          stroke-opacity="0.45"
          stroke-width="1.5"
          d="M60 112C200 98 420 98 572 116"
        />
        <path
          stroke="#0b0d10"
          stroke-width="2"
          d="M275 82C272 112 274 138 282 162M420 84C428 108 426 136 414 162M176 84C174 96 180 106 190 116"
        />
        <path stroke="#8b96a1" stroke-opacity="0.6" stroke-width="2" d="M246 110H264M394 111H412" />
        <path stroke="#8b96a1" stroke-opacity="0.3" stroke-width="1.5" d="M204 156H436" />
        <path class="light" stroke="#ff3b55" stroke-width="4" d="M37 107C48 103 62 101 78 101" />
        <path class="light" stroke="#fff" stroke-width="4" d="M596 120C584 114 572 111 556 109" />
      </g>
      @for (x of [150, 490]; track x) {
        <g [attr.transform]="'translate(' + x + ' 160)'">
          <circle r="39" fill="#07090b" />
          <circle r="28" fill="#1b2026" stroke="#a3acb5" stroke-width="1.5" />
          <g class="spokes">
            @for (turn of [0, 72, 144, 216, 288]; track turn) {
              <path
                d="M-3 -5L-6 -26H6L3 -5Z"
                fill="#6d7883"
                [attr.transform]="'rotate(' + turn + ')'"
              />
            }
          </g>
          <circle r="6" fill="#a3acb5" />
        </g>
      }
    </svg>
  `,
  styles: `
    :host,
    svg {
      display: block;
      width: 100%;
    }
    :host(.arriving) svg {
      overflow: visible;
    }
    @media (prefers-reduced-motion: no-preference) {
      :host(.arriving) svg {
        animation: arrive-car 1.5s cubic-bezier(0.16, 0.84, 0.3, 1) backwards;
      }
      :host(.arriving) .spokes {
        animation: roll 1.5s cubic-bezier(0.16, 0.84, 0.3, 1) backwards;
      }
      :host(.arriving) .light {
        animation: switch-on 0.5s 1.35s backwards;
      }
    }
    @keyframes arrive-car {
      from {
        transform: translateX(-130%);
      }
    }
    @keyframes roll {
      from {
        transform: rotate(-1080deg);
      }
    }
    /* Dos destellos cortos, como un faro que enciende. */
    @keyframes switch-on {
      from,
      45% {
        opacity: 0.15;
      }
      25% {
        opacity: 0.8;
      }
    }
  `,
})
export class CarProfile {
  /** Llega rodando desde la izquierda y enciende las luces al detenerse. */
  readonly arriving = input(false);
}
