import 'package:material_ui/material_ui.dart';

import '../core/incidents.dart';
import '../core/theme.dart';

/// Gravedad con cuatro barras, para distinguirla sin depender del color.
class SeverityLabel extends StatelessWidget {
  const SeverityLabel(this.severity, {super.key});

  final Severity severity;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    crossAxisAlignment: CrossAxisAlignment.center,
    children: [
      for (var i = 0; i < Severity.values.length; i++)
        Container(
          width: 4,
          height: 6 + i * 2.5,
          margin: const EdgeInsets.only(right: 3),
          decoration: BoxDecoration(
            color: i <= severity.index
                ? severityColor(severity)
                : Nexus.control,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
      const SizedBox(width: 5),
      Text(
        'Gravedad ${severity.label.toLowerCase()}',
        style: Type.small.copyWith(color: severityColor(severity)),
      ),
    ],
  );
}
