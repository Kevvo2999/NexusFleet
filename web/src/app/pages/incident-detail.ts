import { HttpClient } from '@angular/common/http';
import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { LucideArrowLeft } from '@lucide/angular';
import { RouterLink } from '@angular/router';

import { dateTime } from '../core/clock';
import { errorMessage } from '../core/errors';
import { EVIDENCE_ACCEPT, Evidence, EvidenceUploader, rejectReason } from '../core/evidence';
import { Fleet } from '../core/fleet';
import { incidentActions } from '../core/incident-actions';
import { liveResource } from '../core/live-resource';
import {
  INCIDENT_STATUS_LABELS,
  INCIDENT_TYPE_LABELS,
  Incident,
  IncidentStatus,
  SEVERITY_LABELS,
  StatusChange,
  isOpenIncident,
} from '../core/models';
import { Workspace } from '../core/workspace';
import { ActionBar, ActionRequest } from '../ui/action-bar';
import { Timeline, TimelineEntry } from '../ui/timeline';

interface Diagnosis {
  version: number;
  text: string;
  author: string;
  author_org_id: string;
  created_at: string;
}

interface Upload {
  name: string;
  fraction: number;
  error: string;
}

@Component({
  selector: 'app-incident-detail',
  imports: [LucideArrowLeft, ActionBar, RouterLink, Timeline],
  templateUrl: './incident-detail.html',
  styleUrl: './incident-detail.css',
})
export class IncidentDetail {
  private readonly http = inject(HttpClient);
  private readonly uploader = inject(EvidenceUploader);
  protected readonly fleet = inject(Fleet);
  protected readonly workspace = inject(Workspace);

  readonly id = input.required<string>();

  protected readonly types = INCIDENT_TYPE_LABELS;
  protected readonly labels = INCIDENT_STATUS_LABELS;
  protected readonly severities = SEVERITY_LABELS;
  protected readonly accept = EVIDENCE_ACCEPT;
  protected readonly dateTime = dateTime;

  protected readonly incident = computed(() => this.fleet.incidents.get(this.id()));
  private readonly url = computed(() => `/v1/incidentes/${this.id()}`);
  private readonly version = () => this.incident()?.version;

  protected readonly open = computed(() => {
    const incident = this.incident();
    return !!incident && isOpenIncident(incident);
  });
  protected readonly isOwner = computed(
    () => this.incident()?.owner_org_id === this.workspace.organization()?.id,
  );
  protected readonly actions = computed(() => {
    const incident = this.incident();
    const user = this.workspace.user();
    const organization = this.workspace.organization();
    return incident && user && organization
      ? incidentActions(incident, organization.id, user.role)
      : [];
  });
  protected readonly canAssign = computed(
    () => this.open() && this.isOwner() && this.workspace.isManager(),
  );
  protected readonly workshops = computed(() =>
    this.workspace
      .providers()
      .filter(
        (provider) =>
          provider.type === 'WORKSHOP' && provider.id !== this.incident()?.workshop_org_id,
      ),
  );
  protected readonly canDiagnose = computed(() => {
    const role = this.workspace.user()?.role;
    return this.open() && !!role && role !== 'OPERATOR';
  });

  protected readonly evidences = liveResource<Evidence>(
    () => `${this.url()}/evidencias`,
    this.version,
  );
  protected readonly ready = computed(() =>
    this.evidences.hasValue()
      ? this.evidences.value().filter((evidence) => evidence.download_url)
      : [],
  );
  protected readonly uploads = signal<Upload[]>([]);

  protected readonly diagnoses = liveResource<Diagnosis>(
    () => `${this.url()}/diagnosticos`,
    this.version,
  );
  protected readonly history = liveResource<StatusChange<IncidentStatus>>(
    () => `${this.url()}/historial`,
    this.version,
  );
  protected readonly timeline = computed<TimelineEntry[]>(() => {
    const incident = this.incident();
    if (!incident || !this.history.hasValue()) return [];
    const changes = this.history.value().map((change) => ({
      status: change.to_status,
      label: INCIDENT_STATUS_LABELS[change.to_status],
      who: this.who(change.changed_by, change.changed_by_org_id ?? ''),
      when: change.changed_at,
      comment: change.comment,
    }));
    return [
      ...changes.reverse(),
      {
        status: 'REPORTED',
        label: INCIDENT_STATUS_LABELS.REPORTED,
        who: this.who(incident.reported_by, incident.reported_by_org_id),
        when: incident.created_at,
      },
    ];
  });

  protected readonly sending = signal(false);
  protected readonly error = signal('');

  protected readonly missing = signal(false);

  constructor() {
    // Los más antiguos no vienen en la primera lectura: se piden por su identificador.
    effect(() => {
      const id = this.id();
      if (!this.fleet.incidents.loaded() || untracked(this.incident)) return;
      this.fleet.incidents.fetch(id).subscribe({ error: () => this.missing.set(true) });
    });
  }

  protected transition({ to, comment }: ActionRequest<IncidentStatus>): void {
    this.send('transicion', { to_status: to, comment });
  }

  protected assign(workshopId: string): void {
    if (workshopId) this.send('derivacion', { workshop_org_id: workshopId });
  }

  protected diagnose(box: HTMLTextAreaElement): void {
    const text = box.value.trim();
    if (!text || this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    this.http.post(`${this.url()}/diagnosticos`, { text }).subscribe({
      next: () => {
        box.value = '';
        this.sending.set(false);
        this.fleet.incidents.fetch(this.id()).subscribe({ error: () => undefined });
      },
      error: (error: unknown) => this.fail(error),
    });
  }

  protected async addFiles(picker: HTMLInputElement): Promise<void> {
    const files = [...(picker.files ?? [])];
    picker.value = '';
    await Promise.all(files.map((file) => this.upload(file)));
  }

  protected dismiss(upload: Upload): void {
    this.uploads.update((uploads) => uploads.filter((item) => item.name !== upload.name));
  }

  protected who(userId: string, organizationId: string): string {
    return this.workspace.userName(userId) ?? this.workspace.organizationName(organizationId);
  }

  private async upload(file: File): Promise<void> {
    const show = (state: Partial<Upload>) =>
      this.uploads.update((uploads) => [
        ...uploads.filter((item) => item.name !== file.name),
        { name: file.name, fraction: 0, error: '', ...state },
      ]);
    const rejected = rejectReason(file);
    if (rejected) return show({ error: rejected });

    show({});
    try {
      await this.uploader.upload(this.id(), file, (fraction) => show({ fraction }));
      this.dismiss({ name: file.name, fraction: 1, error: '' });
      this.fleet.incidents.fetch(this.id()).subscribe({ error: () => undefined });
    } catch (error) {
      show({ error: errorMessage(error) });
    }
  }

  private send(path: string, body: object): void {
    if (this.sending()) return;
    this.sending.set(true);
    this.error.set('');
    this.http.post<Incident>(`${this.url()}/${path}`, body).subscribe({
      next: (incident) => {
        this.fleet.incidents.put(incident);
        this.sending.set(false);
      },
      error: (error: unknown) => this.fail(error),
    });
  }

  private fail(error: unknown): void {
    this.error.set(errorMessage(error));
    this.sending.set(false);
    // Quizá otra persona lo cambió antes: se muestra cómo está ahora.
    this.fleet.incidents.load();
  }
}
