import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Encabezado de una pestaña, con sus acciones a la derecha.
class PageHeader extends StatelessWidget {
  const PageHeader({super.key, required this.title, this.actions = const []});

  final String title;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(Space.gutter, 12, 8, 8),
    child: Row(
      children: [
        Image.asset(
          'assets/images/marca.png',
          width: 32,
          height: 32,
          excludeFromSemantics: true,
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Semantics(
            header: true,
            child: Text(title, maxLines: 1, style: Type.title),
          ),
        ),
        ...actions,
      ],
    ),
  );
}

/// Encabezado de una pantalla abierta desde otra.
class BackHeader extends StatelessWidget {
  const BackHeader({super.key, required this.title, this.trailing});

  final String title;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => SizedBox(
    height: 56,
    child: Row(
      children: [
        IconButton(
          tooltip: 'Volver',
          padding: const EdgeInsets.all(16),
          onPressed: () => Navigator.pop(context),
          icon: const Icon(LucideIcons.chevronLeft, size: 20),
        ),
        Expanded(
          child: Semantics(
            header: true,
            child: Text(
              title,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: Type.section,
            ),
          ),
        ),
        if (trailing != null)
          Padding(
            padding: const EdgeInsets.only(right: Space.gutter),
            child: trailing,
          ),
      ],
    ),
  );
}

/// Iniciales de quien usa la app; abre su cuenta.
class AccountButton extends StatelessWidget {
  const AccountButton({super.key, required this.name, required this.onTap});

  final String name;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) =>
      IconButton(tooltip: 'Tu cuenta', onPressed: onTap, icon: Avatar(name));
}

class Avatar extends StatelessWidget {
  const Avatar(this.name, {super.key, this.size = 34});

  final String name;
  final double size;

  @override
  Widget build(BuildContext context) {
    final words = name.trim().split(RegExp(r'\s+')).where((w) => w.isNotEmpty);
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: Nexus.raised,
          shape: BoxShape.circle,
          border: Border.all(color: Nexus.line),
        ),
        child: Text(
          words.take(2).map((w) => w.characters.first.toUpperCase()).join(),
          textScaler: TextScaler.noScaling,
          style: TextStyle(
            fontSize: size * .4,
            height: 1,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
    );
  }
}
