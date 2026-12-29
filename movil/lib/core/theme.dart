import 'package:material_ui/material_ui.dart';

import 'incidents.dart';
import 'models.dart';

/// Sistema de diseño de NEXUS FLEET, el mismo de la web.
abstract final class Nexus {
  static const bg = Color(0xFF101317);
  static const bar = Color(0xFF0B0D10);
  static const surface = Color(0xFF171B20);
  static const raised = Color(0xFF20262D);

  /// Bordes de paneles y divisiones.
  static const line = Color(0xFF2A3138);

  /// Bordes de campos y botones, visibles sobre el fondo.
  static const control = Color(0xFF5F6A75);
  static const text = Color(0xFFF2F4F6);
  static const muted = Color(0xFFA3ACB5);

  /// Solo para la acción principal, la página actual y lo que falta leer.
  static const accent = Color(0xFFC9243B);
  static const focus = Color(0xFFFF8A98);

  static const idle = Color(0xFFB3BBC4);
  static const info = Color(0xFF6CB4EE);
  static const working = Color(0xFFE8B04A);
  static const ok = Color(0xFF5BC98A);
  static const bad = Color(0xFFFF8290);
}

/// Tamaños de texto. Las pantallas usan estos y no escriben medidas propias.
abstract final class Type {
  static const title = TextStyle(
    fontSize: 28,
    height: 1.2,
    fontWeight: FontWeight.w500,
  );
  static const vehicle = TextStyle(
    fontSize: 32,
    height: 1.15,
    fontWeight: FontWeight.w500,
  );
  static const value = TextStyle(
    fontSize: 18,
    height: 1.35,
    fontWeight: FontWeight.w500,
  );
  static const name = TextStyle(
    fontSize: 22,
    height: 1.25,
    fontWeight: FontWeight.w600,
  );
  static const section = TextStyle(
    fontSize: 18,
    height: 1.3,
    fontWeight: FontWeight.w600,
  );
  static const body = TextStyle(fontSize: 16, height: 1.45);
  static const strong = TextStyle(
    fontSize: 16,
    height: 1.45,
    fontWeight: FontWeight.w500,
  );
  static const small = TextStyle(fontSize: 14, height: 1.4);
  static const muted = TextStyle(fontSize: 14, height: 1.4, color: Nexus.muted);
}

abstract final class Space {
  static const gutter = 16.0;
  static const card = 16.0;
  static const section = 24.0;
}

abstract final class Corner {
  static const control = 6.0;
  static const panel = 8.0;
  static const badge = 4.0;
}

/// Cuánto dura cada movimiento. Con movimiento reducido, nada.
abstract final class Motion {
  static const curve = Cubic(.2, .8, .2, 1);

  static Duration state(BuildContext context) => _of(context, 200);
  static Duration move(BuildContext context) => _of(context, 320);

  static Duration _of(BuildContext context, int milliseconds) =>
      Duration(milliseconds: reduceMotion(context) ? 0 : milliseconds);
}

Color orderColor(Order order) => order.awaitsDelivery
    ? Nexus.working
    : switch (order.status) {
        OrderStatus.pending => Nexus.idle,
        OrderStatus.accepted => Nexus.info,
        OrderStatus.inProgress => Nexus.working,
        OrderStatus.completed => Nexus.ok,
        OrderStatus.rejected || OrderStatus.cancelled => Nexus.bad,
      };

Color severityColor(Severity severity) => switch (severity) {
  Severity.low => Nexus.idle,
  Severity.medium => Nexus.info,
  Severity.high => Nexus.working,
  Severity.critical => Nexus.bad,
};

Color incidentColor(IncidentStatus status) => switch (status) {
  IncidentStatus.reported => Nexus.bad,
  IncidentStatus.inReview => Nexus.working,
  IncidentStatus.resolved => Nexus.ok,
  IncidentStatus.closed || IncidentStatus.dismissed => Nexus.idle,
};

