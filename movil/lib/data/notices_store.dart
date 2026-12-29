import 'dart:convert';

import '../core/api.dart';
import '../core/models.dart';
import '../core/notices.dart';
import 'sync_store.dart';

/// Avisos de la empresa. Los que se leen sin conexión se marcan en el teléfono
/// y se le informan al servidor cuando vuelve la red.
class NoticesStore extends SyncStore {
  NoticesStore(
    this._api,
    super.prefs,
    this._user, {
    this.onArrival,
    super.random,
  }) {
    _notices = readList(_noticesKey, Notice.fromJson);
    _readHere.addAll(prefs.getStringList(_readKey) ?? const []);
  }

  static const _path = '/v1/notificaciones';

  final Api _api;
  final User _user;

  /// Llegó un aviso nuevo con la app abierta.
  final void Function(Notice notice)? onArrival;

  late List<Notice> _notices;

  /// Leídos en el teléfono que el servidor aún no sabe.
  final Set<String> _readHere = {};
  int _unread = 0;
  String? _older;
  bool _sending = false;
  bool _loadingOlder = false;
  int _loads = 0;

  String get _noticesKey => 'notices.${_user.id}';
  String get _readKey => 'notices.read.${_user.id}';

  /// Del más reciente al más antiguo.
  List<Notice> get notices => [
    for (final notice in _notices)
      _readHere.contains(notice.id) ? notice.asRead() : notice,
  ];

  /// Incluye los que no se han descargado.
  int get unread {
    final here = _notices.where((n) => !n.read && _readHere.contains(n.id));
    final total = _unread - here.length;
    return total < 0 ? 0 : total;
  }

  bool get hasOlder => _older != null;
  bool get hasCache => _notices.isNotEmpty;

  /// Una marca de lectura no es trabajo pendiente: no se le cuenta a nadie.
  @override
  int get waitingCount => 0;

  @override
  Future<void> refresh() async {
    if (await _send()) await _load();
  }

  Future<void> markRead(Notice notice) async {
    if (notice.read) return;
    _readHere.add(notice.id);
    await _saveRead();
    await refresh();
  }

  Future<void> markAllRead() async {
    try {
      await _api.post('$_path/leidas', null);
      _readHere.clear();
      await _saveRead();
      await _load();
    } on OfflineException catch (exception) {
      goOffline(exception.toString());
    } on ApiException catch (exception) {
      if (exception.isTemporary) goOffline(exception.message);
    }
  }

  Future<void> loadOlder() async {
    final before = _older;
    if (before == null || _loadingOlder) return;
    _loadingOlder = true;
    try {
      final page = await _api.get('$_path?before=$before') as Map;
      if (disposed) return;
      _notices = _join(_notices, _parse(page));
      _older = page['next_before'] as String?;
      notify();
    } on OfflineException catch (exception) {
      goOffline(exception.toString());
    } on ApiException {
      // El botón sigue ahí para intentarlo otra vez.
    } finally {
      _loadingOlder = false;
    }
  }

  Future<void> clearCache() => prefs.remove(_noticesKey);

  /// Falso si no hubo conexión.
  Future<bool> _send() async {
    if (_sending) return true;
    _sending = true;
    try {
      while (_readHere.isNotEmpty && !disposed) {
        final id = _readHere.first;
        try {
          await _api.post('$_path/$id/leida', null);
        } on ApiException catch (exception) {
          if (exception.isTemporary) {
            goOffline(exception.message);
            return false;
          }
          if (exception.status == 401) return false;
          // Un aviso que ya no existe no se puede marcar.
        }
        final position = _notices.indexWhere((notice) => notice.id == id);
        if (position >= 0 && !_notices[position].read) {
          _notices[position] = _notices[position].asRead();
          _unread--;
        }
        _readHere.remove(id);
        // Una lista pedida antes de marcarlo lo traería sin leer.
        _loads++;
        await _saveRead();
      }
      return true;
    } on OfflineException catch (exception) {
      goOffline(exception.toString());
      return false;
    } finally {
      _sending = false;
    }
  }

  Future<void> _load() async {
    final load = ++_loads;
    try {
      final page = await _api.get(_path) as Map;
      if (disposed || load != _loads) return;
      final latest = _parse(page);
      final known = {for (final notice in _notices) notice.id};
      // Si llegaron tantos que queda un hueco, se empieza desde los últimos.
      final joins = latest.any((notice) => known.contains(notice.id));
      if (!joins || !loadedOnce) _older = page['next_before'] as String?;
      _notices = joins && loadedOnce ? _join(latest, _notices) : latest;
      _unread = page['unread'] as int;
      final news = loadedOnce
          ? latest.where((n) => !n.read && !known.contains(n.id)).firstOrNull
          : null;
      loadedOnce = true;
      goOnline();
      if (news != null) onArrival?.call(news);
      await prefs.setString(
        _noticesKey,
        jsonEncode(_notices.take(50).toList()),
      );
    } on OfflineException catch (exception) {
      if (load == _loads) goOffline(exception.toString());
    } on ApiException catch (exception) {
      if (load != _loads) return;
      if (exception.isTemporary) return goOffline(exception.message);
      error = exception.message;
      notify();
    }
  }

  static List<Notice> _parse(Map<dynamic, dynamic> page) => [
    for (final row in page['notifications'] as List)
      Notice.fromJson(row as Map<String, dynamic>),
  ];

  /// Une dos tramos sin repetir. Si un aviso está en los dos, vale el primero.
  static List<Notice> _join(List<Notice> first, List<Notice> second) {
    final ids = {for (final notice in first) notice.id};
    return [...first, ...second.where((notice) => !ids.contains(notice.id))];
  }

  Future<void> _saveRead() async {
    notify();
    await prefs.setStringList(_readKey, _readHere.toList());
  }
}
