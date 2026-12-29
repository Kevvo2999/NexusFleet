import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nexus_movil/core/api.dart';
import 'package:nexus_movil/core/theme.dart';
import 'package:nexus_movil/data/incidents_store.dart';
import 'package:nexus_movil/data/orders_store.dart';
import 'package:nexus_movil/pages/login_page.dart';
import 'package:nexus_movil/pages/order_page.dart';
import 'package:nexus_movil/widgets/signature_pad.dart';
import 'package:nexus_movil/widgets/slide_action.dart';
import 'package:nexus_movil/widgets/status_pill.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

void main() {
  Future<(Api, SharedPreferences)> session(FakeBackend backend) async {
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final api = Api(
      prefs,
      client: MockClient(backend.call),
      base: Uri.parse('http://pc:4300/'),
    );
    return (api, prefs);
  }

  Widget app(Widget home) => MaterialApp(
    theme: nexusTheme(),
    home: MediaQuery(
      data: const MediaQueryData(disableAnimations: true, size: Size(390, 780)),
      child: home,
    ),
  );

  testWidgets('deslizar acepta la orden; un deslizamiento corto no', (
    tester,
  ) async {
    final backend = FakeBackend();
    final (api, prefs) = await session(backend);
    await api.login('operador@demo.nexus.ec', 'clave');
    final store = OrdersStore(api, prefs, api.user!);
    addTearDown(store.dispose);
    final incidents = IncidentsStore(api, prefs, api.user!, MemoryMedia());
    addTearDown(incidents.dispose);
    await store.refresh();
    await tester.pumpWidget(
      app(
        OrderPage(
          store: store,
          incidents: incidents,
          user: api.user!,
          orderId: 'ord-1',
        ),
      ),
    );

    await tester.drag(find.byType(SlideAction), const Offset(120, 0));
    await tester.pumpAndSettle();
    expect(backend.log, isEmpty);

    await tester.drag(find.byType(SlideAction), const Offset(900, 0));
    await tester.pumpAndSettle();
    expect(backend.log, ['ord-1:ACCEPTED']);
    expect(find.widgetWithText(StatusPill, 'Aceptada'), findsOneWidget);
    expect(find.text('Desliza para empezar'), findsOneWidget);

    // Quien no pueda deslizar toca el botón y confirma en la hoja.
    await tester.tap(find.byType(SlideAction));
    await tester.pumpAndSettle();
    expect(backend.log, hasLength(1));
    await tester.tap(find.widgetWithText(FilledButton, 'Empezar el trabajo'));
    await tester.pumpAndSettle();
    expect(backend.log, ['ord-1:ACCEPTED', 'ord-1:IN_PROGRESS']);
  });

  testWidgets('registra el trabajo y entrega con firma', (tester) async {
    final backend = FakeBackend([orderJson(status: 'COMPLETED')]);
    final (api, prefs) = await session(backend);
    await api.login('operador@demo.nexus.ec', 'clave');
    final store = OrdersStore(api, prefs, api.user!);
    addTearDown(store.dispose);
    final incidents = IncidentsStore(api, prefs, api.user!, MemoryMedia());
    addTearDown(incidents.dispose);
    await store.refresh();
    await tester.pumpWidget(
      app(
        OrderPage(
          store: store,
          incidents: incidents,
          user: api.user!,
          orderId: 'ord-1',
        ),
      ),
    );
    expect(find.widgetWithText(StatusPill, 'Por entregar'), findsOneWidget);

    await tester.tap(find.text('Registrar trabajo'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Guardar trabajo'));
    await tester.pumpAndSettle();
    expect(find.text('Elige quién hizo el trabajo.'), findsOneWidget);
    await tester.tap(find.text('Rosa Paz'));
    await tester.enterText(find.byType(TextField).first, 'Lavado completo');
    await tester.tap(find.text('Rojo'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Guardar trabajo'));
    await tester.pumpAndSettle();
    expect(backend.orders['ord-1']!['worker_id'], 'wrk-2');
    expect(backend.orders['ord-1']!['vehicle_color'], 'Rojo');

    await tester.tap(find.text('Entregar con firma'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'Marta León');
    await tester.tap(find.text('Entregar vehículo').last);
    await tester.pumpAndSettle();
    expect(find.text('Falta la firma.'), findsOneWidget);

    await tester.drag(find.byType(SignaturePad), const Offset(120, 40));
    await tester.pump();
    // Convertir la firma en imagen ocurre fuera del reloj de la prueba.
    await tester.runAsync(() async {
      await tester.tap(find.text('Entregar vehículo').last);
      await Future<void>.delayed(const Duration(milliseconds: 300));
    });
    await tester.pumpAndSettle();
    expect(backend.log, ['ord-1:trabajo', 'ord-1:entrega']);
    expect(
      backend.orders['ord-1']!['signature_png'],
      startsWith('iVBORw0KGgo'),
    );
    expect(find.widgetWithText(StatusPill, 'Entregada'), findsOneWidget);
  });

  testWidgets('el ingreso muestra el error del servidor', (tester) async {
    final (api, _) = await session(FakeBackend()..rejectSession = true);
    await tester.pumpWidget(app(LoginPage(api: api)));
    await tester.enterText(find.byType(TextField).first, 'a@b.ec');
    await tester.enterText(find.byType(TextField).last, 'mala');
    await tester.ensureVisible(find.text('Ingresar'));
    await tester.tap(find.text('Ingresar'));
    await tester.pumpAndSettle();
    expect(find.text('Email o contraseña incorrectos.'), findsOneWidget);
  });
}
