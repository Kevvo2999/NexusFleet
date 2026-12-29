import 'dart:convert';
import 'dart:typed_data';

import '../core/api.dart';
import '../core/changes.dart';
import '../core/models.dart';
import 'sync_store.dart';

/// Órdenes de la empresa y cola de cambios hechos sin conexión: estados,
/// trabajo realizado y entregas firmadas.
///
/// La pantalla siempre lee la copia local, que sobrevive a cerrar la app. Un
/// cambio se guarda primero en la cola, se ve de inmediato y después
/// se envía en el orden en que se hizo (Tabla 11 y Sección 4.4 del diseño).
class OrdersStore extends SyncStore {
  OrdersStore(this._api, super.prefs, this._user, {super.random}) {
    _queue = readList(_queueKey, PendingChange.fromJson);
    for (final order in readList(_ordersKey, Order.fromJson)) {
      _server[order.id] = order;
    }
    _workers = readList(_workersKey, Worker.fromJson);
    final names = prefs.getString(_namesKey);
    if (names != null) {
      _names.addAll((jsonDecode(names) as Map).cast<String, String>());
    }
  }

  final Api _api;
  final User _user;

  final Map<String, Order> _server = {};
  final Map<String, String> _names = {};
  late final List<PendingChange> _queue;
  late List<Worker> _workers;
  bool _workersLoaded = false;

  bool _sending = false;
  int _loads = 0;

  String get _queueKey => 'queue.${_user.id}';
  String get _ordersKey => 'orders.v2.${_user.id}';
  String get _workersKey => 'workers.${_user.id}';
  String get _namesKey => 'names.${_user.id}';

  List<PendingChange> get queue => List.unmodifiable(_queue);
  @override
  int get waitingCount => _queue.length;
  bool get hasCache => _server.isNotEmpty;

  /// Órdenes con los cambios de la cola ya aplicados, de la más reciente a la
  /// más antigua.
  List<Order> get orders {
    final result = [for (final id in _server.keys) order(id)!];
    result.sort((a, b) => b.createdAt.compareTo(a.createdAt));
    return result;
  }

  Order? order(String id) {
    var result = _server[id];
    for (final change in _queue.where((change) => change.orderId == id)) {
      result = result == null ? null : change.applyTo(result);
    }
    return result;
  }

  bool isWaiting(String orderId) =>
      _queue.any((change) => change.orderId == orderId);

  /// La otra empresa de la orden.
  String? counterpartName(Order order) => _names[_counterpart(order)];

  String _counterpart(Order order) =>
      order.requesterOrgId == _user.organizationId
      ? order.providerOrgId
      : order.requesterOrgId;

  @override
  Future<void> refresh() async {
    await _send();
    await _load();
    // Con la red bien pero el almacenamiento de firmas caído, la entrega sigue
    // en la cola: hay que volver a intentarlo.
    if (_queue.isNotEmpty && !_sending) retryLater();
  }

  Future<void> change(Order order, OrderStatus to, {String? comment}) => _add(
    StatusChange(
      orderId: order.id,
      plate: order.plate,
      madeAt: DateTime.now().toUtc(),
      to: to,
      comment: comment,
    ),
  );

  Future<void> registerWork(Order order, Work work) => _add(
    WorkChange(
      orderId: order.id,
      plate: order.plate,
      madeAt: DateTime.now().toUtc(),
      work: work,
    ),
  );

  Future<void> deliver(
    Order order, {
    required String signerName,
    required SignerType signerType,
    required Uint8List signature,
  }) => _add(
    DeliveryChange(
      orderId: order.id,
      plate: order.plate,
      madeAt: DateTime.now().toUtc(),
      signerName: signerName,
      signerType: signerType,
      signature: base64Encode(signature),
    ),
  );

  /// Firma de una orden entregada; la que aún no se envía sale del teléfono.
  Future<Uint8List> signature(String orderId) async {
    for (final change in _queue) {
      if (change is DeliveryChange && change.orderId == orderId) {
        return base64Decode(change.signature);
      }
    }
    return _api.getBytes('/v1/ordenes/$orderId/firma');
  }

  Future<void> _add(PendingChange change) async {
    _queue.add(change);
    notify();
    await _saveQueue();
    await _send();
  }

  /// Borra las órdenes guardadas. La cola se conserva para no perder trabajo:
  /// se envía cuando la misma persona vuelve a ingresar.
  Future<void> clearCache() async {
    await prefs.remove(_ordersKey);
    await prefs.remove(_namesKey);
    await prefs.remove(_workersKey);
  }

  Future<void> _load() async {
    final load = ++_loads;
    try {
      final rows = await _api.get('/v1/ordenes') as List<dynamic>;
      // Una respuesta más antigua que otra ya pedida no debe pisarla.
      if (disposed || load != _loads) return;
      final incoming = {
        for (final row in rows.cast<Map<String, dynamic>>())
          row['id'] as String: Order.fromJson(row),
      };
      for (final order in incoming.values.toList()) {
        final known = _server[order.id];
        if (known != null && known.version > order.version) {
          incoming[order.id] = known;
        }
      }
      _server
        ..clear()
        ..addAll(incoming);
      loadedOnce = true;
      goOnline();
      await _saveOrders();
      // Se guardan antes de hacer falta: el trabajo puede registrarse sin red.
      await Future.wait([_loadNames(), if (!_workersLoaded) loadWorkers()]);
    } on OfflineException catch (exception) {
      if (load == _loads) goOffline(exception.toString());
    } on ApiException catch (exception) {
      if (load != _loads) return;
      if (exception.isTemporary) return goOffline(exception.message);
      error = exception.message;
      notify();
    }
  }

