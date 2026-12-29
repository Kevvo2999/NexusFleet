import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';
import '../data/sync_store.dart';

/// Avisa si no hay conexión, si quedan cambios por enviar o si el servidor no
/// aceptó alguno. Si todo está al día no ocupa espacio.
class SyncStrip extends StatelessWidget {
  const SyncStrip({super.key, required this.store});

  final SyncStore store;

  @override
  Widget build(BuildContext context) => AnimatedSize(
    duration: Duration(milliseconds: reduceMotion(context) ? 1 : 200),
    curve: Motion.curve,
    alignment: Alignment.topCenter,
    child: _content(),
  );

  Widget _content() {
    final rejected = store.rejected;
    if (rejected != null) {
      return _Strip(
        color: Nexus.bad,
        icon: LucideIcons.circleAlert,
        text: rejected,
        action: TextButton(
          onPressed: store.dismissRejected,
          child: const Text('Entendido'),
        ),
      );
    }
    final count = store.waitingCount;
    final waiting = count == 1
        ? '1 cambio por enviar.'
        : '$count cambios por enviar.';
    if (store.online == false) {
      return _Strip(
        color: Nexus.working,
        icon: LucideIcons.cloudOff,
        text: count == 0
            ? 'Sin conexión. Puedes seguir trabajando: los cambios se guardan '
                  'en el teléfono.'
            : 'Sin conexión. $waiting Se enviarán solos.',
      );
    }
    return const SizedBox(width: double.infinity);
  }
}

class _Strip extends StatelessWidget {
  const _Strip({
    required this.color,
    required this.icon,
    required this.text,
    this.action,
  });

  final Color color;
  final IconData icon;
  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Container(
      margin: const EdgeInsets.fromLTRB(16, 0, 16, 10),
      padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
      decoration: BoxDecoration(
        color: color.withValues(alpha: .15),
        borderRadius: BorderRadius.circular(Corner.control),
      ),
      child: Row(
        children: [
          Icon(icon, color: color, size: 20),
          const SizedBox(width: 10),
          Expanded(child: Text(text, style: Type.small)),
          ?action,
        ],
      ),
    ),
  );
}
