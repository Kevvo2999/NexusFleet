import { Order, OrderStatus, UserRole } from './models';
import { StatusAction } from '../ui/action-bar';

type OrderAction = StatusAction<OrderStatus>;

const REASON = 'Motivo (opcional). Lo verá la otra empresa.';

const PROVIDER: Partial<Record<OrderStatus, OrderAction[]>> = {
  PENDING: [
    { to: 'ACCEPTED', label: 'Aceptar' },
    { to: 'REJECTED', label: 'Rechazar', stops: true, prompt: REASON },
  ],
  ACCEPTED: [{ to: 'IN_PROGRESS', label: 'Empezar servicio' }],
  IN_PROGRESS: [{ to: 'COMPLETED', label: 'Completar servicio' }],
};

const CANCEL: OrderAction = {
  to: 'CANCELLED',
  label: 'Cancelar orden',
  stops: true,
  prompt: REASON,
};

/** Lo que puede hacer este usuario. El backend aplica las mismas reglas. */
export function orderActions(order: Order, organizationId: string, role: UserRole): OrderAction[] {
  if (organizationId === order.provider_org_id) return PROVIDER[order.status] ?? [];
  const cancellable = order.status === 'PENDING' || order.status === 'ACCEPTED';
  return cancellable && role !== 'TECHNICIAN' ? [CANCEL] : [];
}
