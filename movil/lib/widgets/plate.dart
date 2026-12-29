import 'package:material_ui/material_ui.dart';

/// Placa del vehículo, igual que en la web.
class Plate extends StatelessWidget {
  const Plate(this.text, {super.key, this.size = 21});

  final String? text;
  final double size;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(2),
    decoration: BoxDecoration(
      color: const Color(0xFFE9ECEE),
      borderRadius: BorderRadius.circular(size / 4),
    ),
    child: Container(
      constraints: BoxConstraints(minWidth: size * 4.8),
      padding: EdgeInsets.symmetric(
        horizontal: size * .45,
        vertical: size * .06,
      ),
      decoration: BoxDecoration(
        border: Border.all(color: const Color(0xFF8C949B)),
        borderRadius: BorderRadius.circular(size / 5),
      ),
      child: Text(
        text ?? 'Sin placa',
        textAlign: TextAlign.center,
        style: TextStyle(
          fontFamily: 'Barlow Condensed',
          fontWeight: FontWeight.w600,
          fontSize: size,
          height: 1.25,
          letterSpacing: size * .04,
          color: const Color(0xFF14181B),
        ),
      ),
    ),
  );
}
