import { Component, computed, inject, signal } from '@angular/core';
import { LucideSearch, LucidePlus } from '@lucide/angular';
import { RouterLink } from '@angular/router';

import { Clock, dateTime } from '../core/clock';
import { Fleet } from '../core/fleet';
import {
  INCIDENT_STATUS_LABELS,
  Incident,
  SEVERITY_LABELS,
  Severity,
  isOpenIncident,
} from '../core/models';
import { MAX_ANIMATED, Motion } from '../core/motion';
import { matches } from '../core/text';
import { Workspace } from '../core/workspace';

type View = 'open' | 'finished' | 'all';

@Component({
  selector: 'app-incidents',
  imports: [LucideSearch, LucidePlus, RouterLink],
  templateUrl: './incidents.html',
  styleUrl: './orders.css',
})
export class Incidents {
  private readonly motion = inject(Motion);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);
  protected readonly clock = inject(Clock);

  protected readonly incidents = this.fleet.incidents;
  protected readonly labels = INCIDENT_STATUS_LABELS;
  protected readonly severities = SEVERITY_LABELS;
  protected readonly severityList = Object.keys(SEVERITY_LABELS) as Severity[];
  protected readonly dateTime = dateTime;
  protected readonly views: { id: View; label: string }[] = [
    { id: 'open', label: 'Abiertos' },
    { id: 'finished', label: 'Terminados' },
    { id: 'all', label: 'Todos' },
  ];

  protected readonly view = signal<View>('open');
  protected readonly severity = signal('');
  protected readonly search = signal('');

  protected readonly rows = computed(() =>
    this.incidents
      .all()
      .filter(
        (incident) =>
          (this.view() === 'all' || isOpenIncident(incident) === (this.view() === 'open')) &&
          (!this.severity() || incident.severity === this.severity()) &&
          matches(`${incident.plate} ${incident.title}`, this.search()),
      )
      .sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
  );

  protected pickView(view: View): void {
    this.motion.run(() => this.view.set(view));
  }

  protected pickSeverity(severity: string): void {
    this.motion.run(() => this.severity.set(severity));
  }

  protected transitionName(incident: Incident): string | null {
    return this.rows().length <= MAX_ANIMATED ? incident.id : null;
  }
}
