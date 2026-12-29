import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Texto de una lista vacía. Es desplazable para que también se pueda deslizar
/// hacia abajo y actualizar.
class EmptyMessage extends StatelessWidget {
  const EmptyMessage(this.text, {super.key, required this.icon, this.onRetry});

  final String text;
  final IconData icon;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => ListView(
    physics: const AlwaysScrollableScrollPhysics(),
    padding: const EdgeInsets.fromLTRB(40, 64, 40, 32),
    children: [
      ExcludeSemantics(child: Icon(icon, size: 40, color: Nexus.muted)),
      const SizedBox(height: 16),
      Text(
        text,
        textAlign: TextAlign.center,
        style: Type.body.copyWith(color: Nexus.muted),
      ),
      if (onRetry != null) ...[
        const SizedBox(height: 20),
        OutlinedButton(
          onPressed: onRetry,
          child: const Text('Intentar de nuevo'),
        ),
      ],
    ],
  );
}
