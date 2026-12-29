import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';
import 'page_header.dart';
import 'panel.dart';
import 'plate.dart';

/// Marco de los formularios de una orden: título y placa arriba, y el botón de
/// guardar siempre a la vista abajo.
class FormShell extends StatelessWidget {
  const FormShell({
    super.key,
    required this.title,
    required this.plate,
    required this.children,
    required this.action,
    required this.onAction,
    this.error,
  });

  final String title;
  final String? plate;
  final List<Widget> children;
  final String action;
  final VoidCallback? onAction;

  /// Lo que no pertenece a un campo, como no poder guardar.
  final String? error;

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      bottom: false,
      child: Column(
        children: [
          BackHeader(title: title, trailing: Plate(plate, size: 17)),
          Expanded(
            child: SingleChildScrollView(
              keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
              padding: const EdgeInsets.fromLTRB(
                Space.gutter,
                8,
                Space.gutter,
                Space.section,
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: children,
              ),
            ),
          ),
          ActionBar(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (error != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: FieldError(error!),
                  ),
                FilledButton(onPressed: onAction, child: Text(action)),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}

/// Un campo con su nombre arriba y su error abajo.
class Field extends StatelessWidget {
  const Field({
    super.key,
    required this.label,
    required this.child,
    this.help,
    this.error,
    this.action,
    this.gap = Space.section,
  });

  final String label;
  final Widget child;
  final String? help;
  final String? error;
  final Widget? action;

  /// Separación con el campo siguiente.
  final double gap;

  @override
  Widget build(BuildContext context) => Padding(
    padding: EdgeInsets.only(bottom: gap),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(child: Text(label, style: Type.strong)),
            ?action,
          ],
        ),
        const SizedBox(height: 8),
        child,
        if (error != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: FieldError(error!),
          )
        else if (help != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(help!, style: Type.muted),
          ),
      ],
    ),
  );
}

class FieldError extends StatelessWidget {
  const FieldError(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Text(text, style: Type.small.copyWith(color: Nexus.bad)),
  );
}

/// Lleva a la vista el primer campo que falta completar.
void revealField(GlobalKey field) {
  WidgetsBinding.instance.addPostFrameCallback((_) {
    final target = field.currentContext;
    if (target == null || !target.mounted) return;
    Scrollable.ensureVisible(
      target,
      duration: Motion.move(target),
      curve: Motion.curve,
    );
  });
}
