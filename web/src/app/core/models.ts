export type VehicleStatus = 'AVAILABLE' | 'IN_SERVICE' | 'IN_MAINTENANCE' | 'OUT_OF_SERVICE';

export interface Vehicle {
  id: string;
  plate: string;
  brand: string;
  model: string;
  year: number;
  /** Nulo solo mientras se vincula un vehículo anterior a las sucursales. */
  branch_id: string | null;
  status: VehicleStatus;
}

export interface Branch {
  id: string;
  name: string;
  is_active: boolean;
}

export type UserRole = 'ADMIN' | 'SUPERVISOR' | 'OPERATOR' | 'TECHNICIAN';

export interface User {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
}

export interface Organization {
  id: string;
  name: string;
}

export const VEHICLE_STATUS_LABELS: Record<VehicleStatus, string> = {
  AVAILABLE: 'Disponible',
  IN_SERVICE: 'En lavado',
  IN_MAINTENANCE: 'En taller',
  OUT_OF_SERVICE: 'Fuera de servicio',
};

export const ROLE_LABELS: Record<UserRole, string> = {
  ADMIN: 'Administrador',
  SUPERVISOR: 'Supervisor',
  OPERATOR: 'Operador',
  TECHNICIAN: 'Técnico',
};
