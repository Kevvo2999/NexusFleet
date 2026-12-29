import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:nexus_movil/core/api.dart';
import 'package:nexus_movil/core/theme.dart';
import 'package:nexus_movil/data/incidents_store.dart';
import 'package:nexus_movil/data/notices_store.dart';
import 'package:nexus_movil/data/orders_store.dart';
import 'package:nexus_movil/pages/delivery_page.dart';
import 'package:nexus_movil/pages/incident_page.dart';
import 'package:nexus_movil/pages/incidents_page.dart';
import 'package:nexus_movil/pages/login_page.dart';
import 'package:nexus_movil/pages/notices_page.dart';
import 'package:nexus_movil/pages/order_page.dart';
import 'package:nexus_movil/pages/orders_page.dart';
import 'package:nexus_movil/pages/report_page.dart';
import 'package:nexus_movil/pages/work_page.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'helpers.dart';

/// Ninguna pantalla debe cortar su contenido: la prueba falla si algo se
/// desborda en un teléfono chico, acostado o con la letra grande.
void main() {
  setUpAll(() async {
    // Con la tipografía real, para que las medidas sean las de la app.
    for (final (family, files) in [
      ('Barlow', ['Barlow-Regular', 'Barlow-Medium', 'Barlow-SemiBold']),
      ('Barlow Condensed', ['BarlowCondensed-SemiBold']),
    ]) {
      final loader = FontLoader(family);
      for (final file in files) {
        loader.addFont(rootBundle.load('assets/fonts/$file.ttf'));
      }
      await loader.load();
    }
  });

  for (final (name, size, scale) in [
    ('chica', const Size(375, 667), 1.0),
    ('chica con letra grande', const Size(375, 667), 1.6),
    ('acostada', const Size(844, 390), 1.0),
  ]) {
    testWidgets('las pantallas caben en una pantalla $name', (tester) async {
      tester.view.physicalSize = size;
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);

      SharedPreferences.setMockInitialValues({});
      final prefs = await SharedPreferences.getInstance();
      final work = {
        'worker_id': 'wrk-1',
        'worker_name': 'María Fernanda Santillán',
        'service': 'Lavado completo, aspirado y encerado a mano',
        'vehicle_color': 'Blanco perla',
        'has_baby_seat': true,
      };
      final backend = FakeBackend([
        orderJson(),
        {...orderJson(id: 'ord-2', status: 'COMPLETED'), ...work},
        orderJson(id: 'ord-3', status: 'IN_PROGRESS'),
      ])..addNotice('ntf-1');
      backend.incidents['inc-1'] = incidentJson();
      final api = Api(
        prefs,
        client: MockClient(backend.call),
        base: Uri.parse('http://pc:4300/'),
      );
      await api.login('operador@demo.nexus.ec', 'clave');
      final user = api.user!;
      final orders = OrdersStore(api, prefs, user);
      final incidents = IncidentsStore(api, prefs, user, MemoryMedia());
      final notices = NoticesStore(api, prefs, user);
      await orders.refresh();
      await incidents.refresh();
      await notices.refresh();

      OrderPage page(String id) => OrderPage(
        store: orders,
        incidents: incidents,
        user: user,
        orderId: id,
      );
      const account = SizedBox(width: 48);
      final order = orders.order('ord-2')!;
      for (final screen in <Widget>[
        LoginPage(api: api),
        Scaffold(
          body: OrdersPage(
            store: orders,
            incidents: incidents,
            user: user,
            account: account,
          ),
        ),
        page('ord-1'),
        page('ord-2'),
        page('ord-3'),
        WorkPage(store: orders, order: order),
        DeliveryPage(store: orders, order: order),
        ReportPage(store: incidents, order: order),
        Scaffold(
          body: IncidentsPage(store: incidents, account: account),
        ),
        IncidentPage(store: incidents, id: 'inc-1'),
        Scaffold(
          body: NoticesPage(store: notices, onOpen: (_) {}, account: account),
        ),
      ]) {
        await tester.pumpWidget(
          MaterialApp(
            key: UniqueKey(),
            theme: nexusTheme(),
            home: Builder(
              builder: (context) => MediaQuery(
                data: MediaQuery.of(context).copyWith(
                  disableAnimations: true,
                  textScaler: TextScaler.linear(scale),
                ),
                child: screen,
              ),
            ),
          ),
        );
        await tester.pump(const Duration(milliseconds: 400));
        expect(tester.takeException(), isNull, reason: '$screen');
      }
      await tester.pumpWidget(const SizedBox());
      orders.dispose();
      incidents.dispose();
      notices.dispose();
    });
  }
}
