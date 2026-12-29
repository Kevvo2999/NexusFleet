/** Todo lo que cambia en vivo lleva versión: gana siempre la más alta. */
export interface Versioned {
  id: string;
  version: number;
}

export type VehicleStatus = 'AVAILABLE' | 'IN_SERVICE' | 'IN_MAINTENANCE' | 'OUT_OF_SERVICE';

export interface Vehicle extends Versioned {
  plate: string;
  brand: string;
  model: string;
  year: number;
  /** Nulo solo mientras se vincula un vehículo anterior a las sucursales. */
  branch_id: string | null;
  status: VehicleStatus;
  created_at: string;
}

export type OrderType = 'WASH' | 'MAINTENANCE';
export type OrderStatus =
  'PENDING' | 'ACCEPTED' | 'IN_PROGRESS' | 'COMPLETED' | 'REJECTED' | 'CANCELLED';

export interface Order extends Versioned {
  vehicle_id: string;
  requester_org_id: string;
  provider_org_id: string;
  type: OrderType;
  status: OrderStatus;
  notes: string | null;
  vehicle_plate: string | null;
  vehicle_model: string | null;
  vehicle_color: string | null;
  has_baby_seat: boolean | null;
  service: string | null;
  worker_id: string | null;
  worker_name: string | null;
  signer_name: string | null;
  signer_type: 'COMPANY_EMPLOYEE' | 'OWNER' | null;
  delivered_at: string | null;
  created_at: string;
  updated_at: string;
}

export type IncidentType = 'DAMAGE' | 'MECHANICAL_FAILURE' | 'ACCIDENT' | 'THEFT' | 'OTHER';
export type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type IncidentStatus = 'REPORTED' | 'IN_REVIEW' | 'RESOLVED' | 'CLOSED' | 'DISMISSED';

export interface Incident extends Versioned {
  vehicle_id: string;
  plate: string;
  order_id: string | null;
  owner_org_id: string;
  provider_org_id: string | null;
  workshop_org_id: string | null;
  reported_by_org_id: string;
  reported_by: string;
  type: IncidentType;
  severity: Severity;
  status: IncidentStatus;
  title: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface StatusChange<S extends string> {
  from_status: S;
  to_status: S;
  changed_by: string;
  /** Solo lo informan los incidentes. */
  changed_by_org_id?: string;
  changed_at: string;
  comment?: string | null;
}

export interface Branch {
  id: string;
  name: string;
  is_active: boolean;
}

/** Hace los trabajos de un lavadero o taller. No tiene cuenta. */
export interface Worker {
  id: string;
  full_name: string;
  is_active: boolean;
}

export type UserRole = 'ADMIN' | 'SUPERVISOR' | 'OPERATOR' | 'TECHNICIAN';

export interface User {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
}

export type OrganizationType = 'RENTAL' | 'FLEET_OPERATOR' | 'WASH_CENTER' | 'WORKSHOP';

export interface Organization {
  id: string;
  name: string;
  type: OrganizationType;
}

export interface Link {
  id: string;
  requester_org_id: string;
  provider_org_id: string;
  status: 'ACTIVE' | 'INACTIVE';
  created_at: string;
}

export const VEHICLE_STATUS_LABELS: Record<VehicleStatus, string> = {
  AVAILABLE: 'Disponible',
  IN_SERVICE: 'En lavado',
  IN_MAINTENANCE: 'En taller',
  OUT_OF_SERVICE: 'Fuera de servicio',
};

export const ORDER_TYPE_LABELS: Record<OrderType, string> = {
  WASH: 'Lavado',
  MAINTENANCE: 'Mantenimiento',
};

export const ORDER_STATUS_LABELS: Record<OrderStatus, string> = {
  PENDING: 'Pendiente',
  ACCEPTED: 'Aceptada',
  IN_PROGRESS: 'En proceso',
  COMPLETED: 'Completada',
  REJECTED: 'Rechazada',
  CANCELLED: 'Cancelada',
};

export const INCIDENT_TYPE_LABELS: Record<IncidentType, string> = {
  DAMAGE: 'Daño',
  MECHANICAL_FAILURE: 'Falla mecánica',
  ACCIDENT: 'Accidente',
  THEFT: 'Robo',
  OTHER: 'Otro',
};

export const SEVERITY_LABELS: Record<Severity, string> = {
  LOW: 'Baja',
  MEDIUM: 'Media',
  HIGH: 'Alta',
  CRITICAL: 'Crítica',
};

export const INCIDENT_STATUS_LABELS: Record<IncidentStatus, string> = {
  REPORTED: 'Reportado',
  IN_REVIEW: 'En revisión',
  RESOLVED: 'Resuelto',
  CLOSED: 'Cerrado',
  DISMISSED: 'Descartado',
};

export const ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: 'Administrador',
  SUPERVISOR: 'Supervisor',
  OPERATOR: 'Operador',
  TECHNICIAN: 'Técnico',
};

export const ORGANIZATION_TYPE_LABELS: Record<OrganizationType, string> = {
  RENTAL: 'Renta de vehículos',
  FLEET_OPERATOR: 'Operadora de flotas',
  WASH_CENTER: 'Centro de lavado',
  WORKSHOP: 'Taller mecánico',
};

/** Órdenes que todavía ocupan al vehículo. */
export const isActiveOrder = (order: Order) =>
  order.status === 'PENDING' || order.status === 'ACCEPTED' || order.status === 'IN_PROGRESS';

export const isOpenIncident = (incident: Incident) =>
  incident.status !== 'CLOSED' && incident.status !== 'DISMISSED';
