import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Autopista de noche vista desde arriba, la misma del ingreso de la web:
/// luces rojas que se alejan y blancas que vienen de frente.
class Highway extends StatefulWidget {
  const Highway({super.key});

  @override
  State<Highway> createState() => _HighwayState();
}

class _HighwayState extends State<Highway> with SingleTickerProviderStateMixin {
  // 60 s es múltiplo de todos los recorridos: el ciclo se repite sin saltos.
  late final _clock = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 60),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    reduceMotion(context) ? _clock.stop() : _clock.repeat();
  }

  @override
  void dispose() {
    _clock.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: RepaintBoundary(
      child: CustomPaint(painter: _HighwayPainter(_clock), size: Size.infinite),
    ),
  );
}

typedef _Trail = ({
  double lane,
  double length,
  double width,
  int laps,
  double start,
});

class _HighwayPainter extends CustomPainter {
  _HighwayPainter(this.clock) : super(repaint: clock);

  final Animation<double> clock;

  static const _leaving = <_Trail>[
    (lane: 60, length: 150, width: 9, laps: 7, start: .62),
    (lane: 60, length: 70, width: 9, laps: 7, start: .1),
    (lane: 122, length: 210, width: 13, laps: 10, start: .7),
    (lane: 184, length: 120, width: 9, laps: 8, start: .45),
    (lane: 246, length: 170, width: 11, laps: 11, start: .58),
  ];
  static const _arriving = <_Trail>[
    (lane: 60, length: 120, width: 9, laps: 6, start: .55),
    (lane: 122, length: 160, width: 11, laps: 8, start: .72),
    (lane: 122, length: 80, width: 7, laps: 8, start: .22),
    (lane: 184, length: 190, width: 9, laps: 9, start: .5),
  ];

  @override
  void paint(Canvas canvas, Size size) {
    canvas
      ..clipRect(Offset.zero & size)
      ..drawColor(const Color(0xFF101317), BlendMode.src)
      ..translate(size.width / 2, size.height / 2)
      ..rotate(41 * 3.141592653589793 / 180);

    final reach = size.width + size.height;
    final divider = Paint()
      ..color = const Color(0xFF262C32)
      ..strokeWidth = 2;
    for (final y in const [-215.0, -153.0, -91.0, 91.0, 153.0, 215.0]) {
      for (var x = -reach; x < reach; x += 52) {
        canvas.drawLine(Offset(x, y), Offset(x + 24, y), divider);
      }
    }
    final median = Paint()
      ..color = const Color(0xFF343B43)
      ..strokeWidth = 1.5;
    for (final y in const [-4.0, 4.0]) {
      canvas.drawLine(Offset(-reach, y), Offset(reach, y), median);
    }

    _side(
      canvas,
      reach,
      _leaving,
      const Color(0xFF5E0A1B),
      const Color(0xFFD6223C),
    );
    canvas.rotate(3.141592653589793);
    _side(
      canvas,
      reach,
      _arriving,
      const Color(0xFF3A4148),
      const Color(0xFFC3C8CD),
    );
  }

  void _side(
    Canvas canvas,
    double reach,
    List<_Trail> trails,
    Color tail,
    Color head,
  ) {
    for (final trail in trails) {
      final progress = (clock.value * trail.laps + trail.start) % 1;
      final x = -reach / 2 - 40 + progress * (reach + trail.length + 80);
      final rect = Rect.fromLTWH(
        x - trail.length,
        trail.lane - trail.width / 2,
        trail.length,
        trail.width,
      );
      canvas
        ..drawRRect(
          RRect.fromRectAndRadius(rect, Radius.circular(trail.width / 2)),
          Paint()
            ..shader = LinearGradient(colors: [tail, head]).createShader(rect),
        )
        ..drawCircle(
          Offset(rect.left - trail.width * 1.6, trail.lane),
          trail.width / 2,
          Paint()..color = tail,
        );
    }
  }

  @override
  bool shouldRepaint(_HighwayPainter old) => false;
}
