import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:uuid/uuid.dart';

import '../core/api.dart';
import '../core/incidents.dart';
import '../core/models.dart';
import 'media_store.dart';
import 'sync_store.dart';

enum _Kind { report, transition, diagnosis }

/// Operación hecha en el teléfono que falta enviar. [key] es la clave de
/// idempotencia: se repite en cada reintento para no duplicar el efecto.
class IncidentTask {
  IncidentTask._(this._kind, this.key, this.plate, this._body, this.files)
    : madeAt = DateTime.now();

  IncidentTask.fromJson(Map<String, dynamic> json)
    : _kind = _Kind.values.byName(json['kind'] as String),
      key = json['key'] as String,
      plate = json['plate'] as String,
      _body = json['body'] as Map<String, dynamic>,
      incidentId = json['incident_id'] as String?,
      _sent = json['sent'] as bool,
      madeAt = DateTime.parse(json['made_at'] as String),
      files = [
        for (final file in json['files'] as List)
          MediaFile.fromJson(file as Map<String, dynamic>),
      ];

  final _Kind _kind;
  final String key;
  final String plate;
  final Map<String, dynamic> _body;
  final DateTime madeAt;

  /// Archivos que faltan subir.
  final List<MediaFile> files;

  /// Nulo mientras el reporte no exista en el servidor.
  String? incidentId;
  bool _sent = false;

  /// Reporte que todavía no llega al servidor.
  bool get isNewReport => _kind == _Kind.report && !_sent;
  String get title => _body['title'] as String;
  Severity get severity => Severity.parse(_body['severity'] as String);

  Map<String, dynamic> toJson() => {
    'kind': _kind.name,
    'key': key,
    'plate': plate,
    'body': _body,
    'incident_id': incidentId,
    'sent': _sent,
    'made_at': madeAt.toIso8601String(),
    'files': files,
  };
}

/// Incidentes en los que participa la empresa y su cola sin conexión.
///
/// Primero se envían los datos y después los archivos: si el almacenamiento
/// está caído, el reporte se registra igual y los archivos esperan en el
/// teléfono (Tabla 11 del diseño).
class IncidentsStore extends SyncStore {
  IncidentsStore(
    this._api,
    super.prefs,
    this._user,
    this._media, {
    super.random,
  }) {
    _tasks = readList(_tasksKey, IncidentTask.fromJson);
    for (final incident in readList(_cacheKey, Incident.fromJson)) {
      _server[incident.id] = incident;
    }
  }

  final Api _api;
  final User _user;
  final MediaStore _media;

  final Map<String, Incident> _server = {};
  late final List<IncidentTask> _tasks;
  bool _sending = false;
  int _loads = 0;

  String get _tasksKey => 'incident-tasks.${_user.id}';
  String get _cacheKey => 'incidents.${_user.id}';

  @override
  int get waitingCount => _tasks.length;
  bool get hasCache => _server.isNotEmpty;

  /// Reportes que todavía no llegan al servidor, del más reciente al más antiguo.
  List<IncidentTask> get newReports =>
      _tasks.where((task) => task.isNewReport).toList().reversed.toList();

  List<Incident> get incidents {
    final result = [for (final id in _server.keys) incident(id)!];
    // Los identificadores inc- son UUID v7: ordenan por tiempo.
    result.sort((a, b) => b.id.compareTo(a.id));
    return result;
  }

  Incident? incident(String id) {
    final last = _of(id).where((t) => t._kind == _Kind.transition).lastOrNull;
    final saved = _server[id];
    return last == null
        ? saved
        : saved?.withStatus(
            IncidentStatus.parse(last._body['to_status'] as String),
          );
  }

  Iterable<IncidentTask> _of(String id) =>
      _tasks.where((task) => task.incidentId == id);

  bool isWaiting(String id) => _of(id).isNotEmpty;
  int filesWaiting(String id) =>
      _of(id).fold(0, (total, task) => total + task.files.length);

