import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:nexus_movil/core/api.dart';
import 'package:nexus_movil/core/notices.dart';
import 'package:nexus_movil/data/notices_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

void main() {
  late FakeBackend backend;
  late NoticesStore store;
  late List<Notice> arrived;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    backend = FakeBackend()
      ..addNotice('ntf-1')
      ..addNotice('ntf-2');
    final api = Api(
      prefs,
      client: MockClient(backend.call),
      base: Uri.parse('http://pc:4300/'),
    );
    await api.login('operador@demo.nexus.ec', 'clave');
    arrived = [];
    store = NoticesStore(api, prefs, api.user!, onArrival: arrived.add);
    await store.refresh();
  });

  tearDown(() => store.dispose());

  test('anuncia solo lo que llega con la app abierta', () async {
    expect(store.unread, 2);
    expect(arrived, isEmpty);
    backend.addNotice('ntf-3');
    await store.refresh();
    await store.refresh();
    expect(arrived.map((notice) => notice.id), ['ntf-3']);
    expect(store.notices.first.id, 'ntf-3');
  });

  test('leer sin conexión se ve al instante y se envía al volver', () async {
    backend.down = true;
    await store.markRead(store.notices.first);
    expect(store.unread, 1);
    expect(store.notices.first.read, isTrue);
    expect(backend.log, isEmpty);

    backend.down = false;
    await store.refresh();
    expect(backend.log, ['ntf-2/leida']);
    expect(store.unread, 1);

    await store.markAllRead();
    expect(store.unread, 0);
    expect(store.notices.every((notice) => notice.read), isTrue);
  });
}
