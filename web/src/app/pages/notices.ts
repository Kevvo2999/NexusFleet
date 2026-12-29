import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { Clock, dateTime, justNow } from '../core/clock';
import { Notice, Notices } from '../core/notices';

@Component({
  selector: 'app-notices',
  imports: [RouterLink],
  templateUrl: './notices.html',
  styleUrl: './notices.css',
})
export class NoticesPage {
  protected readonly notices = inject(Notices);
  protected readonly clock = inject(Clock);
  protected readonly dateTime = dateTime;
  protected readonly justNow = justNow;

  protected link(notice: Notice): string[] {
    return [notice.event_type.startsWith('orden.') ? '/ordenes' : '/incidentes', notice.entity_id];
  }
}
