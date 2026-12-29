import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:nexus_movil/data/media_store.dart';

const me = 'usr-1';
const washOrg = 'org-lavadero';
const rentalOrg = 'org-renta';

Map<String, dynamic> orderJson({
  String id = 'ord-1',
  String status = 'PENDING',
  int version = 1,
}) => {
  'id': id,
  'vehicle_id': 'veh-1',
  'requester_org_id': rentalOrg,
  'provider_org_id': washOrg,
  'type': 'WASH',
  'status': status,
  'version': version,
  'notes': 'Interior y exterior',
  'vehicle_plate': 'PDA-1042',
  'vehicle_model': 'Kia Sportage',
  'created_at': '2026-12-28T20:00:00Z',
  'updated_at': '2026-12-28T20:00:00Z',
};

http.Response reply(Object body, [int status = 200]) => http.Response.bytes(
  utf8.encode(jsonEncode(body)),
  status,
  headers: {'content-type': 'application/json'},
);

Map<String, dynamic> incidentJson({
  String id = 'inc-1',
  String status = 'REPORTED',
  int version = 1,
}) => {
  'id': id,
  'plate': 'PDA-1042',
  'type': 'MECHANICAL_FAILURE',
  'severity': 'HIGH',
  'status': status,
  'title': 'Fuga de aceite',
  'description': 'Bajo el motor',
  'version': version,
  'created_at': '2026-12-28T20:00:00Z',
};

class MemoryMedia implements MediaStore {
  final Map<String, Uint8List> files = {};

  @override
  Future<void> put(String id, Uint8List bytes) async => files[id] = bytes;
  @override
  Future<Uint8List?> get(String id) async => files[id];
  @override
  Future<void> delete(String id) async => files.remove(id);
}

/// Backend de mentira con la misma máquina de estados que services-service.
class FakeBackend {
  FakeBackend([List<Map<String, dynamic>>? orders]) {
    for (final order in orders ?? [orderJson()]) {
      this.orders[order['id'] as String] = order;
    }
  }

  final Map<String, Map<String, dynamic>> orders = {};
  final List<String> log = [];

  final Map<String, Map<String, dynamic>> incidents = {};
  final Map<String, String> _keys = {};
  final List<String> uploads = [];

  bool down = false;
  bool storageDown = false;

  /// Aplica el siguiente cambio, pero la respuesta no llega al teléfono.
  bool loseNextReply = false;
  bool rejectSession = false;

  static const _next = {
    'PENDING': ['ACCEPTED', 'REJECTED', 'CANCELLED'],
    'ACCEPTED': ['IN_PROGRESS', 'CANCELLED'],
    'IN_PROGRESS': ['COMPLETED'],
  };

  Future<http.Response> call(http.Request request) async {
    if (down) throw http.ClientException('sin red');
    final path = request.url.path;
    if (path == '/v1/auth/refresh' || path == '/v1/auth/login') {
      return rejectSession
          ? reply({'detail': 'Email o contraseña incorrectos.'}, 401)
          : reply({'access_token': 'acceso', 'refresh_token': 'renovar'});
    }
    if (path.startsWith('/objetos/')) {
      if (storageDown) return http.Response('<html>502</html>', 502);
      uploads.add(request.url.toString());
      return http.Response('', 200);
    }
    if (request.headers['Authorization'] != 'Bearer acceso') {
      return reply({'detail': 'Falta el token de acceso.'}, 401);
    }
    if (path == '/v1/usuarios/yo') {
      return reply({
        'id': me,
        'organization_id': washOrg,
        'full_name': 'Luis Mora',
        'role': 'OPERATOR',
      });
    }
    if (path.startsWith('/v1/organizaciones/')) {
      return reply({'id': rentalOrg, 'name': 'RentCar Ecuador'});
    }
    if (path.startsWith('/v1/incidentes')) return _incident(request, path);
    if (path == '/v1/trabajadores') {
      return reply([
        {'id': 'wrk-1', 'full_name': 'Pedro Ruiz', 'is_active': true},
        {'id': 'wrk-2', 'full_name': 'Rosa Paz', 'is_active': true},
      ]);
    }
    if (path.startsWith('/v1/notificaciones')) return _notice(request, path);
    if (path == '/v1/ordenes') return reply(orders.values.toList());

    final id = request.url.pathSegments[2];
    final order = orders[id]!;
    if (path.endsWith('/firma')) {
      return http.Response.bytes(
        base64Decode(order['signature_png'] as String),
        200,
        headers: {'content-type': 'image/png'},
      );
    }
    if (path.endsWith('/entrega') && storageDown) {
      return reply({'detail': 'No se pudo guardar la firma.'}, 503);
    }
    if (path.endsWith('/trabajo') || path.endsWith('/entrega')) {
      return _finish(id, order, request);
    }
    if (!path.endsWith('/transicion')) return reply(order);

    final to = (jsonDecode(request.body) as Map)['to_status'] as String;
    if (!(_next[order['status']] ?? const []).contains(to)) {
      return reply({
        'detail': 'Transición no permitida: ${order['status']} → $to.',
      }, 409);
    }
    log.add('$id:$to');
    orders[id] = {
      ...order,
      'status': to,
      'version': (order['version'] as int) + 1,
    };
    if (loseNextReply) {
      loseNextReply = false;
      throw http.ClientException('se cortó la conexión');
    }
    return reply(orders[id]!);
  }

