/// Modelos y textos de la app. Los nombres de los campos son los de la API.
library;

enum OrderStatus {
  pending('PENDING', 'Pendiente'),
  accepted('ACCEPTED', 'Aceptada'),
  inProgress('IN_PROGRESS', 'En proceso'),
  completed('COMPLETED', 'Completada'),
  rejected('REJECTED', 'Rechazada'),
  cancelled('CANCELLED', 'Cancelada');

  const OrderStatus(this.code, this.label);

  final String code;
  final String label;

  static OrderStatus parse(String code) =>
      values.firstWhere((status) => status.code == code);

  /// Avance en el recorrido normal, de 0 a 3. Nulo si la orden no se hizo.
  int? get step => switch (this) {
    pending => 0,
    accepted => 1,
    inProgress => 2,
    completed => 3,
    rejected || cancelled => null,
  };

  bool get isClosed =>
      this == completed || this == rejected || this == cancelled;
}

class User {
  const User({
    required this.id,
    required this.organizationId,
    required this.fullName,
    required this.role,
  });

  factory User.fromJson(Map<String, dynamic> json) => User(
    id: json['id'] as String,
    organizationId: json['organization_id'] as String,
    fullName: json['full_name'] as String,
    role: json['role'] as String,
  );

  final String id;
  final String organizationId;
  final String fullName;
  final String role;

  String get roleLabel => switch (role) {
    'ADMIN' => 'Administrador',
    'SUPERVISOR' => 'Supervisor',
    'OPERATOR' => 'Operador',
    _ => 'Técnico',
  };

  Map<String, dynamic> toJson() => {
    'id': id,
    'organization_id': organizationId,
    'full_name': fullName,
    'role': role,
  };
}

/// Lo que se hizo en el vehículo y quién lo hizo.
class Work {
  const Work({
    required this.workerId,
    required this.workerName,
    required this.service,
    required this.color,
    required this.babySeat,
  });

  /// Con los campos planos de la orden. Nulo si aún no se registró.
  static Work? parse(Map<String, dynamic> json) {
    final worker = json['worker_id'] as String?;
    if (worker == null) return null;
    return Work(
      workerId: worker,
      workerName: json['worker_name'] as String? ?? '',
      service: json['service'] as String? ?? '',
      color: json['vehicle_color'] as String? ?? '',
      babySeat: json['has_baby_seat'] as bool? ?? false,
    );
  }

  final String workerId;
  final String workerName;
  final String service;
  final String color;
  final bool babySeat;

  Map<String, dynamic> toJson() => {
    'worker_id': workerId,
    'worker_name': workerName,
    'service': service,
    'vehicle_color': color,
    'has_baby_seat': babySeat,
  };
}

enum SignerType {
  employee('COMPANY_EMPLOYEE', 'Empleado de la empresa'),
  owner('OWNER', 'Propietario');

  const SignerType(this.code, this.label);

  final String code;
  final String label;

  static SignerType parse(String code) =>
      values.firstWhere((type) => type.code == code);
}

/// Quién recibió el vehículo y cuándo.
class Delivery {
  const Delivery({
    required this.signerName,
    required this.signerType,
    required this.at,
  });

  /// Con los campos planos de la orden. Nulo si aún no se entregó.
  static Delivery? parse(Map<String, dynamic> json) {
    final at = json['delivered_at'] as String?;
    if (at == null) return null;
    return Delivery(
      signerName: json['signer_name'] as String,
      signerType: SignerType.parse(json['signer_type'] as String),
      at: DateTime.parse(at),
    );
  }

  final String signerName;
  final SignerType signerType;
  final DateTime at;

  Map<String, dynamic> toJson() => {
    'signer_name': signerName,
    'signer_type': signerType.code,
    'delivered_at': at.toIso8601String(),
  };
}

class Worker {
  const Worker({required this.id, required this.name});

  factory Worker.fromJson(Map<String, dynamic> json) =>
      Worker(id: json['id'] as String, name: json['full_name'] as String);

  final String id;
  final String name;

  Map<String, dynamic> toJson() => {'id': id, 'full_name': name};
}

