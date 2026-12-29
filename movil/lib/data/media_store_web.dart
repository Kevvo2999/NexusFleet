import 'dart:typed_data';

import 'package:idb_shim/idb_browser.dart';

import 'media_store.dart';

MediaStore createMediaStore() => _IndexedDbStore();

/// En el navegador, IndexedDB: a diferencia de localStorage, admite videos.
class _IndexedDbStore implements MediaStore {
  static const _name = 'media';

  late final Future<Database> _db = idbFactoryBrowser.open(
    'nexus-movil',
    version: 1,
    onUpgradeNeeded: (event) => event.database.createObjectStore(_name),
  );

  Future<T> _run<T>(String mode, Future<T> Function(ObjectStore) action) async {
    final transaction = (await _db).transaction(_name, mode);
    final result = await action(transaction.objectStore(_name));
    await transaction.completed;
    return result;
  }

  @override
  Future<void> put(String id, Uint8List bytes) =>
      _run(idbModeReadWrite, (store) => store.put(bytes, id));

  @override
  Future<Uint8List?> get(String id) => _run(idbModeReadOnly, (store) async {
    final value = await store.getObject(id);
    return value == null
        ? null
        : Uint8List.fromList((value as List).cast<int>());
  });

  @override
  Future<void> delete(String id) =>
      _run(idbModeReadWrite, (store) => store.delete(id));
}
