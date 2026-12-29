import {
  INCIDENT_STATUS_LABELS,
  IncidentStatus,
  ORDER_STATUS_LABELS,
  ORDER_TYPE_LABELS,
  OrderStatus,
  OrderType,
  VEHICLE_STATUS_LABELS,
  VehicleStatus,
} from './models';
import { DomainEvent } from './realtime';

export interface Activity {
  id: string;
  time: string;
  plate: string;
  text: string;
  /** Estado que da color a la línea. */
  status: string;
  link: string[];
}

const ROUTES = { orden: '/ordenes', vehiculo: '/vehiculos', incidente: '/incidentes' };

/** Cuenta un evento de dominio como lo diría una persona. */
export function describe(event: DomainEvent): Activity {
  const data = event.data as Record<string, string | undefined>;
  const status = data['to_status'] ?? data['status'] ?? '';
  return {
    id: event.id,
    time: event.time,
    plate: data['plate'] ?? '',
    text: sentence(event.type, data, status),
    status,
    link: [ROUTES[event.entity], event.entity_id],
  };
}

function sentence(type: string, data: Record<string, string | undefined>, status: string): string {
  const order = ORDER_TYPE_LABELS[data['type'] as OrderType];
  switch (type) {
    case 'vehiculo.registrado':
      return 'Vehículo registrado';
    case 'vehiculo.actualizado':
      return 'Datos del vehículo actualizados';
    case 'vehiculo.estado-cambiado':
      return VEHICLE_STATUS_LABELS[status as VehicleStatus];
    case 'orden.creada':
      return `${order}: orden solicitada`;
    case 'orden.estado-cambiado':
      return `${order}: orden ${ORDER_STATUS_LABELS[status as OrderStatus]?.toLowerCase()}`;
    case 'orden.trabajo-registrado':
      return `${order}: trabajo registrado`;
    case 'orden.entregada':
      return `${order}: vehículo entregado con firma`;
    case 'orden.corregida':
      return `${order}: entrega corregida`;
    case 'incidente.reportado':
      return `Incidente reportado: ${data['title']}`;
    case 'incidente.derivado':
      return `Incidente derivado a un taller: ${data['title']}`;
    case 'incidente.estado-cambiado':
      return `Incidente ${INCIDENT_STATUS_LABELS[status as IncidentStatus]?.toLowerCase()}: ${data['title']}`;
    case 'incidente.diagnostico-agregado':
      return `Nuevo diagnóstico: ${data['title']}`;
    case 'incidente.evidencia-agregada':
      return `Nueva foto o video: ${data['title']}`;
    default:
      return type;
  }
}
