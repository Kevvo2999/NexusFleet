import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';
import 'plate.dart';

/// Superficie que agrupa datos relacionados. Con [onTap] responde al toque.
class Panel extends StatelessWidget {
  const Panel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(Space.card),
    this.onTap,
  });

  final Widget child;
  final EdgeInsets padding;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) => Material(
    color: Nexus.surface,
    shape: RoundedRectangleBorder(
      borderRadius: BorderRadius.circular(Corner.panel),
      side: const BorderSide(color: Nexus.line),
    ),
    clipBehavior: Clip.antiAlias,
    child: InkWell(
      onTap: onTap,
      child: Padding(padding: padding, child: child),
    ),
  );
}

/// Grupo con título y, a la derecha, una acción opcional.
class Section extends StatelessWidget {
  const Section({
    super.key,
    required this.title,
    required this.child,
    this.action,
  });

  final String title;
  final Widget child;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: Space.section),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 44),
          child: Row(
            children: [
              Expanded(
                child: Semantics(
                  header: true,
                  child: Text(title, style: Type.section),
                ),
              ),
              ?action,
            ],
          ),
        ),
        const SizedBox(height: 4),
        child,
      ],
    ),
  );
}

/// Ficha técnica: el valor en grande y su nombre pequeño debajo, de dos en dos.
/// Un valor largo ocupa todo el ancho.
class DataSheet extends StatelessWidget {
  const DataSheet(this.items, {super.key});

  final List<(String label, String value)> items;

  @override
  Widget build(BuildContext context) {
    final rows = <List<(String, String)>>[];
    for (final item in items) {
      final previous = rows.lastOrNull;
      if (previous?.length == 1 && _short(previous!.first) && _short(item)) {
        previous.add(item);
      } else {
        rows.add([item]);
      }
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (index, row) in rows.indexed) ...[
          if (index > 0) const SizedBox(height: 16),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: _item(row.first)),
              if (row.length > 1) ...[
                const SizedBox(width: 16),
                Expanded(child: _item(row.last)),
              ] else if (_short(row.first))
                const Spacer(),
            ],
          ),
        ],
      ],
    );
  }

  static bool _short((String, String) item) => item.$2.length <= 24;

  Widget _item((String, String) item) => MergeSemantics(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(item.$2, style: Type.value),
        const SizedBox(height: 2),
        Text(item.$1, style: Type.muted),
      ],
    ),
  );
}

/// Barra fija con lo que toca hacer ahora, siempre al alcance del pulgar.
class ActionBar extends StatelessWidget {
  const ActionBar({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: const BoxDecoration(
      color: Nexus.surface,
      border: Border(top: BorderSide(color: Nexus.line)),
    ),
    child: SafeArea(
      top: false,
      minimum: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(Space.gutter, 12, Space.gutter, 0),
        child: child,
      ),
    ),
  );
}

/// Presentación del vehículo como en un estudio: placa, nombre y silueta. La
/// silueta es la misma para todos y solo decora.
class VehicleHero extends StatelessWidget {
  const VehicleHero({
    super.key,
    required this.plate,
    required this.name,
    required this.child,
  });

  final String? plate;
  final String name;

  /// Lo que sigue bajo el vehículo, dentro del mismo panel.
  final Widget child;

  @override
  Widget build(BuildContext context) => Panel(
    padding: EdgeInsets.zero,
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        DecoratedBox(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [Nexus.raised, Nexus.bar],
            ),
          ),
          child: Padding(
            padding: const EdgeInsets.fromLTRB(
              Space.card,
              Space.card,
              Space.card,
              4,
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Plate(plate, size: 24),
                const SizedBox(height: 8),
                Text(name, style: Type.vehicle),
                Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 380),
                    child: const _ArrivingCar(),
                  ),
                ),
              ],
            ),
          ),
        ),
        const Divider(height: 1, color: Nexus.line),
        Padding(padding: const EdgeInsets.all(Space.card), child: child),
      ],
    ),
  );
}

/// El auto entra una vez, al abrir la ficha.
class _ArrivingCar extends StatelessWidget {
  const _ArrivingCar();

  @override
  Widget build(BuildContext context) => TweenAnimationBuilder(
    tween: Tween<double>(begin: reduceMotion(context) ? 1 : 0, end: 1),
    duration: Motion.move(context) * 1.5,
    curve: Motion.curve,
    builder: (_, value, child) => Opacity(
      opacity: value,
      child: Transform.translate(
        offset: Offset(-36 * (1 - value), 0),
        child: child,
      ),
    ),
    child: Image.asset(
      'assets/images/auto.png',
      height: 118,
      excludeFromSemantics: true,
    ),
  );
}
