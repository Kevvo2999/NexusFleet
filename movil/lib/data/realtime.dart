import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import '../core/api.dart';

/// Escucha el canal de tiempo real y avisa cuando conviene pedir los datos.
///
/// No aplica el evento: solo avisa para pedir todo de nuevo. Así, un
/// aviso perdido o repetido nunca deja datos incorrectos en la pantalla.
class Realtime {
  Realtime(this._api, {required this.onStale});

  final Api _api;
  final void Function() onStale;

  WebSocketChannel? _channel;
  Timer? _debounce;
  Timer? _reconnect;
  Timer? _ping;
  int _attempt = 0;
  bool _alive = true;
  bool _answered = true;

  Future<void> connect() async {
    _reconnect?.cancel();
    final WebSocketChannel channel;
    try {
      final token = await _api.freshToken();
      if (!_alive || _channel != null) return;
      channel = WebSocketChannel.connect(_url(token));
      _channel = channel;
      channel.stream.listen(
        _receive,
        onDone: () => _closed(channel),
        onError: (_) => _closed(channel),
      );
      await channel.ready;
    } on Exception {
      _closed(_channel);
      return;
    }
    if (!_alive || _channel != channel) return;
    _attempt = 0;
    _answered = true;
    // Un teléfono que cambia de red no siempre recibe el cierre de la conexión.
    _ping?.cancel();
    _ping = Timer.periodic(const Duration(seconds: 25), (_) {
      if (!_answered) return _closed(channel);
      _answered = false;
      channel.sink.add('ping');
    });
    // Lo que cambió mientras no había canal.
    onStale();
  }

  Uri _url(String token) => _api.base
      .replace(
        scheme: _api.base.scheme == 'https' ? 'wss' : 'ws',
        path: '/ws/v1/estados',
        queryParameters: {'token': token},
      )
      .removeFragment();

  void _receive(dynamic text) {
    _answered = true;
    if (text == 'pong') return;
    final message = jsonDecode(text as String) as Map<String, dynamic>;
    final event = message['event'];
    final type = event is Map ? event['type'] : null;
    if (type is String && !type.startsWith('vehiculo.')) {
      _debounce?.cancel();
      _debounce = Timer(const Duration(milliseconds: 250), onStale);
    }
  }

  void _closed(WebSocketChannel? channel) {
    if (channel != _channel) return;
    _channel = null;
    _ping?.cancel();
    unawaited(channel?.sink.close());
    if (!_alive) return;
    // Pedir los datos también revela si se perdió la conexión.
    if (channel != null) onStale();
    final seconds = [2, 4, 8, 15, 30][_attempt.clamp(0, 4)];
    _attempt++;
    _reconnect?.cancel();
    _reconnect = Timer(Duration(seconds: seconds), connect);
  }

  /// Al volver a la app, iOS suele haber cerrado el canal.
  void resume() {
    if (_channel == null) {
      _attempt = 0;
      unawaited(connect());
    }
  }

  void dispose() {
    _alive = false;
    _debounce?.cancel();
    _reconnect?.cancel();
    _ping?.cancel();
    unawaited(_channel?.sink.close());
  }
}
