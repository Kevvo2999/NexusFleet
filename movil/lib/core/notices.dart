/// Aviso de un cambio en una orden o un incidente de la empresa.
class Notice {
  const Notice({
    required this.id,
    required this.eventType,
    required this.entityId,
    required this.title,
    required this.body,
    required this.read,
    required this.createdAt,
  });

  factory Notice.fromJson(Map<String, dynamic> json) => Notice(
    id: json['id'] as String,
    eventType: json['event_type'] as String,
    entityId: json['entity_id'] as String,
    title: json['title'] as String,
    body: json['body'] as String,
    read: json['read'] as bool,
    createdAt: DateTime.parse(json['created_at'] as String),
  );

  final String id;
  final String eventType;
  final String entityId;
  final String title;
  final String body;
  final bool read;
  final DateTime createdAt;

  bool get isOrder => eventType.startsWith('orden.');

  Notice asRead() => Notice(
    id: id,
    eventType: eventType,
    entityId: entityId,
    title: title,
    body: body,
    read: true,
    createdAt: createdAt,
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'event_type': eventType,
    'entity_id': entityId,
    'title': title,
    'body': body,
    'read': read,
    'created_at': createdAt.toIso8601String(),
  };
}
