import { ORDER_STATUS_LABELS, Order } from './models';
import { awaitsDelivery } from './work';

/** Cómo se muestra una orden: completada se divide según si el vehículo ya se entregó. */
export function orderState(order: Order): { status: string; label: string } {
  if (awaitsDelivery(order)) return { status: 'TO_DELIVER', label: 'Por entregar' };
  if (order.delivered_at) return { status: 'COMPLETED', label: 'Entregada' };
  return { status: order.status, label: ORDER_STATUS_LABELS[order.status] };
}
