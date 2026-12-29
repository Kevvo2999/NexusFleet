import 'models.dart';

/// Cambio de una orden hecho en el teléfono que el servidor aún no confirma.
sealed class PendingChange {
  const PendingChange({
    required this.orderId,
    required this.plate,
    required this.madeAt,
  });

  factory PendingChange.fromJson(Map<String, dynamic> json) {
    final orderId = json['order_id'] as String;
    final plate = json['plate'] as String?;
    final madeAt = DateTime.parse(json['made_at'] as String);
    return switch (json['kind']) {
      'work' => WorkChange(
        orderId: orderId,
        plate: plate,
        madeAt: madeAt,
        work: Work.parse(json)!,
      ),
      'delivery' => DeliveryChange(
        orderId: orderId,
        plate: plate,
        madeAt: madeAt,
        signerName: json['signer_name'] as String,
        signerType: SignerType.parse(json['signer_type'] as String),
        signature: json['signature_png'] as String,
      ),
      // Los cambios guardados por la primera versión no tienen `kind`.
      _ => StatusChange(
        orderId: orderId,
        plate: plate,
        madeAt: madeAt,
        to: OrderStatus.parse(json['to_status'] as String),
        comment: json['comment'] as String?,
      ),
    };
  }

  final String orderId;
  final String? plate;
  final DateTime madeAt;

  /// La orden como se verá cuando el servidor acepte el cambio.
  Order applyTo(Order order);

  /// Qué no se pudo hacer, para explicarlo si el servidor lo rechaza.
  String get failure;

  Map<String, dynamic> toJson() => {
    'order_id': orderId,
    'plate': plate,
    'made_at': madeAt.toIso8601String(),
  };
}

class StatusChange extends PendingChange {
  const StatusChange({
    required super.orderId,
    required super.plate,
    required super.madeAt,
    required this.to,
    this.comment,
  });

  final OrderStatus to;
  final String? comment;

  @override
  Order applyTo(Order order) => order.copyWith(status: to);

  @override
  String get failure =>
      'No se pudo marcar ${plate ?? 'la orden'} como '
      '${to.label.toLowerCase()}.';

  @override
  Map<String, dynamic> toJson() => {
    ...super.toJson(),
    'to_status': to.code,
    'comment': comment,
  };
}

class WorkChange extends PendingChange {
  const WorkChange({
    required super.orderId,
    required super.plate,
    required super.madeAt,
    required this.work,
  });

  final Work work;

  @override
  Order applyTo(Order order) => order.copyWith(work: work);

  @override
  String get failure => 'No se guardó el trabajo de ${plate ?? 'la orden'}.';

  @override
  Map<String, dynamic> toJson() => {
    ...super.toJson(),
    ...work.toJson(),
    'kind': 'work',
  };
}

class DeliveryChange extends PendingChange {
  const DeliveryChange({
    required super.orderId,
    required super.plate,
    required super.madeAt,
    required this.signerName,
    required this.signerType,
    required this.signature,
  });

  final String signerName;
  final SignerType signerType;

  /// PNG en base64. Debe enviarse siempre igual: así el servidor reconoce un
  /// reintento de la misma entrega.
  final String signature;

  @override
  Order applyTo(Order order) => order.copyWith(
    delivery: Delivery(
      signerName: signerName,
      signerType: signerType,
      at: madeAt,
    ),
  );

  @override
  String get failure => 'No se registró la entrega de ${plate ?? 'la orden'}.';

  @override
  Map<String, dynamic> toJson() => {
    ...super.toJson(),
    'kind': 'delivery',
    'signer_name': signerName,
    'signer_type': signerType.code,
    'signature_png': signature,
  };
}
