import { StatusAction } from '../ui/action-bar';
import { Incident, IncidentStatus, UserRole } from './models';

type IncidentAction = StatusAction<IncidentStatus>;

const isManager = (role: UserRole) => role === 'ADMIN' || role === 'SUPERVISOR';

/** Lo que puede hacer este usuario. El backend aplica las mismas reglas. */
export function incidentActions(
  incident: Incident,
  organizationId: string,
  role: UserRole,
): IncidentAction[] {
  const owner = organizationId === incident.owner_org_id && isManager(role);
  const actions: IncidentAction[] = [];
  if (isManager(role) || role === 'TECHNICIAN') {
    if (incident.status === 'REPORTED') {
      actions.push({ to: 'IN_REVIEW', label: 'Empezar revisión' });
    } else if (incident.status === 'IN_REVIEW') {
      actions.push({
        to: 'RESOLVED',
        label: 'Marcar como resuelto',
        prompt: 'Qué se hizo (opcional)',
      });
    }
  }
  if (owner && incident.status === 'RESOLVED') {
    actions.push(
      { to: 'CLOSED', label: 'Cerrar incidente' },
      {
        to: 'IN_REVIEW',
        label: 'Reabrir',
        stops: true,
        prompt: 'Qué falta por resolver (opcional)',
      },
    );
  }
  if (owner && (incident.status === 'REPORTED' || incident.status === 'IN_REVIEW')) {
    actions.push({ to: 'DISMISSED', label: 'Descartar', stops: true, prompt: 'Motivo (opcional)' });
  }
  return actions;
}
