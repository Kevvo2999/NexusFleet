import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:nexus_movil/core/api.dart';
import 'package:nexus_movil/core/models.dart';
import 'package:nexus_movil/data/orders_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

void main() {
  late SharedPreferences prefs;
  late Api api;
  late FakeBackend backend;
  late OrdersStore store;

  Future<void> start(FakeBackend fake) async {
    SharedPreferences.setMockInitialValues({});
    prefs = await SharedPreferences.getInstance();
    backend = fake;
    api = Api(
      prefs,
      client: MockClient(fake.call),
      base: Uri.parse('http://pc:4300/'),
    );
    await api.login('operador@demo.nexus.ec', 'clave');
    store = OrdersStore(api, prefs, api.user!);
    await store.refresh();
  }

  tearDown(() => store.dispose());

  Order current() => store.order('ord-1')!;

  test('carga las órdenes y el nombre de la otra empresa', () async {
    await start(FakeBackend());
    expect(store.online, isTrue);
    expect(current().status, OrderStatus.pending);
    expect(store.counterpartName(current()), 'RentCar Ecuador');
  });

  test(
    'sin conexión guarda los cambios y los envía en orden al volver',
    () async {
      await start(FakeBackend());
      backend.down = true;
      await store.change(current(), OrderStatus.accepted);
      await store.change(current(), OrderStatus.inProgress);
      await store.change(current(), OrderStatus.completed);

      expect(store.online, isFalse);
      expect(store.queue, hasLength(3));
      expect(current().status, OrderStatus.completed);
      expect(backend.log, isEmpty);

      backend.down = false;
      await store.refresh();
      expect(backend.log, [
        'ord-1:ACCEPTED',
        'ord-1:IN_PROGRESS',
        'ord-1:COMPLETED',
      ]);
      expect(store.queue, isEmpty);
      expect(store.online, isTrue);
      expect(current().version, 4);
    },
  );

  test('la cola y las órdenes sobreviven a cerrar la app', () async {
    await start(FakeBackend());
    backend.down = true;
    await store.change(current(), OrderStatus.accepted);
    store.dispose();

    store = OrdersStore(api, prefs, api.user!);
    expect(store.queue, hasLength(1));
    expect(current().status, OrderStatus.accepted);

    backend.down = false;
    await store.refresh();
    expect(backend.log, ['ord-1:ACCEPTED']);
  });

  test('si se pierde la respuesta, reintenta sin duplicar ni avisar', () async {
    await start(FakeBackend());
    backend.loseNextReply = true;
    await store.change(current(), OrderStatus.accepted);
    expect(store.queue, hasLength(1));

    await store.refresh();
    expect(backend.log, ['ord-1:ACCEPTED']);
    expect(store.queue, isEmpty);
    expect(store.rejected, isNull);
    expect(current().status, OrderStatus.accepted);
  });

  test(
    'un conflicto muestra el estado del servidor y descarta lo que seguía',
    () async {
      await start(FakeBackend([orderJson(), orderJson(id: 'ord-2')]));
      backend.down = true;
      await store.change(current(), OrderStatus.accepted);
      await store.change(current(), OrderStatus.inProgress);
      await store.change(store.order('ord-2')!, OrderStatus.accepted);

      // Mientras tanto, la empresa de renta canceló la primera.
      backend.orders['ord-1'] = orderJson(status: 'CANCELLED', version: 2);
      backend.down = false;
      await store.refresh();

      expect(
        store.rejected,
        'No se pudo marcar PDA-1042 como aceptada. '
        'La orden está cancelada en el servidor.',
      );
      expect(current().status, OrderStatus.cancelled);
      expect(store.queue, isEmpty);
      expect(backend.log, ['ord-2:ACCEPTED']);
    },
  );

  test('si el servidor rechaza la sesión, la cola se conserva', () async {
    await start(FakeBackend());
    backend.down = true;
    await store.change(current(), OrderStatus.accepted);
    store.dispose();

    // Al abrir la app de nuevo, el refresh token ya venció.
    backend
      ..down = false
      ..rejectSession = true;
    api = Api(
      prefs,
      client: MockClient(backend.call),
      base: Uri.parse('http://pc:4300/'),
    );
    store = OrdersStore(api, prefs, api.user!);
    await store.refresh();
    expect(api.user, isNull);
    expect(api.expired, isTrue);

    await store.clearCache();
    backend.rejectSession = false;
    await api.login('operador@demo.nexus.ec', 'clave');
    store.dispose();
    store = OrdersStore(api, prefs, api.user!);
    expect(store.queue, hasLength(1));
    await store.refresh();
    expect(backend.log, ['ord-1:ACCEPTED']);
  });

  const work = Work(
    workerId: 'wrk-1',
    workerName: 'Pedro Ruiz',
    service: 'Lavado completo',
    color: 'Blanco',
    babySeat: true,
  );
  final signature = Uint8List.fromList([137, 80, 78, 71]);
  Future<void> deliver(String name) => store.deliver(
    current(),
    signerName: name,
    signerType: SignerType.owner,
    signature: signature,
  );

  test('sin conexión termina, registra el trabajo y entrega', () async {
    await start(FakeBackend([orderJson(status: 'IN_PROGRESS')]));
    expect(store.workers, hasLength(2));
    backend.down = true;
    await store.change(current(), OrderStatus.completed);
    expect(current().statusLabel, 'Por entregar');
    expect(current().canDeliver(api.user!), isFalse);
    await store.registerWork(current(), work);
    expect(current().canDeliver(api.user!), isTrue);
    await deliver('Marta León');
    expect(current().statusLabel, 'Entregada');

    // Todo sigue ahí después de cerrar la app, también la firma.
    store.dispose();
    store = OrdersStore(api, prefs, api.user!);
    expect(store.workers, hasLength(2));
    expect(current().work!.workerName, 'Pedro Ruiz');
    expect(await store.signature('ord-1'), signature);

    backend.down = false;
    await store.refresh();
    expect(backend.log, ['ord-1:COMPLETED', 'ord-1:trabajo', 'ord-1:entrega']);
    expect(store.queue, isEmpty);
    expect(current().delivery!.signerName, 'Marta León');
    expect(await store.signature('ord-1'), signature);
  });

  testWidgets('la entrega se reintenta sola si las firmas no se guardan', (
    tester,
  ) async {
    await start(
      FakeBackend([
        {...orderJson(status: 'COMPLETED'), ...work.toJson()},
      ]),
    );
    backend.storageDown = true;
    await deliver('Marta León');
    await store.refresh();
    expect(store.queue, hasLength(1));
    backend.storageDown = false;
    await tester.pump(const Duration(minutes: 1));
    await tester.pump();
    expect(store.queue, isEmpty);
    expect(backend.log, ['ord-1:entrega']);
  });

  test('una entrega con la respuesta perdida no se repite', () async {
    await start(FakeBackend([orderJson(status: 'COMPLETED')]));
    await store.registerWork(current(), work);
    backend.loseNextReply = true;
    await deliver('Marta León');
    expect(store.queue, hasLength(1));
    await store.refresh();
    expect(store.queue, isEmpty);
    expect(store.rejected, isNull);
    expect(backend.log, ['ord-1:trabajo', 'ord-1:entrega']);
  });

  test('si otro ya entregó, avisa y muestra la entrega del servidor', () async {
    await start(
      FakeBackend([
        {...orderJson(status: 'COMPLETED'), ...work.toJson()},
      ]),
    );
    backend.down = true;
    await deliver('Marta León');
    backend.orders['ord-1'] = {
      ...backend.orders['ord-1']!,
      'version': 5,
      'signer_name': 'Juan Paz',
      'signer_type': 'OWNER',
      'delivered_at': '2026-12-28T21:00:00Z',
    };
    backend.down = false;
    await store.refresh();
    expect(store.rejected, contains('El vehículo ya fue entregado.'));
    expect(current().delivery!.signerName, 'Juan Paz');
  });
}