ThemeData nexusTheme() {
  const scheme = ColorScheme.dark(
    primary: Nexus.accent,
    onPrimary: Colors.white,
    surface: Nexus.bg,
    onSurface: Nexus.text,
    error: Nexus.bad,
    outline: Nexus.control,
  );
  final base = ThemeData(
    colorScheme: scheme,
    fontFamily: 'Barlow',
    scaffoldBackgroundColor: Nexus.bg,
    splashFactory: InkSparkle.splashFactory,
    // La misma medida táctil en el navegador del PC y en el teléfono.
    visualDensity: VisualDensity.standard,
  );
  OutlineInputBorder border(Color color, [double width = 1]) =>
      OutlineInputBorder(
        borderRadius: BorderRadius.circular(Corner.control),
        borderSide: BorderSide(color: color, width: width),
      );
  final shape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(Corner.control),
  );
  final label = Type.strong.copyWith(
    fontFamily: 'Barlow',
    fontWeight: FontWeight.w600,
  );
  return base.copyWith(
    textTheme: base.textTheme.apply(
      bodyColor: Nexus.text,
      displayColor: Nexus.text,
    ),
    iconTheme: const IconThemeData(color: Nexus.text, size: 20),
    textSelectionTheme: const TextSelectionThemeData(
      cursorColor: Nexus.text,
      selectionHandleColor: Nexus.focus,
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Nexus.surface,
      contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 15),
      hintStyle: Type.body.copyWith(color: Nexus.muted),
      errorStyle: Type.small.copyWith(color: Nexus.bad),
      errorMaxLines: 3,
      enabledBorder: border(Nexus.control),
      // Claro y no rosado: así un campo activo no parece un error.
      focusedBorder: border(Nexus.text, 2),
      errorBorder: border(Nexus.bad),
      focusedErrorBorder: border(Nexus.bad, 2),
      border: border(Nexus.control),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        disabledBackgroundColor: Nexus.raised,
        disabledForegroundColor: Nexus.muted,
        shape: shape,
        textStyle: label,
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size.fromHeight(52),
        foregroundColor: Nexus.text,
        iconColor: Nexus.text,
        iconSize: 18,
        side: const BorderSide(color: Nexus.control),
        shape: shape,
        textStyle: label,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(
        minimumSize: const Size(48, 48),
        foregroundColor: Nexus.text,
        shape: shape,
        textStyle: label.copyWith(fontSize: 15),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: Nexus.bar,
      surfaceTintColor: Colors.transparent,
      indicatorColor: Nexus.raised,
      height: 68,
      iconTheme: WidgetStateProperty.resolveWith(
        (states) => IconThemeData(
          size: 22,
          color: states.contains(WidgetState.selected)
              ? Nexus.focus
              : Nexus.muted,
        ),
      ),
      labelTextStyle: WidgetStateProperty.resolveWith(
        (states) => TextStyle(
          fontFamily: 'Barlow',
          fontSize: 13,
          fontWeight: FontWeight.w500,
          color: states.contains(WidgetState.selected)
              ? Nexus.text
              : Nexus.muted,
        ),
      ),
    ),
    badgeTheme: const BadgeThemeData(
      backgroundColor: Nexus.accent,
      textColor: Colors.white,
      textStyle: TextStyle(
        fontFamily: 'Barlow',
        fontSize: 12,
        fontWeight: FontWeight.w600,
      ),
    ),
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: Nexus.raised,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(Corner.panel),
        side: const BorderSide(color: Nexus.control),
      ),
      contentTextStyle: Type.body.copyWith(
        fontFamily: 'Barlow',
        color: Nexus.text,
      ),
    ),
    bottomSheetTheme: const BottomSheetThemeData(
      backgroundColor: Nexus.surface,
      surfaceTintColor: Colors.transparent,
      showDragHandle: true,
      dragHandleColor: Nexus.control,
    ),
  );
}

/// Respeta el ajuste del teléfono para reducir el movimiento.
bool reduceMotion(BuildContext context) =>
    MediaQuery.disableAnimationsOf(context);
