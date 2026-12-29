import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/incidents.dart';
import '../core/models.dart';
import '../core/theme.dart';

/// Estado con icono, texto y color: se distingue aunque no se vean los colores.
class StatusPill extends StatelessWidget {
  const StatusPill({
    super.key,
    required this.label,
    required this.color,
    required this.icon,
  });

  StatusPill.order(Order order, {super.key})
    : label = order.statusLabel,
      color = orderColor(order),
      icon = order.delivery != null
          ? LucideIcons.badgeCheck
          : order.awaitsDelivery
          ? LucideIcons.keyRound
          : switch (order.status) {
              OrderStatus.pending => LucideIcons.clock,
              OrderStatus.accepted => LucideIcons.calendarCheck,
              OrderStatus.inProgress => LucideIcons.loader,
              OrderStatus.completed => LucideIcons.circleCheck,
              OrderStatus.rejected || OrderStatus.cancelled => LucideIcons.ban,
            };

  StatusPill.incident(IncidentStatus status, {super.key})
    : label = status.label,
      color = incidentColor(status),
      icon = switch (status) {
        IncidentStatus.reported => LucideIcons.flag,
        IncidentStatus.inReview => LucideIcons.search,
        IncidentStatus.resolved => LucideIcons.circleCheck,
        IncidentStatus.closed => LucideIcons.circleCheck,
        IncidentStatus.dismissed => LucideIcons.ban,
      };

  final String label;
  final Color color;
  final IconData icon;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.fromLTRB(8, 3, 9, 3),
    decoration: BoxDecoration(
      color: color.withValues(alpha: .15),
      borderRadius: BorderRadius.circular(Corner.badge),
    ),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        ExcludeSemantics(child: Icon(icon, size: 14, color: color)),
        const SizedBox(width: 6),
        Flexible(
          child: Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: Type.small.copyWith(
              color: color,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ],
    ),
  );
}

/// Algo que está en el teléfono y aún no llega al servidor.
class WaitingNote extends StatelessWidget {
  const WaitingNote(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      const Icon(LucideIcons.cloudUpload, size: 16, color: Nexus.working),
      const SizedBox(width: 6),
      Flexible(
        child: Text(text, style: Type.small.copyWith(color: Nexus.working)),
      ),
    ],
  );
}
