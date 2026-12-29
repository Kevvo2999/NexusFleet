import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/models.dart';
import '../core/theme.dart';
import '../data/incidents_store.dart';
import '../data/orders_store.dart';
import '../widgets/empty_message.dart';
import '../widgets/order_card.dart';
import '../widgets/page_header.dart';
import '../widgets/segments.dart';
import '../widgets/skeleton.dart';
import '../widgets/sync_strip.dart';
import 'order_page.dart';

enum _Tab {
  pending('Pendientes', 'No hay órdenes pendientes.'),
  active('En curso', 'No hay trabajos en curso.'),
  closed('Terminadas', 'Todavía no hay órdenes terminadas.');

  const _Tab(this.label, this.empty);

  final String label;
  final String empty;

  bool contains(Order order) => switch (this) {
    pending => order.status == OrderStatus.pending,
    active =>
      order.status == OrderStatus.accepted ||
          order.status == OrderStatus.inProgress ||
          order.awaitsDelivery,
    closed => order.status.isClosed && !order.awaitsDelivery,
  };
}

class OrdersPage extends StatefulWidget {
  const OrdersPage({
    super.key,
    required this.store,
    required this.incidents,
    required this.user,
    required this.account,
  });

  final OrdersStore store;
  final IncidentsStore incidents;
  final User user;
  final Widget account;

  @override
  State<OrdersPage> createState() => _OrdersPageState();
}

class _OrdersPageState extends State<OrdersPage> {
  OrdersStore get _store => widget.store;
  final _search = TextEditingController();
  _Tab? _chosen;
  bool _searching = false;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _toggleSearch() => setState(() {
    _searching = !_searching;
    _search.clear();
  });

  void _open(Order order) => Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => OrderPage(
        store: _store,
        incidents: widget.incidents,
        user: widget.user,
        orderId: order.id,
      ),
    ),
  );

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      PageHeader(
        title: 'Órdenes',
        actions: [
          IconButton(
            tooltip: _searching ? 'Cerrar búsqueda' : 'Buscar',
            onPressed: _toggleSearch,
            icon: Icon(_searching ? LucideIcons.x : LucideIcons.search),
          ),
          widget.account,
        ],
      ),
      SyncStrip(store: _store),
      Expanded(
        child: ListenableBuilder(
          listenable: Listenable.merge([_store, _search]),
          builder: (context, _) => _content(_store.orders),
        ),
      ),
    ],
  );

  Widget _content(List<Order> orders) {
    // Al abrir la app se muestra el primer grupo que tenga trabajo.
    final tab =
        _chosen ??
        _Tab.values.firstWhere(
          (tab) => orders.any(tab.contains),
          orElse: () => _Tab.pending,
        );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_searching)
          Padding(
            padding: const EdgeInsets.fromLTRB(
              Space.gutter,
              4,
              Space.gutter,
              12,
            ),
            child: TextField(
              controller: _search,
              autofocus: true,
              autocorrect: false,
              textInputAction: TextInputAction.search,
              decoration: const InputDecoration(
                hintText: 'Placa, modelo o empresa',
                prefixIcon: Icon(LucideIcons.search, color: Nexus.muted),
              ),
            ),
          )
        else
          Segments(
            items: [
              for (final tab in _Tab.values)
                (tab.label, orders.where(tab.contains).length),
            ],
            selected: tab.index,
            onSelected: (index) => setState(() => _chosen = _Tab.values[index]),
          ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: _store.refresh,
            color: Nexus.text,
            backgroundColor: Nexus.raised,
            child: AnimatedSwitcher(
              duration: Duration(milliseconds: reduceMotion(context) ? 0 : 200),
              child: KeyedSubtree(
                key: ValueKey(_searching ? 'búsqueda' : tab),
                child: _searching ? _results(orders) : _group(tab, orders),
              ),
            ),
          ),
        ),
      ],
    );
  }

  Widget _results(List<Order> orders) {
    String plain(String text) => text.toLowerCase().replaceAll('-', '');
    final words = plain(_search.text.trim());
    final found = [
      for (final order in orders)
        if (plain(
          '${order.plate} ${order.model} ${_store.counterpartName(order)}',
        ).contains(words))
          order,
    ];
    return found.isEmpty
        ? EmptyMessage(
            'Ninguna orden coincide con «${_search.text.trim()}».',
            icon: LucideIcons.searchX,
          )
        : _list(found);
  }

  Widget _group(_Tab tab, List<Order> orders) {
    if (!_store.loadedOnce && !_store.hasCache) {
      return _store.error == null
          ? const ListSkeleton()
          : EmptyMessage(
              _store.error!,
              icon: LucideIcons.cloudOff,
              onRetry: _store.refresh,
            );
    }
    final visible = orders.where(tab.contains).toList();
    if (visible.isEmpty) {
      return EmptyMessage(tab.empty, icon: LucideIcons.clipboardList);
    }
    // En curso va primero lo que está más cerca de terminar.
    if (tab == _Tab.active) {
      visible.sort((a, b) {
        final order = b.status.step!.compareTo(a.status.step!);
        return order != 0 ? order : a.createdAt.compareTo(b.createdAt);
      });
    }
    return _list(visible);
  }

  Widget _list(List<Order> orders) => ListView.separated(
    physics: const AlwaysScrollableScrollPhysics(),
    keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
    padding: const EdgeInsets.fromLTRB(Space.gutter, 0, Space.gutter, 24),
    itemCount: orders.length,
    separatorBuilder: (_, _) => const SizedBox(height: 12),
    itemBuilder: (_, index) {
      final order = orders[index];
      return OrderCard(
        key: ValueKey(order.id),
        order: order,
        company: _store.counterpartName(order),
        waiting: _store.isWaiting(order.id),
        onTap: () => _open(order),
      );
    },
  );
}