  /// Trabajadores activos de la empresa.
  List<Worker> get workers => List.unmodifiable(_workers);

  Future<void> loadWorkers() async {
    try {
      final rows = await _api.get('/v1/trabajadores?active=true') as List;
      if (disposed) return;
      _workers = [
        for (final row in rows) Worker.fromJson(row as Map<String, dynamic>),
      ];
      _workersLoaded = true;
      notify();
      await prefs.setString(_workersKey, jsonEncode(_workers));
    } on Exception {
      // Queda la lista guardada; se pide otra vez al registrar un trabajo.
    }
  }

  Future<void> _loadNames() async {
    final missing = {for (final order in _server.values) _counterpart(order)}
        .difference(_names.keys.toSet());
    if (missing.isEmpty) return;
    await Future.wait([
      for (final id in missing)
        () async {
          try {
            final data = await _api.get('/v1/organizaciones/$id') as Map;
            _names[id] = data['name'] as String;
          } on Exception {
            // Sin el nombre la orden se entiende igual; se pide otra vez luego.
          }
        }(),
    ]);
    if (disposed) return;
    notify();
    await prefs.setString(_namesKey, jsonEncode(_names));
  }

  /// Envía la cola en orden. Se detiene en la primera falla pasajera.
  Future<void> _send() async {
    if (_sending) return;
    _sending = true;
    try {
      while (_queue.isNotEmpty && !disposed) {
        final change = _queue.first;
        try {
          _apply(await _submit(change));
          _queue.remove(change);
        } on OfflineException catch (exception) {
          return goOffline(exception.toString());
        } on ApiException catch (exception) {
          if (exception.isTemporary) return goOffline(exception.message);
          // Sin sesión no se descarta nada: se envía al volver a ingresar.
          if (exception.status == 401) return;
          rejected = _explain(change, exception);
          // Los cambios siguientes de esa orden dependían de este.
          _queue.removeWhere((other) => other.orderId == change.orderId);
        }
        goOnline();
        await _saveQueue();
        await _saveOrders();
      }
    } finally {
      _sending = false;
    }
  }

  Future<Order> _submit(PendingChange change) async {
    final path = '/v1/ordenes/${change.orderId}';
    try {
      final data = await switch (change) {
        StatusChange(:final to, :final comment) => _api.post(
          '$path/transicion',
          {'to_status': to.code, 'comment': comment},
        ),
        WorkChange(:final work) => _api.put('$path/trabajo', {
          'worker_id': work.workerId,
          'service': work.service,
          'vehicle_color': work.color,
          'has_baby_seat': work.babySeat,
        }),
        DeliveryChange() => _api.post('$path/entrega', {
          'signer_name': change.signerName,
          'signer_type': change.signerType.code,
          'signature_png': change.signature,
        }),
      };
      return Order.fromJson(data as Map<String, dynamic>);
    } on ApiException catch (exception) {
      if (exception.status != 409) rethrow;
      // Si se perdió la respuesta de un envío anterior, el cambio de estado ya
      // está hecho: se consulta la orden para no tomarlo como un conflicto. El
      // trabajo y la entrega no lo necesitan: repetirlos da la misma respuesta.
      final current = Order.fromJson(
        await _api.get(path) as Map<String, dynamic>,
      );
      if (change is StatusChange &&
          _alreadyApplied(current.status, change.to)) {
        return current;
      }
      _apply(current);
      rethrow;
    }
  }

  static bool _alreadyApplied(OrderStatus current, OrderStatus wanted) {
    if (current == wanted) return true;
    final (a, b) = (current.step, wanted.step);
    return a != null && b != null && a > b;
  }

  String _explain(PendingChange change, ApiException exception) {
    final current = _server[change.orderId];
    final reason =
        change is StatusChange && exception.status == 409 && current != null
        ? 'La orden está ${current.statusLabel.toLowerCase()} en el servidor.'
        : exception.message;
    final signed =
        change is! DeliveryChange &&
        _queue.any(
          (other) => other is DeliveryChange && other.orderId == change.orderId,
        );
    return [
      change.failure,
      reason,
      if (signed) 'La entrega firmada tampoco se registró: vuelve a pedirla.',
    ].join(' ');
  }

  void _apply(Order order) {
    final known = _server[order.id];
    if (known == null || order.version >= known.version) {
      _server[order.id] = order;
    }
  }

  Future<void> _saveQueue() => prefs.setString(_queueKey, jsonEncode(_queue));

  Future<void> _saveOrders() async {
    // Al cerrar la sesión la copia ya se borró: no se vuelve a escribir.
    if (disposed) return;
    await prefs.setString(_ordersKey, jsonEncode(_server.values.toList()));
  }
}
