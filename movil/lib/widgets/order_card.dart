import 'package:material_ui/material_ui.dart';

import '../core/models.dart';
import '../core/theme.dart';
import '../core/time.dart';
import 'panel.dart';
import 'plate.dart';
import 'progress_lane.dart';
import 'status_pill.dart';

class OrderCard extends StatelessWidget {
  const OrderCard({
    super.key,
    required this.order,
    required this.company,
    required this.waiting,
    required this.onTap,
  });

  final Order order;
  final String? company;
  final bool waiting;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Panel(
    onTap: onTap,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Plate(order.plate),
            const SizedBox(width: 12),
            Expanded(
              child: Align(
                alignment: Alignment.centerRight,
                child: StatusPill.order(order),
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        Text(
          order.model ?? 'Vehículo',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: Type.section,
        ),
        const SizedBox(height: 2),
        Row(
          children: [
            Expanded(
              child: Text(
                company == null
                    ? order.typeLabel
                    : '${order.typeLabel} · $company',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: Type.muted,
              ),
            ),
            const SizedBox(width: 12),
            if (waiting)
              const WaitingNote('Por enviar')
            else
              Text(timeAgo(order.createdAt), style: Type.muted),
          ],
        ),
        // Antes de aceptar no hay avance que mostrar.
        if ((order.progress ?? 0) > 0) ...[
          const SizedBox(height: 14),
          ProgressLane(order),
        ],
      ],
    ),
  );
}
