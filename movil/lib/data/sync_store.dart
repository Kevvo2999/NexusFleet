import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Lo común de los datos que se ven y se cambian sin conexión: si hay red, los
/// reintentos y lo que el servidor no aceptó.
abstract class SyncStore extends ChangeNotifier {
  SyncStore(this.prefs, {Random? random}) : _random = random ?? Random();

  @protected
  final SharedPreferences prefs;
  final Random _random;

  /// Nulo hasta el primer intento de conexión.
  bool? online;
  bool loadedOnce = false;
  String? error;

  /// Aviso de un cambio que el servidor no aceptó.
  String? rejected;

  bool _disposed = false;
  int _attempt = 0;
  Timer? _retry;

  bool get disposed => _disposed;

  /// Cambios que esperan en el teléfono.
  int get waitingCount;

  /// Envía lo pendiente y trae lo nuevo.
  Future<void> refresh();

  void dismissRejected() {
    rejected = null;
    notify();
  }

  @protected
  void goOnline() {
    online = true;
    error = null;
    if (waitingCount == 0) _attempt = 0;
    _retry?.cancel();
    notify();
  }

  /// Sin respuesta útil: se sigue con lo guardado y se reintenta.
  @protected
  void goOffline(String message) {
    online = false;
    error = message;
    notify();
    retryLater();
  }

  /// Retroceso exponencial con jitter, con un tope de 30 s.
  @protected
  void retryLater() {
    if (_disposed || (_retry?.isActive ?? false)) return;
    final limit = min(30000, 2000 * pow(2, min(_attempt++, 5)).toInt());
    _retry = Timer(
      Duration(milliseconds: 1000 + _random.nextInt(limit)),
      refresh,
    );
  }

  @protected
  void notify() {
    if (!_disposed) notifyListeners();
  }

  @protected
  List<T> readList<T>(String key, T Function(Map<String, dynamic>) parse) {
    final saved = prefs.getString(key);
    if (saved == null) return [];
    return [
      for (final item in jsonDecode(saved) as List)
        parse(item as Map<String, dynamic>),
    ];
  }

  @override
  void dispose() {
    _disposed = true;
    _retry?.cancel();
    super.dispose();
  }
}
