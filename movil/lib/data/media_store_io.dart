import 'dart:io';
import 'dart:typed_data';

import 'package:path_provider/path_provider.dart';

import 'media_store.dart';

MediaStore createMediaStore() => _FileStore();

/// En una app instalada, archivos en su carpeta privada.
class _FileStore implements MediaStore {
  Future<File> _file(String id) async {
    final folder = Directory(
      '${(await getApplicationSupportDirectory()).path}/media',
    );
    await folder.create(recursive: true);
    return File('${folder.path}/$id');
  }

  @override
  Future<void> put(String id, Uint8List bytes) async =>
      (await _file(id)).writeAsBytes(bytes, flush: true);

  @override
  Future<Uint8List?> get(String id) async {
    final file = await _file(id);
    return await file.exists() ? file.readAsBytes() : null;
  }

  @override
  Future<void> delete(String id) async {
    final file = await _file(id);
    if (await file.exists()) await file.delete();
  }
}
