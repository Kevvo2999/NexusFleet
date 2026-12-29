import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:nexus_movil/core/api.dart';
import 'package:nexus_movil/core/incidents.dart';
import 'package:nexus_movil/core/models.dart';
import 'package:nexus_movil/data/incidents_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

void main() {
  late SharedPreferences prefs;
  late Api api;
  late FakeBackend backend;
  late MemoryMedia media;
  late IncidentsStore store;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    prefs = await SharedPreferences.getInstance();
    backend = FakeBackend();
    media = MemoryMedia();
    api = Api(
      prefs,
      client: MockClient(backend.call),
      base: Uri.parse('http://pc:4300/'),
    );
    await api.login('operador@demo.nexus.ec', 'clave');
    store = IncidentsStore(api, prefs, api.user!, media);
    await store.refresh();
  });

  tearDown(() => store.dispose());

  /// El envío sigue por su cuenta: se espera a que termine.
  Future<void> settle() => Future.delayed(const Duration(milliseconds: 60));

  Future<void> report() async {
    final bytes = Uint8List.fromList([0xFF, 0xD8, 1, 2]);
    await store.report(
      order: Order.fromJson(orderJson()),
      kind: IncidentKind.mechanical,
      severity: Severity.high,
      title: 'Fuga de aceite',
      description: 'Bajo el motor',
      files: [
        (
          MediaFile(
            id: 'm1',
            name: 'foto.jpg',
            contentType: 'image/jpeg',
            size: bytes.length,
            sha256: 'ab' * 32,
          ),
          bytes,
        ),
      ],
    );
    await settle();
  }

  test('reporta y sube la foto por la dirección de la app', () async {
    await report();
    expect(backend.log, ['reporte']);
    expect(backend.uploads, [
      'http://pc:4300/objetos/localhost:9000/nexus-evidencias/org/blobs/'
          '${'ab' * 32}.jpg?X-Amz-Signature=abc',
    ]);
    expect(store.waitingCount, 0);
    expect(media.files, isEmpty);
  });

  test('sin conexión guarda reporte y foto aunque se cierre la app', () async {
    backend.down = true;
    await report();
    expect(store.newReports.single.title, 'Fuga de aceite');
    store.dispose();

    store = IncidentsStore(api, prefs, api.user!, media);
    expect(store.newReports, hasLength(1));
    backend.down = false;
    await store.refresh();
    expect(backend.log, ['reporte']);
    expect(backend.uploads, hasLength(1));
    expect(store.newReports, isEmpty);
    expect(store.waitingCount, 0);
  });

  test('si se pierde la respuesta, no reporta dos veces', () async {
    backend.loseNextReply = true;
    await report();
    expect(store.newReports, hasLength(1));
    await store.refresh();
    expect(backend.log, ['reporte']);
    expect(store.incidents, hasLength(1));
    expect(store.waitingCount, 0);
  });

  test(
    'con el almacenamiento caído, el reporte llega y la foto espera',
    () async {
      backend.storageDown = true;
      await report();
      final id = store.incidents.single.id;
      expect(backend.log, ['reporte']);
      expect(store.online, isTrue);
      expect(store.filesWaiting(id), 1);
      expect(media.files, hasLength(1));

      // Otros cambios no quedan detenidos por la foto.
      await store.diagnose(store.incidents.single, 'Empaque roto');
      await settle();
      expect(backend.log.last, 'inc-1:Empaque roto');

      backend.storageDown = false;
      await store.refresh();
      expect(store.filesWaiting(id), 0);
      expect(media.files, isEmpty);
    },
  );

  test('el técnico avanza el incidente sin conexión', () async {
    backend.incidents['inc-1'] = incidentJson();
    await store.refresh();
    backend.down = true;
    await store.advance(store.incidents.single, IncidentStatus.inReview);
    await store.diagnose(store.incidents.single, 'Empaque roto');
    await store.advance(store.incidents.single, IncidentStatus.resolved);
    await settle();
    expect(store.incident('inc-1')!.status, IncidentStatus.resolved);
    expect(store.newDiagnoses('inc-1'), ['Empaque roto']);

    backend.down = false;
    await store.refresh();
    expect(backend.log, [
      'inc-1:IN_REVIEW',
      'inc-1:Empaque roto',
      'inc-1:RESOLVED',
    ]);
    expect(store.waitingCount, 0);
  });

  test('reconoce el tipo del archivo por su contenido', () {
    Uint8List box(String brand) =>
        Uint8List.fromList([0, 0, 0, 20, ...ascii.encode('ftyp$brand')]);
    expect(mediaType(box('qt  ')), 'video/quicktime');
    expect(mediaType(box('isom')), 'video/mp4');
    expect(mediaType(box('heic')), 'image/heic');
    expect(
      mediaType(Uint8List.fromList(ascii.encode('%PDF-1.7 ....'))),
      isNull,
    );
  });
}
