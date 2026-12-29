import 'dart:async';

import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/models.dart';
import '../core/theme.dart';
import '../core/time.dart';
import '../data/incidents_store.dart';
import '../data/orders_store.dart';
import '../widgets/empty_message.dart';
import '../widgets/form_shell.dart';
import '../widgets/page_header.dart';
import '../widgets/panel.dart';
import '../widgets/progress_lane.dart';
import '../widgets/sheet.dart';
import '../widgets/signature_view.dart';
import '../widgets/slide_action.dart';
import '../widgets/status_pill.dart';
import '../widgets/sync_strip.dart';
import 'delivery_page.dart';
import 'report_page.dart';
import 'work_page.dart';

class OrderPage extends StatelessWidget {
  const OrderPage({
    super.key,
    required this.store,
    required this.incidents,
    required this.user,
    required this.orderId,
  });

  final OrdersStore store;
  final IncidentsStore incidents;
  final User user;
  final String orderId;

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: ListenableBuilder(
        listenable: store,
        builder: (context, _) {
          final order = store.order(orderId);
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              BackHeader(
                title: order?.typeLabel ?? 'Orden',
                trailing: order == null
                    ? null
                    : AnimatedSwitcher(
                        duration: Motion.state(context),
                        child: KeyedSubtree(
                          key: ValueKey(order.statusLabel),
                          child: StatusPill.order(order),
                        ),
                      ),
              ),
              SyncStrip(store: store),
              if (order == null)
                const Expanded(
                  child: EmptyMessage(
                    'Esta orden ya no está disponible.',
                    icon: LucideIcons.clipboardList,
                  ),
                )
              else ...[
                Expanded(child: _details(context, order)),
                ?_actions(context, order),
              ],
            ],
          );
        },
      ),
    ),
  );

  Widget _details(BuildContext context, Order order) {
    final company = store.counterpartName(order);
    final requested = order.requesterOrgId == user.organizationId;
    return ListView(
      padding: const EdgeInsets.fromLTRB(
        Space.gutter,
        8,
        Space.gutter,
        Space.section,
      ),
      children: [
        VehicleHero(
          plate: order.plate,
          name: order.model ?? 'Vehículo',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (order.status.step != null) ...[
                ProgressLane(order, labels: true),
                const SizedBox(height: 20),
              ],
              if (store.isWaiting(order.id)) ...[
                const WaitingNote('Guardado en el teléfono. Falta enviarlo.'),
                const SizedBox(height: 16),
              ],
              DataSheet([
                if (company != null)
                  (requested ? 'Atiende' : 'Solicita', company),
                ('Pedida', shortDate(order.createdAt)),
                if (order.notes != null) ('Notas', order.notes!),
              ]),
            ],
          ),
        ),
        ?_work(context, order),
        ?_delivery(order),
        if (order.status.step != null) ...[
          const SizedBox(height: Space.section),
          OutlinedButton.icon(
            onPressed: () => _report(context, order),
            icon: const Icon(LucideIcons.triangleAlert),
            label: const Text('Reportar un incidente'),
          ),
        ],
      ],
    );
  }

  Widget? _work(BuildContext context, Order order) {
    final work = order.work;
    final editable = order.canRegisterWork(user);
    if (work == null && !editable) return null;
    return Section(
      title: 'Trabajo realizado',
      action: work != null && editable
          ? TextButton(
              onPressed: () => _openWork(context, order),
              child: const Text('Editar'),
            )
          : null,
      child: work != null
          ? Panel(
              child: DataSheet([
                ('Lo hizo', work.workerName),
                ('Servicio', work.service),
                ('Color', work.color),
                ('Silla de bebé', work.babySeat ? 'Sí' : 'No'),
              ]),
            )
          // Con la orden terminada, el botón va abajo, a la vista.
          : order.awaitsDelivery
          ? const Text(
              'Regístralo para poder entregar el vehículo.',
              style: Type.muted,
            )
          : OutlinedButton.icon(
              onPressed: () => _openWork(context, order),
              icon: const Icon(LucideIcons.pencil),
              label: const Text('Registrar trabajo'),
            ),
    );
  }

  Widget? _delivery(Order order) {
    final delivery = order.delivery;
    if (delivery == null) return null;
    return Section(
      title: 'Entrega',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Panel(
            child: DataSheet([
              ('Recibió', delivery.signerName),
              ('Es', delivery.signerType.label),
              ('Fecha', shortDate(delivery.at)),
            ]),
          ),
          const SizedBox(height: 12),
          SignatureView(store: store, orderId: order.id),
        ],
      ),
    );
  }

  void _openWork(BuildContext context, Order order) => Navigator.of(context)
      .push(
        MaterialPageRoute<void>(
          builder: (_) => WorkPage(store: store, order: order),
        ),
      );

  void _openDelivery(BuildContext context, Order order) => Navigator.of(context)
      .push(
        MaterialPageRoute<void>(
          builder: (_) => DeliveryPage(store: store, order: order),
        ),
      );

  Future<void> _report(BuildContext context, Order order) async {
    final sent = await Navigator.of(context).push(
      MaterialPageRoute<bool>(
        builder: (_) => ReportPage(store: incidents, order: order),
      ),
    );
    if (sent != true || !context.mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(
        duration: Duration(seconds: 2),
        content: Text('Reporte guardado. Está en Incidentes.'),
      ),
    );
  }

  Widget? _actions(BuildContext context, Order order) {
    if (order.awaitsDelivery && order.canRegisterWork(user)) {
      final ready = order.canDeliver(user);
      return ActionBar(
        child: FilledButton(
          onPressed: () =>
              ready ? _openDelivery(context, order) : _openWork(context, order),
          child: Text(ready ? 'Entregar con firma' : 'Registrar trabajo'),
        ),
      );
    }
    final actions = order.actionsFor(user);
    if (actions.isEmpty) return null;
    final next = actions.first;
    if (next == OrderStatus.cancelled) {
      return ActionBar(
        child: OutlinedButton(
          onPressed: () => _askReason(context, order, next),
          child: const Text('Cancelar la solicitud'),
        ),
      );
    }
    final (label, action) = switch (next) {
      OrderStatus.accepted => ('Desliza para aceptar', 'Aceptar la orden'),
      OrderStatus.inProgress => ('Desliza para empezar', 'Empezar el trabajo'),
      _ => ('Desliza para completar', 'Completar el trabajo'),
    };
    return ActionBar(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // Encima, para que el botón principal no cambie de lugar entre pasos.
          if (actions.contains(OrderStatus.rejected))
            TextButton(
              onPressed: () => _askReason(context, order, OrderStatus.rejected),
              child: const Text('Rechazar'),
            ),
          SlideAction(
            // Cada paso estrena su botón: vuelve solo al inicio.
            key: ValueKey(next),
            label: label,
            action: action,
            onConfirmed: () => unawaited(store.change(order, next)),
          ),
        ],
      ),
    );
  }

  Future<void> _askReason(
    BuildContext context,
    Order order,
    OrderStatus to,
  ) async {
    final reason = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _ReasonSheet(rejecting: to == OrderStatus.rejected),
    );
    if (reason == null) return;
    await store.change(order, to, comment: reason.isEmpty ? null : reason);
  }
}

class _ReasonSheet extends StatefulWidget {
  const _ReasonSheet({required this.rejecting});

  final bool rejecting;

  @override
  State<_ReasonSheet> createState() => _ReasonSheetState();
}

class _ReasonSheetState extends State<_ReasonSheet> {
  final _reason = TextEditingController();

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => SheetBody(
    title: widget.rejecting ? 'Rechazar la orden' : 'Cancelar la solicitud',
    text: 'No se puede deshacer. La otra empresa verá el motivo.',
    children: [
      Field(
        label: 'Motivo (opcional)',
        child: TextField(
          controller: _reason,
          minLines: 2,
          maxLines: 4,
          maxLength: 500,
          textCapitalization: TextCapitalization.sentences,
          decoration: const InputDecoration(counterText: ''),
        ),
      ),
      FilledButton(
        onPressed: () => Navigator.pop(context, _reason.text.trim()),
        child: Text(widget.rejecting ? 'Rechazar orden' : 'Cancelar solicitud'),
      ),
    ],
  );
}
