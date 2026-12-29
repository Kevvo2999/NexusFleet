import 'package:material_ui/material_ui.dart';

import '../core/theme.dart';

/// Contenido de una hoja inferior: título, explicación y lo que haga falta.
/// Se acomoda sobre el teclado.
class SheetBody extends StatelessWidget {
  const SheetBody({
    super.key,
    required this.title,
    required this.text,
    required this.children,
  });

  final String title;
  final String text;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) => SafeArea(
    child: SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(
        Space.gutter,
        0,
        Space.gutter,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(title, style: Type.name),
          const SizedBox(height: 4),
          Text(text, style: Type.body.copyWith(color: Nexus.muted)),
          const SizedBox(height: 20),
          ...children,
        ],
      ),
    ),
  );
}
