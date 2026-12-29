/// Modelos y textos de los incidentes.
library;

import 'dart:typed_data';

enum IncidentKind {
  mechanical('MECHANICAL_FAILURE', 'Falla mecánica'),
  damage('DAMAGE', 'Daño'),
  accident('ACCIDENT', 'Accidente'),
  theft('THEFT', 'Robo'),
  other('OTHER', 'Otro');

  const IncidentKind(this.code, this.label);

  final String code;
  final String label;

  static IncidentKind parse(String code) =>
      values.firstWhere((kind) => kind.code == code);
}

enum Severity {
  low('LOW', 'Baja'),
  medium('MEDIUM', 'Media'),
  high('HIGH', 'Alta'),
  critical('CRITICAL', 'Crítica');

  const Severity(this.code, this.label);

  final String code;
  final String label;

  /// El vehículo queda fuera de servicio hasta cerrar el incidente.
  bool get blocksVehicle => this == high || this == critical;

  static Severity parse(String code) =>
      values.firstWhere((severity) => severity.code == code);
}

enum IncidentStatus {
  reported('REPORTED', 'Reportado'),
  inReview('IN_REVIEW', 'En revisión'),
  resolved('RESOLVED', 'Resuelto'),
  closed('CLOSED', 'Cerrado'),
  dismissed('DISMISSED', 'Descartado');

  const IncidentStatus(this.code, this.label);

  final String code;
  final String label;

  bool get isFinal => this == closed || this == dismissed;
  bool get isOpen => this == reported || this == inReview;

  /// El paso que da quien lo atiende. Cerrarlo corresponde a la empresa dueña.
  IncidentStatus? get next => switch (this) {
    reported => inReview,
    inReview => resolved,
    _ => null,
  };

  static IncidentStatus parse(String code) =>
      values.firstWhere((status) => status.code == code);
}

class Incident {
  const Incident({
    required this.id,
    required this.plate,
    required this.kind,
    required this.severity,
    required this.status,
    required this.title,
    required this.description,
    required this.version,
    required this.createdAt,
  });

  factory Incident.fromJson(Map<String, dynamic> json) => Incident(
    id: json['id'] as String,
    plate: json['plate'] as String,
    kind: IncidentKind.parse(json['type'] as String),
    severity: Severity.parse(json['severity'] as String),
    status: IncidentStatus.parse(json['status'] as String),
    title: json['title'] as String,
    description: json['description'] as String,
    version: json['version'] as int,
    createdAt: DateTime.parse(json['created_at'] as String),
  );

  final String id;
  final String plate;
  final IncidentKind kind;
  final Severity severity;
  final IncidentStatus status;
  final String title;
  final String description;
  final int version;
  final DateTime createdAt;

  Incident withStatus(IncidentStatus next) => Incident(
    id: id,
    plate: plate,
    kind: kind,
    severity: severity,
    status: next,
    title: title,
    description: description,
    version: version,
    createdAt: createdAt,
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'plate': plate,
    'type': kind.code,
    'severity': severity.code,
    'status': status.code,
    'title': title,
    'description': description,
    'version': version,
    'created_at': createdAt.toIso8601String(),
  };
}

/// Foto o video elegido en el teléfono.
class MediaFile {
  const MediaFile({
    required this.id,
    required this.name,
    required this.contentType,
    required this.size,
    required this.sha256,
  });

  factory MediaFile.fromJson(Map<String, dynamic> json) => MediaFile(
    id: json['id'] as String,
    name: json['filename'] as String,
    contentType: json['content_type'] as String,
    size: json['size_bytes'] as int,
    sha256: json['sha256'] as String,
  );

  static const maxBytes = 50 * 1024 * 1024;

  final String id;
  final String name;
  final String contentType;
  final int size;
  final String sha256;

  bool get isVideo => contentType.startsWith('video/');

  Map<String, dynamic> toJson() => {
    'id': id,
    'filename': name,
    'content_type': contentType,
    'size_bytes': size,
    'sha256': sha256,
  };
}

/// Evidencia ya guardada en el servidor.
class Evidence {
  Evidence.fromJson(Map<String, dynamic> json, {required this.url})
    : id = json['id'] as String,
      name = json['filename'] as String,
      isVideo = (json['content_type'] as String).startsWith('video/');

  final String id;
  final String name;
  final bool isVideo;

  /// Enlace temporal: dura 10 minutos.
  final Uri url;
}

class Diagnosis {
  Diagnosis.fromJson(Map<String, dynamic> json)
    : text = json['text'] as String,
      createdAt = DateTime.parse(json['created_at'] as String);

  final String text;
  final DateTime createdAt;
}

/// Tipo real del archivo según su contenido. El nombre y el tipo que informa el
/// teléfono no siempre coinciden. Nulo si la API no lo admite.
String? mediaType(Uint8List bytes) {
  bool at(int offset, String text) {
    if (bytes.length < offset + text.length) return false;
    for (var i = 0; i < text.length; i++) {
      if (bytes[offset + i] != text.codeUnitAt(i)) return false;
    }
    return true;
  }

  if (bytes.length > 2 && bytes[0] == 0xFF && bytes[1] == 0xD8) {
    return 'image/jpeg';
  }
  if (at(1, 'PNG')) return 'image/png';
  if (at(0, 'RIFF') && at(8, 'WEBP')) return 'image/webp';
  if (!at(4, 'ftyp')) return null;
  if (at(8, 'qt  ')) return 'video/quicktime';
  if (at(8, 'hei') || at(8, 'hev') || at(8, 'mif1')) return 'image/heic';
  return at(8, 'avif') ? null : 'video/mp4';
}
