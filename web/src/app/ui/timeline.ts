import { Component, inject, input } from '@angular/core';

import { Clock, dateTime, justNow } from '../core/clock';

export interface TimelineEntry {
  status: string;
  label: string;
  who: string;
  when: string;
  comment?: string | null;
}

@Component({
  selector: 'app-timeline',
  template: `
    <ol>
      @for (entry of entries(); track entry.when + entry.status) {
        <li [class.arrive]="justNow(entry.when)">
          <span class="step" [attr.data-status]="entry.status">{{ entry.label }}</span>
          <p class="meta" [title]="clock.ago(entry.when)">
            {{ dateTime(entry.when) }}{{ entry.who ? ', ' + entry.who : '' }}
          </p>
          @if (entry.comment) {
            <p class="comment">{{ entry.comment }}</p>
          }
        </li>
      }
    </ol>
  `,
  styles: `
    ol {
      margin: 0;
      padding: 0;
      list-style: none;
    }
    li {
      position: relative;
      padding-bottom: 20px;
    }
    /* Une los puntos como un recorrido. */
    li:not(:last-child)::before {
      content: '';
      position: absolute;
      top: 23px;
      bottom: -4px;
      left: 4px;
      width: 1px;
      background: var(--line);
    }
    p {
      margin: 0 0 0 19px;
    }
    .meta {
      color: var(--muted);
      font-size: 14px;
    }
    .comment {
      margin-top: 4px;
      overflow-wrap: anywhere;
    }
  `,
})
export class Timeline {
  readonly entries = input.required<TimelineEntry[]>();
  protected readonly clock = inject(Clock);
  protected readonly dateTime = dateTime;
  protected readonly justNow = justNow;
}