class Order {
  const Order({
    required this.id,
    required this.vehicleId,
    required this.requesterOrgId,
    required this.providerOrgId,
    required this.type,
    required this.status,
    required this.version,
    required this.notes,
    required this.plate,
    required this.model,
    required this.createdAt,
    required this.updatedAt,
    this.work,
    this.delivery,
  });

  factory Order.fromJson(Map<String, dynamic> json) => Order(
    id: json['id'] as String,
    vehicleId: json['vehicle_id'] as String,
    requesterOrgId: json['requester_org_id'] as String,
    providerOrgId: json['provider_org_id'] as String,
    type: json['type'] as String,
    status: OrderStatus.parse(json['status'] as String),
    version: json['version'] as int,
    notes: json['notes'] as String?,
    plate: json['vehicle_plate'] as String?,
    model: json['vehicle_model'] as String?,
    createdAt: DateTime.parse(json['created_at'] as String),
    updatedAt: DateTime.parse(json['updated_at'] as String),
    work: Work.parse(json),
    delivery: Delivery.parse(json),
  );

  final String id;
  final String vehicleId;
  final String requesterOrgId;
  final String providerOrgId;
  final String type;
  final OrderStatus status;
  final int version;
  final String? notes;
  final String? plate;
  final String? model;
  final DateTime createdAt;
  final DateTime updatedAt;
  final Work? work;
  final Delivery? delivery;

  String get typeLabel => type == 'WASH' ? 'Lavado' : 'Mantenimiento';

  /// Terminada, pero nadie ha firmado que recibió el vehículo.
  bool get awaitsDelivery =>
      status == OrderStatus.completed && delivery == null;

  /// Avance hasta la entrega, de 0 a 4. Nulo si la orden no se hizo.
  int? get progress => delivery != null ? 4 : status.step;

  static const steps = ['Aceptada', 'En proceso', 'Completada', 'Entregada'];

  String get statusLabel => delivery != null
      ? 'Entregada'
      : awaitsDelivery
      ? 'Por entregar'
      : status.label;

  Order copyWith({OrderStatus? status, Work? work, Delivery? delivery}) =>
      Order(
        id: id,
        vehicleId: vehicleId,
        requesterOrgId: requesterOrgId,
        providerOrgId: providerOrgId,
        type: type,
        status: status ?? this.status,
        version: version,
        notes: notes,
        plate: plate,
        model: model,
        createdAt: createdAt,
        updatedAt: updatedAt,
        work: work ?? this.work,
        delivery: delivery ?? this.delivery,
      );

  /// Quien atiende la orden puede registrar el trabajo hasta la entrega.
  bool canRegisterWork(User user) =>
      user.organizationId == providerOrgId &&
      delivery == null &&
      switch (status) {
        OrderStatus.accepted ||
        OrderStatus.inProgress ||
        OrderStatus.completed => true,
        _ => false,
      };

  bool canDeliver(User user) =>
      user.organizationId == providerOrgId && awaitsDelivery && work != null;

  /// Cambios que [user] puede hacer; el primero es el paso normal. Son las
  /// mismas reglas que aplica services-service.
  List<OrderStatus> actionsFor(User user) {
    if (user.organizationId == providerOrgId) {
      return switch (status) {
        OrderStatus.pending => const [
          OrderStatus.accepted,
          OrderStatus.rejected,
        ],
        OrderStatus.accepted => const [OrderStatus.inProgress],
        OrderStatus.inProgress => const [OrderStatus.completed],
        _ => const [],
      };
    }
    final open =
        status == OrderStatus.pending || status == OrderStatus.accepted;
    return open && user.role != 'TECHNICIAN'
        ? const [OrderStatus.cancelled]
        : const [];
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'vehicle_id': vehicleId,
    'requester_org_id': requesterOrgId,
    'provider_org_id': providerOrgId,
    'type': type,
    'status': status.code,
    'version': version,
    'notes': notes,
    'vehicle_plate': plate,
    'vehicle_model': model,
    'created_at': createdAt.toIso8601String(),
    'updated_at': updatedAt.toIso8601String(),
    ...?work?.toJson(),
    ...?delivery?.toJson(),
  };
}
