import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:flutter/gestures.dart';
import 'package:material_ui/material_ui.dart';

const _ink = Color(0xFF14181B);

/// Trazos de una firma, en la medida del recuadro.
class SignatureController extends ChangeNotifier {
  final List<List<Offset>> _strokes = [];
  Size _size = Size.zero;

  /// Un toque suelto no es una firma.
  bool get isEmpty {
    var length = 0.0;
    for (final stroke in _strokes) {
      for (var i = 1; i < stroke.length; i++) {
        length += (stroke[i] - stroke[i - 1]).distance;
      }
    }
    return length < 40;
  }

  void clear() {
    _strokes.clear();
    notifyListeners();
  }

  void _start(Offset point) {
    _strokes.add([point]);
    notifyListeners();
  }

  void _extend(Offset point) {
    _strokes.last.add(point);
    notifyListeners();
  }

  /// PNG de 720 px de ancho, igual que la firma hecha en la web.
  Future<Uint8List> toPng() async {
    final scale = 720 / _size.width;
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder)..scale(scale);
    _paint(canvas, _strokes);
    final picture = recorder.endRecording();
    final image = await picture.toImage(720, (_size.height * scale).round());
    picture.dispose();
    final data = await image.toByteData(format: ui.ImageByteFormat.png);
    image.dispose();
    return data!.buffer.asUint8List(data.offsetInBytes, data.lengthInBytes);
  }
}

void _paint(Canvas canvas, List<List<Offset>> strokes) {
  final pen = Paint()
    ..color = _ink
    ..strokeWidth = 2.6
    ..strokeCap = StrokeCap.round
    ..strokeJoin = StrokeJoin.round
    ..style = PaintingStyle.stroke;
  for (final stroke in strokes) {
    final path = Path()..moveTo(stroke.first.dx, stroke.first.dy);
    // Curvas por los puntos medios: el trazo no se ve como una línea quebrada.
    for (var i = 1; i < stroke.length - 1; i++) {
      final middle = (stroke[i] + stroke[i + 1]) / 2;
      path.quadraticBezierTo(stroke[i].dx, stroke[i].dy, middle.dx, middle.dy);
    }
    path.lineTo(stroke.last.dx, stroke.last.dy);
    canvas.drawPath(path, pen);
  }
}

/// Recuadro para firmar con el dedo.
class SignaturePad extends StatelessWidget {
  const SignaturePad({super.key, required this.controller});

  static const height = 190.0;

  final SignatureController controller;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(8),
    child: ColoredBox(
      color: Colors.white,
      child: SizedBox(
        height: height,
        width: double.infinity,
        child: LayoutBuilder(
          builder: (context, constraints) {
            controller._size = constraints.biggest;
            return RawGestureDetector(
              behavior: HitTestBehavior.opaque,
              // Gana el gesto desde el primer toque: firmar no mueve la pantalla.
              gestures: {
                _PenRecognizer:
                    GestureRecognizerFactoryWithHandlers<_PenRecognizer>(
                      _PenRecognizer.new,
                      (pen) => pen
                        ..onStart = controller._start
                        ..onMove = (point) => controller._extend(
                          Offset(
                            point.dx.clamp(0, constraints.maxWidth),
                            point.dy.clamp(0, constraints.maxHeight),
                          ),
                        ),
                    ),
              },
              child: Semantics(
                label: 'Recuadro para firmar',
                child: CustomPaint(painter: _SignaturePainter(controller)),
              ),
            );
          },
        ),
      ),
    ),
  );
}

/// Sigue un solo dedo; apoyar la mano no ensucia la firma.
class _PenRecognizer extends OneSequenceGestureRecognizer {
  void Function(Offset point)? onStart;
  void Function(Offset point)? onMove;
  int? _pointer;

  @override
  void addAllowedPointer(PointerDownEvent event) {
    if (_pointer != null) return;
    super.addAllowedPointer(event);
    _pointer = event.pointer;
    resolve(GestureDisposition.accepted);
    onStart?.call(event.localPosition);
  }

  @override
  void handleEvent(PointerEvent event) {
    if (event.pointer != _pointer) return;
    if (event is PointerMoveEvent) onMove?.call(event.localPosition);
    if (event is PointerUpEvent || event is PointerCancelEvent) {
      stopTrackingPointer(event.pointer);
    }
  }

  @override
  void didStopTrackingLastPointer(int pointer) => _pointer = null;

  @override
  String get debugDescription => 'firma';
}

class _SignaturePainter extends CustomPainter {
  _SignaturePainter(this.controller) : super(repaint: controller);

  final SignatureController controller;

  @override
  void paint(Canvas canvas, Size size) {
    if (controller._strokes.isEmpty) {
      canvas.drawLine(
        Offset(24, size.height - 44),
        Offset(size.width - 24, size.height - 44),
        Paint()..color = const Color(0xFFC9CED3),
      );
    }
    _paint(canvas, controller._strokes);
  }

  @override
  bool shouldRepaint(_SignaturePainter old) => old.controller != controller;
}
