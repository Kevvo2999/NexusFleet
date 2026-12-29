import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Grupos de una lista, con cuántos elementos tiene cada uno.
class Segments extends StatelessWidget {
  const Segments({
    super.key,
    required this.items,
    required this.selected,
    required this.onSelected,
  });

  final List<(String label, int count)> items;
  final int selected;
  final void Function(int index) onSelected;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.fromLTRB(Space.gutter, 4, Space.gutter, 12),
    padding: const EdgeInsets.all(3),
    decoration: BoxDecoration(
      color: Nexus.surface,
      borderRadius: BorderRadius.circular(Corner.control + 3),
      border: Border.all(color: Nexus.line),
    ),
    child: Row(
      children: [
        for (final (index, (label, count)) in items.indexed)
          Expanded(child: _segment(context, index, label, count)),
      ],
    ),
  );

  Widget _segment(BuildContext context, int index, String label, int count) {
    final active = index == selected;
    return Semantics(
      button: true,
      selected: active,
      label: '$label, $count',
      excludeSemantics: true,
      child: InkWell(
        onTap: () => onSelected(index),
        borderRadius: BorderRadius.circular(Corner.control),
        child: AnimatedContainer(
          duration: Duration(milliseconds: reduceMotion(context) ? 0 : 180),
          height: 44,
          alignment: Alignment.center,
          padding: const EdgeInsets.symmetric(horizontal: 4),
          decoration: BoxDecoration(
            color: active ? Nexus.raised : Colors.transparent,
            borderRadius: BorderRadius.circular(Corner.control),
          ),
          child: FittedBox(
            child: Text.rich(
              TextSpan(
                text: label,
                children: [
                  TextSpan(
                    text: '  $count',
                    style: const TextStyle(
                      color: Nexus.muted,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
              style: Type.small.copyWith(
                fontWeight: FontWeight.w600,
                color: active ? Nexus.text : Nexus.muted,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