  /// Diagnósticos escritos en el teléfono que falta enviar.
  List<String> newDiagnoses(String id) => [
    for (final task in _of(id))
      if (task._kind == _Kind.diagnosis) task._body['text'] as String,
  ];

  bool get canAttend => _user.role != 'OPERATOR';

  Future<void> report({
    required Order order,
    required IncidentKind kind,
    required Severity severity,
    required String title,
    required String description,
    required List<(MediaFile, Uint8List)> files,
  }) async {
    for (final (file, bytes) in files) {
      await _media.put(file.id, bytes);
    }
    await _add(
      IncidentTask._(
        _Kind.report,
        newId(),
        order.plate ?? '',
        {
          'vehicle_id': order.vehicleId,
          'order_id': order.id,
          'type': kind.code,
          'severity': severity.code,
          'title': title,
          'description': description,
        },
        [for (final (file, _) in files) file],
      ),
    );
  }

  Future<void> advance(Incident incident, IncidentStatus to) => _add(
    IncidentTask._(_Kind.transition, newId(), incident.plate, {
      'to_status': to.code,
    }, [])..incidentId = incident.id,
  );

  Future<void> diagnose(Incident incident, String text) => _add(
    IncidentTask._(_Kind.diagnosis, newId(), incident.plate, {'text': text}, [])
      ..incidentId = incident.id,
  );

  static String newId() => const Uuid().v7();

  Future<List<Evidence>> evidences(String id) async => [
    for (final row
        in await _api.get('/v1/incidentes/$id/evidencias') as List<dynamic>)
      if ((row as Map<String, dynamic>)['status'] == 'READY')
        Evidence.fromJson(
          row,
          url: _api.objectUrl(row['download_url'] as String),
        ),
  ];

  Future<List<Diagnosis>> diagnoses(String id) async => [
    for (final row
        in await _api.get('/v1/incidentes/$id/diagnosticos') as List<dynamic>)
      Diagnosis.fromJson(row as Map<String, dynamic>),
  ];

  /// Borra lo guardado, salvo la cola y sus archivos, para no perder trabajo.
  Future<void> clearCache() => prefs.remove(_cacheKey);

  @override
  Future<void> refresh() async {
    await _send();
    await _load();
    // Con la red bien pero el almacenamiento caído, los archivos se reintentan.
    if (_tasks.isNotEmpty && !_sending) retryLater();
  }

  /// Termina cuando la operación queda guardada; el envío sigue por su cuenta.
  Future<void> _add(IncidentTask task) async {
    _tasks.add(task);
    notify();
    await _saveTasks();
    unawaited(refresh());
  }

  Future<void> _load() async {
    final load = ++_loads;
    try {
      final page = await _api.get('/v1/incidentes?limit=100') as Map;
      if (disposed || load != _loads) return;
      final known = Map.of(_server);
      _server.clear();
      for (final row in page['incidents'] as List) {
        final incident = Incident.fromJson(row as Map<String, dynamic>);
        final previous = known[incident.id];
        _server[incident.id] =
            previous != null && previous.version > incident.version
            ? previous
            : incident;
      }
      loadedOnce = true;
      goOnline();
      await _saveCache();
    } on OfflineException catch (exception) {
      if (load == _loads) goOffline(exception.toString());
    } on ApiException catch (exception) {
      if (load != _loads) return;
      if (exception.isTemporary) return goOffline(exception.message);
      error = exception.message;
      notify();
    }
  }

  Future<void> _send() async {
    if (_sending) return;
    _sending = true;
    try {
      if (await _sendData()) await _sendFiles();
    } on OfflineException catch (exception) {
      goOffline(exception.toString());
    } finally {
      _sending = false;
    }
  }

