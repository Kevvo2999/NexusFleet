import { Order, UserRole } from './models';

/** Completada, pero el vehículo sigue en el lavadero o taller. */
export const awaitsDelivery = (order: Order) => order.status === 'COMPLETED' && !order.delivered_at;

export type WorkStep = 'register' | 'deliver' | 'correct';

/** Lo que puede hacer el proveedor con el trabajo. El backend aplica las mismas reglas. */
export function workSteps(order: Order, organizationId: string, role: UserRole): WorkStep[] {
  if (organizationId !== order.provider_org_id) return [];
  if (order.delivered_at) return role === 'ADMIN' || role === 'SUPERVISOR' ? ['correct'] : [];
  if (!['ACCEPTED', 'IN_PROGRESS', 'COMPLETED'].includes(order.status)) return [];
  return awaitsDelivery(order) && order.worker_id ? ['deliver', 'register'] : ['register'];
}