  final List<Map<String, dynamic>> notices = [];

  /// Trabajo y entrega: repetir los mismos datos no cambia nada.
  http.Response _finish(
    String id,
    Map<String, dynamic> order,
    http.Request request,
  ) {
    final data = jsonDecode(request.body) as Map<String, dynamic>;
    final delivery = request.url.path.endsWith('/entrega');
    if (data.entries.every((field) => order[field.key] == field.value)) {
      return reply(order);
    }
    if (order['delivered_at'] != null) {
      return reply({'detail': 'El vehículo ya fue entregado.'}, 409);
    }
    if (delivery && order['worker_id'] == null) {
      return reply({
        'detail': 'Antes de entregar, registra quién hizo el trabajo.',
      }, 409);
    }
    log.add('$id:${delivery ? 'entrega' : 'trabajo'}');
    orders[id] = {
      ...order,
      ...data,
      if (delivery) 'delivered_at': '2026-12-28T22:00:00Z',
      if (!delivery) 'worker_name': 'Pedro Ruiz',
      'version': (order['version'] as int) + 1,
    };
    if (loseNextReply) {
      loseNextReply = false;
      throw http.ClientException('se cortó la conexión');
    }
    return reply(orders[id]!);
  }

  void addNotice(String id, {String type = 'orden.creada'}) =>
      notices.insert(0, {
        'id': id,
        'event_type': type,
        'entity_id': 'ord-1',
        'title': 'Nueva solicitud de lavado',
        'body': 'PDA-1042: esperando tu respuesta.',
        'read': false,
        'created_at': '2026-12-28T20:00:00Z',
      });

  http.Response _notice(http.Request request, String path) {
    if (request.method == 'GET') {
      return reply({
        'notifications': notices,
        'unread': notices.where((notice) => notice['read'] == false).length,
        'next_before': null,
      });
    }
    for (final notice in notices) {
      if (path.endsWith('/leidas') || path.contains('/${notice['id']}/')) {
        notice['read'] = true;
      }
    }
    log.add(path.substring('/v1/notificaciones/'.length));
    return http.Response('', 204);
  }

  http.Response _incident(http.Request request, String path) {
    if (request.method == 'GET') {
      return reply({'incidents': incidents.values.toList()});
    }
    if (path.endsWith('/evidencias')) {
      final file = jsonDecode(request.body) as Map;
      return reply({
        'evidence': {'id': 'evd-1'},
        'upload': {
          'url':
              'http://localhost:9000/nexus-evidencias/org/blobs/'
              '${file['sha256']}.jpg?X-Amz-Signature=abc',
          'headers': {'Content-Type': file['content_type']},
        },
      }, 201);
    }
    if (path.endsWith('/confirmacion')) return reply({'status': 'READY'});

    // Con la misma clave devuelve lo ya hecho, como incidents-service.
    final key = request.headers['Idempotency-Key'];
    var id = _keys[key];
    if (id == null) {
      if (path == '/v1/incidentes') {
        id = 'inc-${incidents.length + 1}';
        incidents[id] = incidentJson(id: id);
        log.add('reporte');
      } else {
        id = request.url.pathSegments[2];
        final body = jsonDecode(request.body) as Map<String, dynamic>;
        final old = incidents[id]!;
        final version = (old['version'] as int) + 1;
        incidents[id] = {
          ...old,
          'status': ?body['to_status'],
          'version': version,
        };
        log.add('$id:${body['to_status'] ?? body['text']}');
      }
      if (key != null) _keys[key] = id;
    }
    if (loseNextReply) {
      loseNextReply = false;
      throw http.ClientException('se cortó la conexión');
    }
    return reply(incidents[id]!, 201);
  }
}
