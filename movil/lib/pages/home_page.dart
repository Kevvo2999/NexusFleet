import 'dart:async';

import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/api.dart';
import '../core/models.dart';
import '../core/notices.dart';
import '../core/theme.dart';
import '../data/incidents_store.dart';
import '../data/media_store.dart';
import '../data/notices_store.dart';
import '../data/orders_store.dart';
import '../data/realtime.dart';
import '../widgets/page_header.dart';
import '../widgets/status_pill.dart';
import 'incident_page.dart';
import 'incidents_page.dart';
import 'notices_page.dart';
import 'order_page.dart';
import 'orders_page.dart';

/// Pantalla principal de una sesión: guarda los datos y los mantiene al día.
class HomePage extends StatefulWidget {
  const HomePage({
    super.key,
    required this.api,
    required this.prefs,
    required this.media,
    required this.user,
  });

  final Api api;
  final SharedPreferences prefs;
  final MediaStore media;
  final User user;

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> with WidgetsBindingObserver {
  late final _orders = OrdersStore(widget.api, widget.prefs, widget.user);
  late final _incidents = IncidentsStore(
    widget.api,
    widget.prefs,
    widget.user,
    widget.media,
  );
  late final _notices = NoticesStore(
    widget.api,
    widget.prefs,
    widget.user,
    onArrival: _announce,
  );
  late final _realtime = Realtime(widget.api, onStale: _refresh);
  Timer? _settle;
  int _page = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _refresh();
    unawaited(_notices.refresh());
    unawaited(_realtime.connect());
  }

  void _refresh() {
    unawaited(_orders.refresh());
    unawaited(_incidents.refresh());
    // El aviso se guarda un poco después de que el cambio llega en vivo.
    _settle?.cancel();
    _settle = Timer(const Duration(milliseconds: 1500), _notices.refresh);
  }

  /// Un pedido nuevo se anuncia en cualquier pantalla de la app.
  void _announce(Notice notice) {
    if (!mounted ||
        !const {
          'orden.creada',
          'incidente.derivado',
        }.contains(notice.eventType)) {
      return;
    }
    ScaffoldMessenger.of(context)
      ..clearSnackBars()
      ..showSnackBar(
        SnackBar(
          persist: false,
          duration: const Duration(seconds: 8),
          content: Text('${notice.title}. ${notice.body}'),
          action: SnackBarAction(
            label: 'Ver',
            textColor: Nexus.focus,
            onPressed: () => _openNotice(notice),
          ),
        ),
      );
  }

  void _openNotice(Notice notice) {
    unawaited(_notices.markRead(notice));
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => notice.isOrder
            ? OrderPage(
                store: _orders,
                incidents: _incidents,
                user: widget.user,
                orderId: notice.entityId,
              )
            : IncidentPage(store: _incidents, id: notice.entityId),
      ),
    );
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state != AppLifecycleState.resumed) return;
    _refresh();
    _realtime.resume();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _realtime.dispose();
    _settle?.cancel();
    _orders.dispose();
    _incidents.dispose();
    _notices.dispose();
    // Cubre también la sesión vencida, no solo el botón de cerrar sesión.
    unawaited(_orders.clearCache());
    unawaited(_incidents.clearCache());
    unawaited(_notices.clearCache());
    super.dispose();
  }

  void _openAccount() {
    final waiting = _orders.waitingCount + _incidents.waitingCount;
    showModalBottomSheet<void>(
      context: context,
      builder: (sheet) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(
            Space.gutter,
            0,
            Space.gutter,
            Space.gutter,
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Avatar(widget.user.fullName, size: 52),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(widget.user.fullName, style: Type.section),
                        Text(widget.user.roleLabel, style: Type.muted),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 20),
              if (waiting > 0)
                const WaitingNote(
                  'Tienes cambios sin enviar. Se guardan en este teléfono y se '
                  'envían cuando vuelvas a ingresar con esta cuenta.',
                )
              else
                const Text(
                  'Todos tus cambios están enviados.',
                  style: Type.muted,
                ),
              const SizedBox(height: 20),
              OutlinedButton.icon(
                onPressed: () {
                  Navigator.pop(sheet);
                  unawaited(widget.api.logout());
                },
                icon: const Icon(LucideIcons.logOut),
                label: const Text('Cerrar sesión'),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final account = AccountButton(
      name: widget.user.fullName,
      onTap: _openAccount,
    );
    return Scaffold(
      body: SafeArea(
        bottom: false,
        child: IndexedStack(
          index: _page,
          children: [
            OrdersPage(
              store: _orders,
              incidents: _incidents,
              user: widget.user,
              account: account,
            ),
            IncidentsPage(store: _incidents, account: account),
            NoticesPage(store: _notices, onOpen: _openNotice, account: account),
          ],
        ),
      ),
      bottomNavigationBar: DecoratedBox(
        decoration: const BoxDecoration(
          border: Border(top: BorderSide(color: Nexus.line)),
        ),
        child: ListenableBuilder(
          listenable: Listenable.merge([_orders, _incidents, _notices]),
          builder: (context, _) => NavigationBar(
            selectedIndex: _page,
            onDestinationSelected: (page) => setState(() => _page = page),
            destinations: [
              const NavigationDestination(
                icon: Icon(LucideIcons.clipboardList),
                label: 'Órdenes',
              ),
              const NavigationDestination(
                icon: Icon(LucideIcons.triangleAlert),
                label: 'Incidentes',
              ),
              NavigationDestination(
                icon: Badge.count(
                  count: _notices.unread,
                  isLabelVisible: _notices.unread > 0,
                  child: const Icon(LucideIcons.bell),
                ),
                label: 'Avisos',
              ),
            ],
          ),
        ),
      ),
    );
  }
}
