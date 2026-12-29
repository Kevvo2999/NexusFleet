import { Component, computed, inject } from '@angular/core';
import {
  LucideBell,
  LucideCarFront,
  LucideClipboardList,
  LucideLayoutDashboard,
  LucideLogOut,
  LucideSettings,
  LucideTriangleAlert,
} from '@lucide/angular';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

import { Fleet } from '../core/fleet';
import { ROLE_LABELS, isOpenIncident } from '../core/models';
import { Notices } from '../core/notices';
import { Realtime } from '../core/realtime';
import { Session } from '../core/session';
import { Workspace } from '../core/workspace';
import { LiveBadge } from '../ui/live-badge';

/** Marco de las páginas con sesión. Al salir se descartan los datos y el canal en vivo. */
@Component({
  selector: 'app-shell',
  imports: [
    LiveBadge,
    LucideBell,
    LucideCarFront,
    LucideClipboardList,
    LucideLayoutDashboard,
    LucideLogOut,
    LucideSettings,
    LucideTriangleAlert,
    RouterLink,
    RouterLinkActive,
    RouterOutlet,
  ],
  templateUrl: './shell.html',
  styleUrl: './shell.css',
  providers: [Realtime, Fleet, Workspace, Notices],
})
export class Shell {
  protected readonly session = inject(Session);
  protected readonly workspace = inject(Workspace);
  protected readonly notices = inject(Notices);
  protected readonly roles = ROLE_LABELS;

  private readonly fleet = inject(Fleet);
  /** Órdenes que esperan la respuesta de este lavadero o taller. */
  protected readonly toAccept = computed(() => {
    const own = this.workspace.organization()?.id;
    return this.fleet.orders
      .all()
      .filter((order) => order.status === 'PENDING' && order.provider_org_id === own).length;
  });
  protected readonly openIncidents = computed(
    () => this.fleet.incidents.all().filter(isOpenIncident).length,
  );

  /** Con <base href>, el enlace por sí solo saldría de la página. */
  protected skip(event: Event, content: HTMLElement): void {
    event.preventDefault();
    content.focus();
  }
}
