import 'package:material_ui/material_ui.dart';

import '../core/models.dart';
import '../core/theme.dart';

/// Recorrido de la orden como un carril de cuatro tramos: aceptada, en proceso,
/// completada y entregada. Mientras el trabajo está en proceso, una luz avanza
/// por el tramo que falta. Con [labels] nombra cada paso.
class ProgressLane extends StatefulWidget {
  const ProgressLane(this.order, {super.key, this.labels = false});

  final Order order;
  final bool labels;

  @override
  State<ProgressLane> createState() => _ProgressLaneState();
}

class _ProgressLaneState extends State<ProgressLane>
    with SingleTickerProviderStateMixin {
  late final _light = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1600),
  );

  void _sync() {
    final moving =
        widget.order.status == OrderStatus.inProgress && !reduceMotion(context);
    if (moving == _light.isAnimating) return;
    moving ? _light.repeat() : _light.reset();
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(ProgressLane old) {
    super.didUpdateWidget(old);
    _sync();
  }

  @override
  void dispose() {
    _light.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final step = widget.order.progress ?? 0;
    final color = orderColor(widget.order);
    final height = widget.labels ? 6.0 : 4.0;
    final radius = BorderRadius.circular(height / 2);
    final lane = ExcludeSemantics(
      child: Row(
        children: [
          for (var i = 0; i < Order.steps.length; i++) ...[
            if (i > 0) const SizedBox(width: 4),
            Expanded(
              child: ClipRRect(
                borderRadius: radius,
                child: SizedBox(
                  height: height,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      const ColoredBox(color: Nexus.raised),
                      TweenAnimationBuilder(
                        tween: Tween<double>(end: i < step ? 1 : 0),
                        duration: Duration(
                          milliseconds: reduceMotion(context) ? 0 : 500,
                        ),
                        curve: Curves.easeOutCubic,
                        builder: (_, value, _) => FractionallySizedBox(
                          alignment: Alignment.centerLeft,
                          widthFactor: value,
                          child: ColoredBox(color: color),
                        ),
                      ),
                      if (i == step &&
                          widget.order.status == OrderStatus.inProgress)
                        AnimatedBuilder(
                          animation: _light,
                          builder: (_, _) => Align(
                            alignment: Alignment(_light.value * 4 - 2, 0),
                            child: FractionallySizedBox(
                              widthFactor: .45,
                              heightFactor: 1,
                              child: DecoratedBox(
                                decoration: BoxDecoration(
                                  gradient: LinearGradient(
                                    colors: [color.withValues(alpha: 0), color],
                                  ),
                                ),
                              ),
                            ),
                          ),
                        ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ],
      ),
    );
    if (!widget.labels) return lane;
    return Column(
      children: [
        lane,
        const SizedBox(height: 8),
        Row(
          children: [
            for (final (i, label) in Order.steps.indexed) ...[
              if (i > 0) const SizedBox(width: 4),
              Expanded(
                child: Text(
                  label,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  semanticsLabel: '$label: ${i < step ? 'hecho' : 'pendiente'}',
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: i < step ? FontWeight.w600 : FontWeight.w400,
                    color: i < step ? Nexus.text : Nexus.muted,
                  ),
                ),
              ),
            ],
          ],
        ),
      ],
    );
  }
}
