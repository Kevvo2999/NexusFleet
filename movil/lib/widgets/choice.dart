import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Opción que se elige con un toque. La marca evita depender del color.
class Choice extends StatelessWidget {
  const Choice({
    super.key,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    selected: selected,
    child: Material(
      color: selected ? Nexus.raised : Nexus.surface,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(Corner.control),
        side: BorderSide(
          color: selected ? Nexus.text : Nexus.control,
          width: selected ? 1.5 : 1,
        ),
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 48),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (selected) ...[
                  const Icon(LucideIcons.check, size: 16),
                  const SizedBox(width: 6),
                ],
                Flexible(child: Text(label, style: Type.strong)),
              ],
            ),
          ),
        ),
      ),
    ),
  );
}

class Choices extends StatelessWidget {
  const Choices({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) =>
      Wrap(spacing: 8, runSpacing: 8, children: children);
}
