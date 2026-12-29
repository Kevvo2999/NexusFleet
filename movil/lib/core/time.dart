/// Fechas en palabras, en la hora del teléfono.
String timeAgo(DateTime date, {DateTime? now}) {
  final elapsed = (now ?? DateTime.now()).difference(date);
  if (elapsed.inMinutes < 1) return 'Ahora';
  if (elapsed.inMinutes < 60) return 'Hace ${elapsed.inMinutes} min';
  if (elapsed.inHours < 24) return 'Hace ${elapsed.inHours} h';
  return shortDate(date);
}

String shortDate(DateTime date) =>
    '${_day(date.toLocal())}, ${clockTime(date)}';

String clockTime(DateTime date) {
  final local = date.toLocal();
  String two(int value) => value.toString().padLeft(2, '0');
  return '${two(local.hour)}:${two(local.minute)}';
}

/// «Hoy», «Ayer» o el día.
String dayLabel(DateTime date, {DateTime? now}) {
  final local = date.toLocal();
  final today = now ?? DateTime.now();
  // Por fecha del calendario, no por horas transcurridas.
  final days = DateTime.utc(
    today.year,
    today.month,
    today.day,
  ).difference(DateTime.utc(local.year, local.month, local.day)).inDays;
  return switch (days) {
    0 => 'Hoy',
    1 => 'Ayer',
    _ => _day(local),
  };
}

String _day(DateTime local) {
  const months = [
    'ene', 'feb', 'mar', 'abr', 'may', 'jun', //
    'jul', 'ago', 'sep', 'oct', 'nov', 'dic',
  ];
  return '${local.day} ${months[local.month - 1]}';
}
