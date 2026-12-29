import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import 'models.dart';

/// El servidor respondió con un error.
class ApiException implements Exception {
  const ApiException(this.status, this.message);

  final int status;
  final String message;

  /// Falla pasajera: conviene repetir la misma petición más tarde.
  bool get isTemporary => status >= 500 || status == 408 || status == 429;

  @override
  String toString() => message;
}

/// No hubo respuesta: sin red, servidor apagado o plazo vencido.
class OfflineException implements Exception {
  const OfflineException();

  @override
  String toString() =>
      'No se pudo conectar con el servidor. Revisa la conexión.';
}

/// En el navegador, nginx sirve la app y la API en la misma dirección. En una
/// app instalada la dirección se fija al compilar con
/// `--dart-define=NEXUS_URL=http://192.168.1.50:4300`.
Uri serverUrl() => kIsWeb
    ? Uri.base
    : Uri.parse(
        const String.fromEnvironment(
          'NEXUS_URL',
          defaultValue: 'http://10.0.2.2:4300',
        ),
      );

/// Cliente de la API y sesión del usuario. El access token vive en memoria; el
/// refresh token y el perfil se guardan para volver a abrir la app sin ingresar.
class Api extends ChangeNotifier {
  Api(this._prefs, {http.Client? client, Uri? base})
    : _client = client ?? http.Client(),
      base = base ?? serverUrl() {
    _refreshToken = _prefs.getString(_refreshKey);
    final saved = _prefs.getString(_userKey);
    if (_refreshToken != null && saved != null) {
      user = User.fromJson(jsonDecode(saved) as Map<String, dynamic>);
    }
  }

  static const _refreshKey = 'session.refresh';
  static const _userKey = 'session.user';
  static const _timeout = Duration(seconds: 12);

  final SharedPreferences _prefs;
  final http.Client _client;
  final Uri base;

  User? user;

  /// La sesión terminó porque el servidor la rechazó, no porque se cerró.
  bool expired = false;

  String? _refreshToken;
  String? _access;
  Future<String>? _refreshing;

  Future<void> login(String email, String password) async {
    final tokens = await _call('POST', '/v1/auth/login', {
      'email': email.trim(),
      'password': password,
    }) as Map<String, dynamic>;
    final profile = await _call(
      'GET',
      '/v1/usuarios/yo',
      null,
      tokens['access_token'] as String,
    ) as Map<String, dynamic>;
    _access = tokens['access_token'] as String;
    _refreshToken = tokens['refresh_token'] as String;
    user = User.fromJson(profile);
    expired = false;
    await _prefs.setString(_refreshKey, _refreshToken!);
    await _prefs.setString(_userKey, jsonEncode(user));
    notifyListeners();
  }

  Future<void> logout({bool expired = false}) async {
    if (user == null) return;
    _access = null;
    _refreshToken = null;
    user = null;
    this.expired = expired;
    notifyListeners();
    await _prefs.remove(_refreshKey);
    await _prefs.remove(_userKey);
  }

  Future<dynamic> get(String path) => _authorized('GET', path);

  /// Con [idempotencyKey], repetir la petición no repite su efecto.
  Future<dynamic> post(String path, Object? body, {String? idempotencyKey}) =>
      _authorized('POST', path, body, {'Idempotency-Key': ?idempotencyKey});

  Future<dynamic> put(String path, Object? body) =>
      _authorized('PUT', path, body);

  /// Un archivo que la API entrega directamente, como la firma de una entrega.
  Future<Uint8List> getBytes(String path) async =>
      await _authorized('GET', path) as Uint8List;

  /// Dirección con la que el teléfono llega a un enlace firmado de MinIO. nginx
  /// recupera el host original de la ruta, porque forma parte de la firma.
  Uri objectUrl(String signed) {
    final url = Uri.parse(signed);
    return base
        .replace(path: '/objetos/${url.authority}${url.path}', query: url.query)
        .removeFragment();
  }

  /// Sube un archivo con el enlace y las cabeceras que entregó la API.
  Future<void> upload(
    String signed,
    Map<String, String> headers,
    Uint8List bytes,
  ) async {
    final http.Response response;
    try {
      response = await _client
          .put(objectUrl(signed), headers: headers, body: bytes)
          .timeout(const Duration(minutes: 5));
    } on http.ClientException {
      throw const OfflineException();
    } on TimeoutException {
      throw const OfflineException();
    }
    if (response.statusCode >= 400) {
      throw ApiException(
        response.statusCode,
        'El almacenamiento no aceptó el archivo.',
      );
    }
  }

  /// Token vigente para abrir el canal de tiempo real.
  Future<String> freshToken() => _refresh();

  Future<dynamic> _authorized(
    String method,
    String path, [
    Object? body,
    Map<String, String> headers = const {},
  ]) async {
    final token = _access ?? await _refresh();
    try {
      return await _call(method, path, body, token, headers);
    } on ApiException catch (error) {
      if (error.status != 401) rethrow;
      return _call(method, path, body, await _refresh(), headers);
    }
  }

  /// Renueva el access token. Las peticiones simultáneas comparten la renovación.
  Future<String> _refresh() =>
      _refreshing ??= _requestToken().whenComplete(() => _refreshing = null);

  Future<String> _requestToken() async {
    final token = _refreshToken;
    if (token == null) throw const ApiException(401, 'La sesión terminó.');
    try {
      final body = await _call('POST', '/v1/auth/refresh', {
        'refresh_token': token,
      }) as Map<String, dynamic>;
      final access = body['access_token'] as String;
      if (_refreshToken == token) _access = access;
      return access;
    } on ApiException catch (error) {
      // Solo se cierra la sesión si el servidor la rechaza, no si está caído.
      final rejected = error.status == 401 || error.status == 422;
      if (rejected && _refreshToken == token) await logout(expired: true);
      rethrow;
    }
  }

  Future<dynamic> _call(
    String method,
    String path, [
    Object? body,
    String? token,
    Map<String, String> headers = const {},
  ]) async {
    final request = http.Request(method, base.resolve(path));
    request.headers.addAll(headers);
    if (token != null) request.headers['Authorization'] = 'Bearer $token';
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }

    final http.Response response;
    try {
      response = await _client
          .send(request)
          .then(http.Response.fromStream)
          .timeout(_timeout);
    } on http.ClientException {
      throw const OfflineException();
    } on TimeoutException {
      throw const OfflineException();
    }

    final type = response.headers['content-type'] ?? '';
    if (response.statusCode < 400 && type.startsWith('image/')) {
      return response.bodyBytes;
    }

    dynamic data;
    try {
      data = jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      data = null; // Por ejemplo, la página de error de un proxy.
    }
    if (response.statusCode >= 400) {
      throw ApiException(
        response.statusCode,
        _message(response.statusCode, data),
      );
    }
    return data;
  }

  /// El backend ya escribe en español el campo `detail`.
  static String _message(int status, dynamic data) {
    if (status == 422) return 'Revisa los datos ingresados.';
    final detail = data is Map ? data['detail'] : null;
    if (detail is String) return detail;
    return status >= 500
        ? 'El servidor no está disponible. Intenta de nuevo.'
        : 'No se pudo completar la operación.';
  }
}
