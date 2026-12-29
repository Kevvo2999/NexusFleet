import 'package:flutter/services.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';
import 'sheet.dart';

/// Botón que se desliza para confirmar. Los cambios de estado no se deshacen,
/// y así un toque sin querer no cuenta. Quien no pueda deslizar lo toca y
/// confirma en una hoja; con lector de pantalla basta activarlo.
class SlideAction extends StatefulWidget {
  const SlideAction({
    super.key,
    required this.label,
    required this.action,
    required this.onConfirmed,
  });

  final String label;

  /// La misma acción como botón, por ejemplo «Aceptar la orden».
  final String action;
  final VoidCallback onConfirmed;

  @override
  State<SlideAction> createState() => _SlideActionState();
}

class _SlideActionState extends State<SlideAction>
    with SingleTickerProviderStateMixin {
  static const _height = 60.0;
  static const _thumb = 52.0;
  static const _gap = (_height - _thumb) / 2;

  late final _position = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 260),
  );
  bool _done = false;

  @override
  void dispose() {
    _position.dispose();
    super.dispose();
  }

  void _confirm() {
    if (_done) return;
    _done = true;
    HapticFeedback.mediumImpact();
    widget.onConfirmed();
  }

  Future<void> _ask() async {
    if (_done) return;
    final confirmed = await showModalBottomSheet<bool>(
      context: context,
      builder: (sheet) => SheetBody(
        title: widget.action,
        text: 'No se puede deshacer. También puedes deslizar el botón.',
        children: [
          FilledButton(
            onPressed: () => Navigator.pop(sheet, true),
            child: Text(widget.action),
          ),
        ],
      ),
    );
    if (confirmed == true && mounted) _confirm();
  }

  void _release(DragEndDetails _) {
    if (_position.value > .82) {
      _position.animateTo(1).whenComplete(_confirm);
    } else {
      _position.animateBack(0, curve: Curves.easeOutCubic);
    }
  }

  @override
  Widget build(BuildContext context) => Semantics(
    button: true,
    label: widget.label,
    onTap: _confirm,
    child: ExcludeSemantics(
      child: LayoutBuilder(
        builder: (context, box) {
          final travel = box.maxWidth - _thumb - _gap * 2;
          return GestureDetector(
            behavior: HitTestBehavior.opaque,
            onTap: _ask,
            onHorizontalDragUpdate: (drag) {
              if (!_done) _position.value += drag.delta.dx / travel;
            },
            onHorizontalDragEnd: _release,
            onHorizontalDragCancel: () => _position.animateBack(0),
            child: AnimatedBuilder(
              animation: _position,
              builder: (context, _) {
                final x = _position.value * travel;
                return Container(
                  height: _height,
                  decoration: BoxDecoration(
                    color: Nexus.raised,
                    borderRadius: BorderRadius.circular(Corner.panel),
                    border: Border.all(color: Nexus.control),
                  ),
                  clipBehavior: Clip.antiAlias,
                  child: Stack(
                    children: [
                      // La estela que deja el botón, como en la marca.
                      Positioned(
                        left: _gap - 1,
                        top: _gap - 1,
                        width: x + _thumb,
                        height: _thumb,
                        child: DecoratedBox(
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(Corner.control),
                            gradient: const LinearGradient(
                              colors: [Color(0xFF5E0A1B), Nexus.accent],
                            ),
                          ),
                        ),
                      ),
                      Center(
                        child: Padding(
                          padding: const EdgeInsets.only(left: _thumb),
                          child: Opacity(
                            opacity: (1 - _position.value * 1.6).clamp(0, 1),
                            child: Text(
                              widget.label,
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: Type.strong.copyWith(
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ),
                      ),
                      Positioned(
                        left: _gap - 1 + x,
                        top: _gap - 1,
                        child: Container(
                          width: _thumb,
                          height: _thumb,
                          decoration: BoxDecoration(
                            color: Nexus.accent,
                            borderRadius: BorderRadius.circular(Corner.control),
                          ),
                          child: const Icon(
                            LucideIcons.chevronsRight,
                            color: Colors.white,
                            size: 24,
                          ),
                        ),
                      ),
                    ],
                  ),
                );
              },
            ),
          );
        },
      ),
    ),
  );
}