  /// Falso si hay que detenerse: sin sesión o con una falla pasajera.
  Future<bool> _sendData() async {
    // Se relee en cada vuelta: puede entrar otra operación mientras se envía.
    IncidentTask? next() => _tasks.where((task) => !task._sent).firstOrNull;
    for (var task = next(); task != null && !disposed; task = next()) {
      try {
        await _sendTask(task);
        task._sent = true;
        if (task.files.isEmpty) _tasks.remove(task);
      } on ApiException catch (exception) {
        if (exception.isTemporary) {
          goOffline(exception.message);
          return false;
        }
        if (exception.status == 401) return false;
        rejected = '${_describe(task)} ${exception.message}';
        await _discard(task);
      }
      goOnline();
      await _saveTasks();
      await _saveCache();
    }
    return !disposed;
  }

  Future<void> _sendTask(IncidentTask task) async {
    final path = '/v1/incidentes/${task.incidentId}';
    switch (task._kind) {
      case _Kind.report:
        final created = await _api.post(
          '/v1/incidentes',
          task._body,
          idempotencyKey: task.key,
        );
        task.incidentId = _apply(created).id;
      case _Kind.transition:
        // Repetir un cambio ya aplicado devuelve el mismo resultado.
        _apply(await _api.post('$path/transicion', task._body));
      case _Kind.diagnosis:
        await _api.post(
          '$path/diagnosticos',
          task._body,
          idempotencyKey: task.key,
        );
    }
  }

  Future<void> _sendFiles() async {
    for (final task in _tasks.where((task) => task._sent).toList()) {
      for (final file in task.files.toList()) {
        if (disposed) return;
        try {
          await _sendFile(task.incidentId!, file);
        } on ApiException catch (exception) {
          if (exception.isTemporary || exception.status == 401) return;
          rejected =
              'No se pudo subir un archivo de ${task.plate}. '
              '${exception.message}';
        }
        task.files.remove(file);
        if (task.files.isEmpty) _tasks.remove(task);
        await _saveTasks();
        await _media.delete(file.id);
        notify();
      }
    }
  }

  Future<void> _sendFile(String incidentId, MediaFile file) async {
    final bytes = await _media.get(file.id);
    if (bytes == null) {
      throw const ApiException(410, 'El teléfono ya no lo tiene guardado.');
    }
    final path = '/v1/incidentes/$incidentId/evidencias';
    final answer = await _api.post(path, {
      'sha256': file.sha256,
      'filename': file.name,
      'content_type': file.contentType,
      'size_bytes': file.size,
    }) as Map<String, dynamic>;
    final upload = answer['upload'] as Map<String, dynamic>?;
    if (upload == null) return; // La empresa ya tenía ese archivo.
    await _api.upload(
      upload['url'] as String,
      (upload['headers'] as Map).cast<String, String>(),
      bytes,
    );
    final id = (answer['evidence'] as Map)['id'];
    await _api.post('$path/$id/confirmacion', null);
  }

  String _describe(IncidentTask task) => switch (task._kind) {
    _Kind.report => 'No se pudo reportar el incidente de ${task.plate}.',
    _Kind.transition => 'No se pudo cambiar el incidente de ${task.plate}.',
    _Kind.diagnosis => 'No se pudo guardar el diagnóstico de ${task.plate}.',
  };

  Future<void> _discard(IncidentTask task) async {
    _tasks.remove(task);
    for (final file in task.files) {
      await _media.delete(file.id);
    }
  }

  Incident _apply(dynamic json) {
    final incident = Incident.fromJson(json as Map<String, dynamic>);
    final known = _server[incident.id];
    if (known == null || incident.version >= known.version) {
      _server[incident.id] = incident;
    }
    return incident;
  }

  Future<void> _saveTasks() => prefs.setString(_tasksKey, jsonEncode(_tasks));

  Future<void> _saveCache() async {
    if (disposed) return;
    await prefs.setString(_cacheKey, jsonEncode(_server.values.toList()));
  }
}
