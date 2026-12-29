import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Lista en preparación: ocupa el lugar de las tarjetas mientras llegan.
class ListSkeleton extends StatefulWidget {
  const ListSkeleton({super.key});

  @override
  State<ListSkeleton> createState() => _ListSkeletonState();
}

class _ListSkeletonState extends State<ListSkeleton>
    with SingleTickerProviderStateMixin {
  late final _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    reduceMotion(context) ? _pulse.stop() : _pulse.repeat(reverse: true);
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Semantics(
    label: 'Cargando',
    child: FadeTransition(
      opacity: Tween<double>(begin: 1, end: .5).animate(_pulse),
      child: ListView(
        physics: const NeverScrollableScrollPhysics(),
        padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
        children: [
          for (var i = 0; i < 4; i++)
            Container(
              height: 132,
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(Space.card),
              decoration: BoxDecoration(
                color: Nexus.surface,
                borderRadius: BorderRadius.circular(Corner.panel),
                border: Border.all(color: Nexus.line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [_bar(110, 28), _bar(190, 14), _bar(140, 14)],
              ),
            ),
        ],
      ),
    ),
  );

  Widget _bar(double width, double height) => Container(
    width: width,
    height: height,
    decoration: BoxDecoration(
      color: Nexus.raised,
      borderRadius: BorderRadius.circular(6),
    ),
  );
}
