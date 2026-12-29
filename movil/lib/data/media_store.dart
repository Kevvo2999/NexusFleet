import 'dart:typed_data';

import 'media_store_io.dart'
    if (dart.library.js_interop) 'media_store_web.dart'
    as platform;

/// Archivos que esperan en el teléfono hasta poder subirse.
abstract interface class MediaStore {
  Future<void> put(String id, Uint8List bytes);
  Future<Uint8List?> get(String id);
  Future<void> delete(String id);
}

MediaStore openMediaStore() => platform.createMediaStore();
